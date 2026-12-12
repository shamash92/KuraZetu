from django.contrib.auth import get_user_model

import pytest

from results import confirmation, observations
from results.models import MachineCheck, ResultFlag, ResultUpload, ReviewItem
from results.test_confirmation import reading
from results.test_uploads import (  # noqa: F401 (pytest fixtures)
    mca_candidates,
    private_uploads,
    station,
    ward,
)
from stations.models import PollingStation

pytestmark = pytest.mark.django_db
User = get_user_model()


def flag(station, kind):
    return ResultFlag.objects.filter(
        polling_station=station, race="mca", kind=kind
    ).first()


def written_total(upload, value):
    MachineCheck.objects.update_or_create(
        kind=MachineCheck.READ,
        upload=upload,
        defaults={
            "polling_station": upload.polling_station,
            "race": "mca",
            "input": {},
            "status": MachineCheck.DONE,
            "reply": {
                "totals": {
                    "valid_votes_in_counts": {"value": value, "legibility": "clear"}
                }
            },
        },
    )
    confirmation.refresh(upload.polling_station, "mca")


def test_arithmetic_flag_is_saved_queues_its_photos_and_reuses_its_row(
    station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 11))
    first = ResultUpload.objects.order_by("created_at").first()

    written_total(first, 22)
    raised = flag(station, ResultFlag.ARITHMETIC)
    assert raised.withdrawn_at is None
    assert set(
        ReviewItem.objects.filter(reason=ReviewItem.ARITHMETIC).values_list(
            "upload", flat=True
        )
    ) == set(ResultUpload.objects.values_list("pk", flat=True))

    written_total(first, 21)
    assert flag(station, ResultFlag.ARITHMETIC).withdrawn_at is not None

    written_total(first, 22)
    again = flag(station, ResultFlag.ARITHMETIC)
    assert again.pk == raised.pk and again.withdrawn_at is None
    assert confirmation.current(station, "mca").state == "confirmed"


def test_only_staff_clear_a_form_changed_flag(station, mca_candidates):
    reading(station, mca_candidates, (10, 11))
    ResultUpload.objects.update(form_changed=True)
    confirmation.refresh(station, "mca")
    raised = flag(station, ResultFlag.FORM_CHANGED)
    assert raised.withdrawn_at is None

    staff = User.objects.create_user(phone_number="+254700900500", password="pw")
    observations.clear_form_changed(raised, staff)
    confirmation.refresh(station, "mca")
    cleared = flag(station, ResultFlag.FORM_CHANGED)
    assert cleared.withdrawn_at is not None and cleared.cleared_by == staff

    reading(station, mca_candidates, (10, 11))
    newest = ResultUpload.objects.order_by("-created_at").first()
    ResultUpload.objects.filter(pk=newest.pk).update(form_changed=True)
    confirmation.refresh(station, "mca")
    again = flag(station, ResultFlag.FORM_CHANGED)
    assert again.pk == raised.pk and again.withdrawn_at is None
    assert again.cleared_by is None


@pytest.mark.parametrize(
    "totals, queued",
    [((2, 4, 310), [310]), ((50, 60, 200), []), ((2, 4), [])],
)
def test_a_stream_far_above_its_centre_goes_to_reviewers(
    station, mca_candidates, totals, queued
):
    streams = [station] + [
        PollingStation.objects.create(
            polling_center=station.polling_center,
            code=f"00000010{n}",
            registered_voters=500,
        )
        for n in range(2, len(totals) + 1)
    ]
    for stream, total in zip(streams, totals):
        for _ in range(2):
            reading(stream, mca_candidates, (total, 0))

    sent = ReviewItem.objects.filter(reason=ReviewItem.STREAM_OUTLIER)
    assert sorted({sum(item.upload.votes.values()) for item in sent}) == queued
    assert all(confirmation.current(s, "mca").state == "confirmed" for s in streams)


def test_the_outlier_factor_is_a_setting(station, mca_candidates, settings):
    settings.STREAM_OUTLIER_FACTOR = 100
    other = PollingStation.objects.create(
        polling_center=station.polling_center, code="000000102", registered_voters=500
    )
    for stream, total in ((station, 4), (other, 310)):
        for _ in range(2):
            reading(stream, mca_candidates, (total, 0))
    assert not ReviewItem.objects.filter(reason=ReviewItem.STREAM_OUTLIER).exists()
