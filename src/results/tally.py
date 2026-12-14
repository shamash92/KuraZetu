from dataclasses import dataclass

from django.db.models import Count, Sum

from results.models import Aspirant
from stations.models import PollingStation


@dataclass(frozen=True)
class CandidateTally:
    name: str
    party: str
    party_color: str
    votes: int
    counted_streams: int
    percentage: float


def aggregate_race_tally(
    results_model,
    candidate_field,
    *,
    station_filter=None,
    results_filter=None,
):
    """
    Aggregate votes and counted streams per candidate in the database.

    Returns ``(tallies, total_stations)`` where ``tallies`` is sorted by votes
    descending and includes only candidates with recorded results.
    """
    station_qs = PollingStation.objects.all()
    if station_filter:
        station_qs = station_qs.filter(**station_filter)
    total_stations = station_qs.count()

    results_qs = results_model.objects.all()
    if results_filter:
        results_qs = results_qs.filter(**results_filter)

    totals = list(
        results_qs.values(candidate_field).annotate(
            total_votes=Sum("votes"),
            counted_streams=Count("id"),
        )
    )
    if not totals:
        return [], total_stations

    aspirants_by_id = (
        Aspirant.objects.filter(id__in=[row[candidate_field] for row in totals])
        .select_related("party")
        .in_bulk()
    )

    entries = []
    for row in totals:
        aspirant = aspirants_by_id.get(row[candidate_field])
        if aspirant is None:
            continue
        entries.append(
            (
                f"{aspirant.first_name} {aspirant.last_name}",
                aspirant.party.name,
                aspirant.party.party_colour_hex,
                row["total_votes"] or 0,
                row["counted_streams"],
            )
        )

    grand_total = sum(entry[3] for entry in entries)
    tallies = [
        CandidateTally(
            name=name,
            party=party,
            party_color=party_color,
            votes=votes,
            counted_streams=counted_streams,
            percentage=(
                round((votes / grand_total) * 100, 2) if grand_total > 0 else 0
            ),
        )
        for name, party, party_color, votes, counted_streams in entries
    ]
    tallies.sort(key=lambda item: item.votes, reverse=True)
    return tallies, total_stations
