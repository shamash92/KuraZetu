"""The public state of one station and race, calculated by fixed rules from
the readings that support each tally, and the tally the public result tables
hold."""

from django.core.cache import cache
from django.db import transaction

from results import notifications, observations, review
from results.location import COUNTABLE
from results.models import (
    Aspirant,
    PollingStationPresidentialExtras,
    ResultState,
    ResultUpload,
    Review,
    ReviewItem,
)
from results.qr import COUNTS as QR_COUNTS
from results.races import RACES, station_results_cache_key
from stations.models import PollingStation

PERSON = "person"
REVIEWER = "reviewer"

# A tally becomes confirmed with this many independent supports.
CONFIRMING_SUPPORTS = 2


def person_readings(station, race_key):
    """The tally of each countable current upload, oldest first."""
    uploads = ResultUpload.objects.filter(
        polling_station=station,
        race=race_key,
        is_current=True,
        location_grade__in=COUNTABLE,
        server_qr_result__in=QR_COUNTS,
        review_excluded=False,
    ).order_by("created_at", "pk")
    return [
        {
            "kind": PERSON,
            "id": str(upload.pk),
            "account": upload.added_by_id,
            "votes": {str(k): v for k, v in upload.votes.items()},
            "rejected": upload.rejected_votes,
            "disputed": upload.disputed_votes,
        }
        for upload in uploads
    ]


def reviewer_readings(station, race_key):
    """Each KuraZetu reviewer's reading of a countable current upload. A
    party reviewer's reading is never a support."""
    reviews = (
        Review.objects.filter(
            kind=Review.READING,
            party__isnull=True,
            item__upload__polling_station=station,
            item__upload__race=race_key,
            item__upload__is_current=True,
        )
        .select_related("item__upload")
        .order_by("created_at", "pk")
    )
    return [
        {
            "kind": REVIEWER,
            "id": str(review.pk),
            "account": review.reviewer_id,
            "votes": review.votes,
            "rejected": review.rejected_votes,
            "disputed": review.disputed_votes,
        }
        for review in reviews
        if review.item.upload.countable
    ]


def readings(station, race_key):
    """Every reading that can support a tally. A machine reading is never a
    separate support: the person checked it before submitting."""
    return person_readings(station, race_key) + reviewer_readings(station, race_key)


def group(found):
    """The readings grouped into tallies, most supports first, then the
    tally supported earliest."""
    tallies = {}
    seen = set()
    for reading in found:
        account = reading["account"]
        if account is not None and account in seen:
            continue
        seen.add(account)
        key = (
            tuple(sorted(reading["votes"].items())),
            reading["rejected"],
            reading["disputed"],
        )
        tally = tallies.setdefault(
            key,
            {
                "votes": dict(sorted(reading["votes"].items())),
                "rejected": reading["rejected"],
                "disputed": reading["disputed"],
                "supports": [],
            },
        )
        tally["supports"].append({"kind": reading["kind"], "id": reading["id"]})
    ordered = list(tallies.values())
    for position, tally in enumerate(ordered):
        tally["count"] = len(tally["supports"])
        tally["order"] = position
    ordered.sort(key=lambda tally: (-tally["count"], tally["order"]))
    for tally in ordered:
        del tally["order"]
    return ordered


def decide(tallies):
    """The state, and the index of the tally the public tables hold."""
    confirmed = [t for t in tallies if t["count"] >= CONFIRMING_SUPPORTS]
    if not tallies:
        return ResultState.NO_RESULT, None
    if not confirmed:
        return ResultState.WAITING, None
    if len(confirmed) == 1:
        state = (
            ResultState.CONFIRMED
            if len(tallies) == 1
            else ResultState.DIFFERENT_READING
        )
        return state, 0
    # Contested: the tally with the most supports, unless two share the most.
    if confirmed[0]["count"] == confirmed[1]["count"]:
        return ResultState.CONTESTED, None
    return ResultState.CONTESTED, 0


def current(station, race_key):
    """The newest state of a station and race, or None when it never had
    an upload."""
    return (
        ResultState.objects.filter(polling_station=station, race=race_key)
        .order_by("-created_at", "-pk")
        .first()
    )


def refresh(station, race_key):
    """Recalculate the state from the current readings, record it when it
    changed, and put the published tally in the public result tables.

    Returns the newest state record, or None for a station and race that
    never had a reading.
    """
    with transaction.atomic():
        # Readings for one station are processed one at a time.
        station = PollingStation.objects.select_for_update().get(pk=station.pk)
        tallies = group(readings(station, race_key))
        state, published = decide(tallies)
        pending = ResultUpload.objects.filter(
            polling_station=station,
            race=race_key,
            is_current=True,
            form_changed=True,
            resolved_photo="",
            review_excluded=False,
            disputes__is_current=True,
            location_grade__in=COUNTABLE,
            server_qr_result__in=QR_COUNTS,
        ).exists()
        if pending:
            state, published = ResultState.WAITING, None
        latest = current(station, race_key)
        if latest is None and state == ResultState.NO_RESULT:
            return None
        if latest is not None and (
            latest.state,
            latest.tallies,
            latest.published,
        ) == (state, tallies, published):
            observations.sync(station, race_key)
            return latest
        before = latest.state if latest else ResultState.NO_RESULT
        record = ResultState.objects.create(
            polling_station=station,
            race=race_key,
            state=state,
            tallies=tallies,
            published=published,
        )
        publish(station, race_key, None if published is None else tallies[published])
        if len(tallies) > 1 and not pending:
            # Readings differ: reviewers read every upload behind them.
            for upload in ResultUpload.objects.filter(
                pk__in=[
                    s["id"]
                    for t in tallies
                    for s in t["supports"]
                    if s["kind"] == PERSON
                ]
            ).exclude(
                review_items__reason__in=[
                    ReviewItem.DIFFERENT_READING,
                    ReviewItem.CHANGED_FORM,
                ]
            ):
                review.add_item(upload, ReviewItem.DIFFERENT_READING)
        notifications.on_state_change(station, race_key, before, state)
        observations.sync(station, race_key)
    key = station_results_cache_key(race_key, station.code)
    cache.delete(key)
    if transaction.get_connection().in_atomic_block:
        transaction.on_commit(lambda: cache.delete(key))
    return record


def publish(station, race_key, tally):
    """Replace the station's row in the public result tables with the tally,
    or remove it when there is none."""
    race = RACES[race_key]
    race.results_model.objects.filter(polling_station=station).delete()
    if race_key == "president":
        PollingStationPresidentialExtras.objects.filter(
            polling_station=station
        ).delete()
    if tally is None:
        return
    # A candidate removed after the upload was made has no row.
    standing = set(
        Aspirant.objects.filter(
            pk__in=[int(c) for c in tally["votes"]], level=race_key
        ).values_list("pk", flat=True)
    )
    race.results_model.objects.bulk_create(
        race.results_model(
            polling_station=station,
            votes=votes,
            **{race.candidate_field + "_id": int(candidate)},
        )
        for candidate, votes in tally["votes"].items()
        if int(candidate) in standing
    )
    if race_key == "president":
        PollingStationPresidentialExtras.objects.create(
            polling_station=station,
            rejected_votes=tally["rejected"],
            disputed_votes=tally["disputed"],
            valid_votes_cast=sum(tally["votes"].values()),
        )


def station_states(stations, race_key):
    """Latest state per station, including disputes without a published row."""
    return dict(
        ResultState.objects.filter(polling_station__in=stations, race=race_key)
        .order_by("polling_station_id", "-created_at", "-pk")
        .distinct("polling_station_id")
        .values_list("polling_station_id", "state")
    )


KIND_NAMES = {PERSON: ("person", "people"), REVIEWER: ("reviewer", "reviewers")}


def support_label(tally):
    """The number and kind of a tally's supports, e.g. "2 people"."""
    counts = {}
    for support in tally["supports"]:
        counts[support["kind"]] = counts.get(support["kind"], 0) + 1
    return " and ".join(
        f"{n} {KIND_NAMES[kind][0 if n == 1 else 1]}" for kind, n in counts.items()
    )


def confirmed_tallies(record):
    """The confirmed tallies of a state record, most supports first."""
    if record is None or record.state == ResultState.WAITING:
        return []
    return [t for t in record.tallies if t["count"] >= CONFIRMING_SUPPORTS]
