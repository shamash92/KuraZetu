"""Private form observations. Never add them to tally support or public payloads."""

from django.conf import settings
from django.utils import timezone

from results import confirmation, notifications, reading, review
from results.models import (
    MachineCheck,
    Notification,
    ResultFlag,
    ResultUpload,
    Review,
    ReviewItem,
)
from stations.models import PollingStation

# The labels of flags() that are saved, and the kind each is saved as.
SAVED = {
    "Arithmetic": ResultFlag.ARITHMETIC,
    "Visible figure change": ResultFlag.ALTERATION,
}


def _figure(field):
    if field.get("blank"):
        return "blank"
    if field.get("legibility") == "clear" and type(field.get("value")) is int:
        return field["value"]
    return "unreadable"


def _machine(reply):
    totals = reply.get("totals", {})
    marks = reply.get("marks", {})
    observations = {
        "valid_total": _figure(totals.get("valid_votes_under_table", {})),
        "valid_total_in_counts": _figure(totals.get("valid_votes_in_counts", {})),
        "registered_voters": _figure(totals.get("registered_voters", {})),
        "presiding_signature": marks.get("presiding_officer_signature", "cannot_tell"),
        "deputy_signature": marks.get(
            "deputy_presiding_officer_signature", "cannot_tell"
        ),
        "stamp": marks.get("stamp", "cannot_tell"),
        "agent_signatures": marks.get("agent_rows_signed"),
        "figure_changed": (
            "yes"
            if any(
                a["field"] in reading.TALLY_FIELDS for a in reply.get("alterations", [])
            )
            else "no"
        ),
        "blank_count": (
            "yes"
            if any(row["votes"].get("blank") for row in reply.get("candidates", []))
            else "no"
        ),
    }
    return observations


def for_photo(upload):
    """Report disagreements explicitly instead of letting the last answer win."""
    rows = list(
        Review.objects.filter(
            item__upload=upload, kind=Review.READING, party__isnull=True
        ).values_list("checklist", flat=True)
    )
    if rows:
        answers = {}
        for field in set().union(*rows):
            values = {row.get(field) for row in rows}
            answers[field] = values.pop() if len(values) == 1 else "reviewers_disagree"
        return "Reviewer", answers
    check = (
        MachineCheck.objects.filter(
            upload=upload,
            kind=MachineCheck.READ,
            status=MachineCheck.DONE,
            reply__isnull=False,
        )
        .order_by("-created_at", "-pk")
        .first()
    )
    return (
        ("Machine", _machine(check.reply))
        if check and check.reply
        else ("No reading", {})
    )


def flags(station, race):
    """Evaluate the current evidence on demand so retired photos fall out."""
    record = confirmation.current(station, race)
    tallies = confirmation.confirmed_tallies(record)
    found = set()
    if ResultUpload.objects.filter(
        polling_station=station, race=race, form_changed=True
    ).exists():
        found.add("Changed form")
    for tally in tallies:
        total = sum(tally["votes"].values())
        if (
            station.registered_voters
            and total + tally["rejected"] + tally["disputed"]
            > station.registered_voters
        ):
            found.add("Arithmetic")
        for upload in _supporting(tally):
            source, answers = for_photo(upload)
            if source == "Reviewer" and answers.get("figure_changed") == "yes":
                found.add("Visible figure change")
            if "reviewers_disagree" in answers.values():
                found.add("Reviewers disagree")
            for field in ("valid_total", "valid_total_in_counts"):
                value = answers.get(field)
                if type(value) is int and value != total:
                    found.add("Arithmetic")
    return sorted(found)


def _supporting(tally):
    """The current photos behind a tally: its person uploads and the photos
    its reviewers read."""
    ids = {s["id"] for s in tally["supports"] if s["kind"] == confirmation.PERSON}
    review_ids = [
        s["id"] for s in tally["supports"] if s["kind"] == confirmation.REVIEWER
    ]
    ids.update(
        Review.objects.filter(pk__in=review_ids).values_list(
            "item__upload_id", flat=True
        )
    )
    return ResultUpload.objects.filter(
        pk__in=ids, is_current=True, review_excluded=False
    )


def sync(station, race):
    """Raise and withdraw the saved flags to match the current evidence. Run
    inside the transaction that holds the station's lock."""
    now = timezone.now()
    found = {SAVED[label] for label in flags(station, race) if label in SAVED}
    saved = {
        flag.kind: flag
        for flag in ResultFlag.objects.filter(polling_station=station, race=race)
    }
    for kind in SAVED.values():
        flag = saved.get(kind)
        up = flag is not None and flag.withdrawn_at is None
        if kind in found and not up:
            _raise(station, race, kind, flag, now)
            if kind == ResultFlag.ARITHMETIC:
                record = confirmation.current(station, race)
                for tally in confirmation.confirmed_tallies(record):
                    for upload in _supporting(tally):
                        review.add_item(upload, ReviewItem.ARITHMETIC)
        elif up and kind not in found:
            flag.withdrawn_at = now
            flag.save(update_fields=["withdrawn_at"])
    _alert(station, race, found)
    flag = saved.get(ResultFlag.FORM_CHANGED)
    if flag is None or flag.withdrawn_at is not None:
        changed = ResultUpload.objects.filter(
            polling_station=station, race=race, is_current=True, form_changed=True
        )
        if flag is not None:
            # After staff clear it, only a newer changed form raises it again.
            changed = changed.filter(created_at__gt=flag.withdrawn_at)
        if changed.exists():
            _raise(station, race, ResultFlag.FORM_CHANGED, flag, now)
            notifications.on_flag(
                station, race, Notification.FORM_CHANGED, Notification.SOFT
            )
    queue_outliers(station, race)


def _alert(station, race, found):
    """Alert representatives about the saved flags. Once a reviewer has read
    a supporting photo, their answers decide whether an alert is confirmed
    or withdrawn."""
    record = confirmation.current(station, race)
    reviewed = Review.objects.filter(
        item__upload__in=[
            upload.pk
            for tally in confirmation.confirmed_tallies(record)
            for upload in _supporting(tally)
        ],
        kind=Review.READING,
        party__isnull=True,
    ).exists()
    if ResultFlag.ARITHMETIC in found:
        level = Notification.CONFIRMED if reviewed else Notification.SOFT
        notifications.on_flag(station, race, Notification.ARITHMETIC, level)
    elif reviewed:
        notifications.on_flag(
            station, race, Notification.ARITHMETIC, Notification.WITHDRAWN
        )
    if ResultFlag.ALTERATION in found:
        # Only a reviewer's answer raises it, so it is always confirmed.
        notifications.on_flag(
            station, race, Notification.ALTERATION, Notification.CONFIRMED
        )


def queue_outliers(station, race):
    """Send a stream far above the others at its centre to reviewers, once
    every stream there has a confirmed tally. Only queues a review."""
    if station.polling_center_id is None:
        return
    totals = {}
    for stream in PollingStation.objects.filter(
        polling_center_id=station.polling_center_id
    ):
        tallies = confirmation.confirmed_tallies(confirmation.current(stream, race))
        if not tallies:
            return
        totals[stream.pk] = tallies[0]
    for pk, tally in totals.items():
        others = [sum(t["votes"].values()) for k, t in totals.items() if k != pk]
        if others and sum(tally["votes"].values()) > (
            settings.STREAM_OUTLIER_FACTOR * max(others)
        ):
            for upload in _supporting(tally):
                review.add_item(upload, ReviewItem.STREAM_OUTLIER)


def _raise(station, race, kind, flag, now):
    if flag is None:
        ResultFlag.objects.create(
            polling_station=station, race=race, kind=kind, raised_at=now
        )
        return
    flag.withdrawn_at = None
    flag.cleared_by = None
    flag.save(update_fields=["withdrawn_at", "cleared_by"])


def clear_form_changed(flag, staff):
    """Only a staff member withdraws a form-changed flag."""
    flag.withdrawn_at = timezone.now()
    flag.cleared_by = staff
    flag.save(update_fields=["withdrawn_at", "cleared_by"])
