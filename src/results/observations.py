"""Private form observations. Never add them to tally support or public payloads."""

from results import confirmation, reading
from results.models import MachineCheck, ResultUpload, Review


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
        ids = {s["id"] for s in tally["supports"] if s["kind"] == confirmation.PERSON}
        review_ids = [
            s["id"] for s in tally["supports"] if s["kind"] == confirmation.REVIEWER
        ]
        ids.update(
            Review.objects.filter(pk__in=review_ids).values_list(
                "item__upload_id", flat=True
            )
        )
        for upload in ResultUpload.objects.filter(
            pk__in=ids, is_current=True, review_excluded=False
        ):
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
