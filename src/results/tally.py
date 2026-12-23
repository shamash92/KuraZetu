import random
from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Sum

from results.models import Aspirant
from results.races import (
    NATIONAL_PRESIDENTIAL_CACHE_KEY,
    RACES,
    area_results_cache_key,
    station_results_cache_key,
)
from stations.models import Constituency, PollingCenter, PollingStation, Ward

_LOCK_TIMEOUT_SECONDS = 10
_JITTER_RATIO = 0.15


def _stale_key(cache_key: str) -> str:
    return f"{cache_key}:stale"


def _lock_key(cache_key: str) -> str:
    return f"{cache_key}:lock"


def _jittered_timeout(base_timeout: int) -> int:
    if base_timeout <= 1:
        return base_timeout
    spread = max(1, int(base_timeout * _JITTER_RATIO))
    return max(1, base_timeout + random.randint(-spread, spread))


def cached_tally(cache_key: str, compute_fn, *, timeout: int | None = None):
    """
    Read a tally from cache with single-flight rebuild and jittered TTL.

    If another worker is already rebuilding the key on expiry, serve the last
    stale value while it refreshes instead of stampeding the database.
    """
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    base_timeout = (
        timeout
        if timeout is not None
        else getattr(settings, "RESULTS_TALLY_CACHE_TIMEOUT", 30)
    )
    lock_key = _lock_key(cache_key)
    stale_key = _stale_key(cache_key)

    acquired = cache.add(lock_key, 1, timeout=_LOCK_TIMEOUT_SECONDS)
    if not acquired:
        stale = cache.get(stale_key)
        if stale is not None:
            return stale

    try:
        value = compute_fn()
        ttl = _jittered_timeout(base_timeout)
        cache.set(cache_key, value, timeout=ttl)
        cache.set(stale_key, value, timeout=max(ttl * 4, ttl + 60))
        return value
    finally:
        if acquired:
            cache.delete(lock_key)


def _station_with_area(station):
    if (
        PollingStation.polling_center.is_cached(station)
        and PollingCenter.ward.is_cached(station.polling_center)
        and Ward.constituency.is_cached(station.polling_center.ward)
        and Constituency.county.is_cached(station.polling_center.ward.constituency)
    ):
        return station
    return (
        PollingStation.objects.select_related(
            "polling_center__ward__constituency__county"
        )
        .filter(pk=station.pk)
        .first()
    )


def invalidate_station_caches(station, race_key: str) -> None:
    """Clear cached station, area, and national tallies affected by a write."""
    keys = [station_results_cache_key(race_key, station.code)]
    race = RACES.get(race_key)
    if race is not None:
        loaded = _station_with_area(station)
        if loaded is not None:
            ward = loaded.polling_center.ward
            constituency = ward.constituency
            county = constituency.county
            if race.scope == "national":
                tally_keys = [
                    NATIONAL_PRESIDENTIAL_CACHE_KEY,
                    area_results_cache_key("county", county.pk, race.key),
                ]
            elif race.scope == "county":
                tally_keys = [area_results_cache_key("county", county.pk, race.key)]
            elif race.scope == "constituency":
                tally_keys = [
                    area_results_cache_key("constituency", constituency.pk, race.key)
                ]
            else:
                tally_keys = [area_results_cache_key("ward", ward.pk, race.key)]
            for key in tally_keys:
                keys.append(key)
                keys.append(_stale_key(key))

    cache.delete_many(keys)
    if transaction.get_connection().in_atomic_block:
        transaction.on_commit(lambda: cache.delete_many(keys))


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
