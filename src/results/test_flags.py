import pytest

from results.models import ResultFlag, ResultUpload, ReviewItem
from results.test_confirmation import public, reading
from results.test_review import ANSWERS, read, reviewer  # noqa: F401
from results.test_uploads import (  # noqa: F401 (pytest fixtures)
    mca_candidates,
    private_uploads,
    station,
    ward,
)
from stations.models import PollingStation

pytestmark = pytest.mark.django_db


def open_flags():
    return set(
        ResultFlag.objects.filter(withdrawn_at__isnull=True).values_list(
            "kind", flat=True
        )
    )


def reviewed(reviewer, station, mca_candidates, **answers):
    """Two differing uploads, and a reviewer reading of the first."""
    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 12))
    item = reviewer.post("/api/results/review/next/").data
    read(reviewer, item, mca_candidates, (10, 11), checklist={**ANSWERS, **answers})


def test_a_written_total_that_does_not_add_up_flags_the_station_quietly(
    reviewer, station, mca_candidates
):
    # The candidate figures sum to 21; the form says 25.
    reviewed(reviewer, station, mca_candidates, valid_total=25)

    assert ResultFlag.ARITHMETIC in open_flags()
    assert ReviewItem.objects.filter(reason=ReviewItem.ARITHMETIC).exists()
    shown = public(station)
    assert "flags" not in shown
    assert sorted(r["votes"] for r in shown["data"]) == [10, 11]


def test_a_changed_figure_seen_by_a_reviewer_raises_the_alteration_flag(
    reviewer, station, mca_candidates
):
    reviewed(reviewer, station, mca_candidates, figure_changed="yes")

    assert ResultFlag.ALTERATION in open_flags()


def test_votes_above_the_register_raise_the_arithmetic_flag(station, mca_candidates):
    station.registered_voters = 20
    station.save()

    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 11))

    assert ResultFlag.ARITHMETIC in open_flags()


def test_a_stream_far_above_the_others_at_its_centre_is_flagged(
    station, mca_candidates
):
    other = PollingStation.objects.create(
        polling_center=station.polling_center, code="000000102", registered_voters=500
    )
    for _ in range(2):
        reading(other, mca_candidates, (1, 1))
    for _ in range(2):
        reading(station, mca_candidates, (150, 160))

    assert ResultFlag.STREAM_OUTLIER in open_flags()
    assert ReviewItem.objects.filter(reason=ReviewItem.STREAM_OUTLIER).count() == 2


def test_a_form_changed_flag_stays_until_staff_clear_it(station, mca_candidates):
    reading(station, mca_candidates, (10, 11))
    ResultUpload.objects.update(form_changed=True)
    reading(station, mca_candidates, (10, 11))
    assert ResultFlag.FORM_CHANGED in open_flags()

    ResultUpload.objects.update(form_changed=False)
    reading(station, mca_candidates, (10, 11))

    assert ResultFlag.FORM_CHANGED in open_flags()
