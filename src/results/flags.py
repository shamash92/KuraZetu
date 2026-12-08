"""Flags on a station and race, calculated by fixed rules in code. A flag is
never public and changes no state, tally or total; nothing is corrected."""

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

# A stream this many times the largest other stream at its centre.
OUTLIER_FACTOR = 5

PERSON = "person"


def update(station, race_key, tallies):
    """Raise or withdraw the flags of a station and race after its state
    was recalculated. ``tallies`` are the confirmed tallies, most supports
    first."""
    confirmed = tallies[0] if tallies else None
    supporting = _supporting_uploads(confirmed)
    reviewed = Review.objects.filter(
        item__upload__in=supporting, kind=Review.READING, party__isnull=True
    ).exists()
    adds_up = not (
        confirmed is not None and _does_not_add_up(station, confirmed, supporting)
    )
    _set(
        station,
        race_key,
        ResultFlag.ARITHMETIC,
        not adds_up,
        supporting,
        ReviewItem.ARITHMETIC,
    )
    if not adds_up:
        level = Notification.CONFIRMED if reviewed else Notification.SOFT
        notifications.on_flag(station, race_key, Notification.ARITHMETIC, level)
    elif reviewed:
        notifications.on_flag(
            station, race_key, Notification.ARITHMETIC, Notification.WITHDRAWN
        )
    altered = confirmed is not None and _changed_figure_seen(supporting)
    _set(station, race_key, ResultFlag.ALTERATION, altered)
    if altered:
        # Raised only once a reviewer has seen the change.
        notifications.on_flag(
            station, race_key, Notification.ALTERATION, Notification.CONFIRMED
        )
    if ResultUpload.objects.filter(
        polling_station=station, race=race_key, is_current=True, form_changed=True
    ).exists():
        # Cleared only by a staff member, so it is raised and never withdrawn here.
        _raise(station, race_key, ResultFlag.FORM_CHANGED)
        notifications.on_flag(
            station, race_key, Notification.FORM_CHANGED, Notification.SOFT
        )
    for stream in PollingStation.objects.filter(
        polling_center_id=station.polling_center_id
    ):
        _outlier(stream, race_key)


def written_totals(upload):
    """The totals of valid votes written on an upload's photo: a reviewer's
    answer, or else the machine's figures read clearly."""
    answered = [
        r.checklist.get("valid_total")
        for r in Review.objects.filter(
            item__upload=upload, kind=Review.READING, party__isnull=True
        )
    ]
    numbers = [a for a in answered if isinstance(a, int)]
    if answered:
        return numbers
    check = (
        MachineCheck.objects.filter(
            upload=upload, kind=MachineCheck.READ, status=MachineCheck.DONE
        )
        .exclude(reply__isnull=True)
        .first()
    )
    if check is None:
        return []
    totals = check.reply.get("totals", {})
    return [
        figure["value"]
        for figure in (
            totals.get("valid_votes_under_table"),
            totals.get("valid_votes_in_counts"),
        )
        if figure and reading.readable(figure)
    ]


def _supporting_uploads(tally):
    if tally is None:
        return []
    ids = [s["id"] for s in tally["supports"] if s["kind"] == PERSON]
    return list(ResultUpload.objects.filter(pk__in=ids))


def _does_not_add_up(station, tally, supporting):
    counted = sum(tally["votes"].values())
    recorded = counted + tally["rejected"] + tally["disputed"]
    if station.registered_voters and recorded > station.registered_voters:
        return True
    for upload in supporting:
        totals = written_totals(upload)
        if any(total != counted for total in totals) or len(set(totals)) > 1:
            return True
    return False


def _changed_figure_seen(supporting):
    return Review.objects.filter(
        item__upload__in=supporting,
        kind=Review.READING,
        party__isnull=True,
        checklist__figure_changed="yes",
    ).exists()


def _outlier(stream, race_key):
    """Raised when a stream's confirmed valid votes are many times every
    other confirmed stream at the same centre."""
    totals = {}
    for sibling in PollingStation.objects.filter(
        polling_center_id=stream.polling_center_id
    ):
        tallies = confirmation.confirmed_tallies(
            confirmation.current(sibling, race_key)
        )
        totals[sibling.pk] = sum(tallies[0]["votes"].values()) if tallies else None
    others = [t for pk, t in totals.items() if pk != stream.pk]
    mine = totals[stream.pk]
    raised = (
        mine is not None
        and bool(others)
        and None not in others
        and mine > OUTLIER_FACTOR * max(max(others), 1)
    )
    supporting = []
    if raised:
        supporting = _supporting_uploads(
            confirmation.confirmed_tallies(confirmation.current(stream, race_key))[0]
        )
    _set(
        stream,
        race_key,
        ResultFlag.STREAM_OUTLIER,
        raised,
        supporting,
        ReviewItem.STREAM_OUTLIER,
    )


def _set(station, race_key, kind, raised, uploads=(), reason=None):
    if raised:
        _raise(station, race_key, kind)
        for upload in uploads if reason else ():
            review.add_item(upload, reason)
    else:
        ResultFlag.objects.filter(
            polling_station=station,
            race=race_key,
            kind=kind,
            withdrawn_at__isnull=True,
        ).update(withdrawn_at=timezone.now())


def _raise(station, race_key, kind):
    ResultFlag.objects.get_or_create(
        polling_station=station,
        race=race_key,
        kind=kind,
        withdrawn_at__isnull=True,
    )


def clear_form_changed(flag, staff):
    """A staff member clears a form-changed flag; the clearing is recorded."""
    flag.withdrawn_at = timezone.now()
    flag.cleared_by = staff
    flag.save(update_fields=["withdrawn_at", "cleared_by"])
