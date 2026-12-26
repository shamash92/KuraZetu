import uuid

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command

import pytest
from rest_framework.test import APIClient

from results import confirmation
from results.location import CENTRE_MATCH, LOCATION_MISMATCH
from results.models import PollingStationMCAResults, ResultState, ResultUpload
from results.qr import UNREAD
from results.tests.conftest import public, reading

pytestmark = pytest.mark.django_db

User = get_user_model()


def figures(at):
    return sorted(row["votes"] for row in public(at)["data"])


def test_one_upload_waits_and_a_matching_second_confirms_the_tally(
    station, mca_candidates
):
    assert reading(station, mca_candidates, (10, 11)).state == ResultState.WAITING
    assert public(station)["waiting"] is True
    assert figures(station) == []

    assert reading(station, mca_candidates, (10, 11)).state == ResultState.CONFIRMED

    assert public(station)["waiting"] is False
    assert figures(station) == [10, 11]


def test_a_lone_different_reading_leaves_the_confirmed_tally_shown(
    station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 11))

    state = reading(station, mca_candidates, (10, 12))

    assert state.state == ResultState.DIFFERENT_READING
    assert figures(station) == [10, 11]


def test_two_confirmed_tallies_with_equal_support_leave_the_tables_empty(
    station, mca_candidates
):
    for counts in ((10, 11), (10, 11), (10, 12)):
        reading(station, mca_candidates, counts)

    state = reading(station, mca_candidates, (10, 12))

    assert state.state == ResultState.CONTESTED
    assert figures(station) == []
    # The tally with more supports feeds the totals.
    reading(station, mca_candidates, (10, 12))
    assert figures(station) == [10, 12]


def test_uploads_that_differ_without_support_stay_waiting(station, mca_candidates):
    reading(station, mca_candidates, (10, 11))

    assert reading(station, mca_candidates, (10, 12)).state == ResultState.WAITING
    assert figures(station) == []


def test_an_upload_that_cannot_count_gives_no_support(station, mca_candidates):
    reading(station, mca_candidates, (10, 11))

    state = reading(station, mca_candidates, (10, 11), grade=LOCATION_MISMATCH)

    assert state.state == ResultState.WAITING


def test_every_change_of_state_is_recorded_once(station, mca_candidates):
    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 11))
    confirmation.refresh(station, "mca")

    assert list(
        ResultState.objects.order_by("created_at").values_list("state", flat=True)
    ) == [ResultState.WAITING, ResultState.CONFIRMED]


def test_the_command_fills_the_public_tables_from_existing_uploads(
    station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 11))
    ResultState.objects.all().delete()
    PollingStationMCAResults.objects.all().delete()

    call_command("refresh_result_states", stdout=open("/dev/null", "w"))

    assert figures(station) == [10, 11]


def test_a_confirmed_tally_shows_its_supports(station, mca_candidates):
    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 11))

    shown = public(station)

    assert shown["state"] == ResultState.CONFIRMED
    [tally] = shown["tallies"]
    assert tally["supports"] == "2 people"
    assert sorted(row["votes"] for row in tally["data"]) == [10, 11]


def test_a_contested_station_shows_every_confirmed_tally(station, mca_candidates):
    for counts in ((10, 11), (10, 11), (10, 12), (10, 12)):
        reading(station, mca_candidates, counts)

    shown = public(station)

    assert shown["state"] == ResultState.CONTESTED
    assert [sorted(r["votes"] for r in t["data"]) for t in shown["tallies"]] == [
        [10, 11],
        [10, 12],
    ]
