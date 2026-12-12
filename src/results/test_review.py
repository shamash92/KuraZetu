import io
import uuid

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile

import pytest
from PIL import Image
from rest_framework.test import APIClient

from results import review
from results.models import (
    MachineCheck,
    ResultState,
    ResultUpload,
    ReviewerGrant,
    ReviewItem,
)
from results.review import CHECKLIST
from results.test_confirmation import public, reading
from results.test_uploads import (  # noqa: F401 (pytest fixtures)
    mca_candidates,
    private_uploads,
    station,
    ward,
)

pytestmark = pytest.mark.django_db

User = get_user_model()

ANSWERS = {
    "valid_total": 21,
    "registered_voters": "filled",
    "blank_count": "no",
    "figure_changed": "no",
    "presiding_signature": "present",
    "deputy_signature": "present",
    "stamp": "present",
    "agent_signatures": "at_least_one",
}
assert set(ANSWERS) == set(CHECKLIST)


def person(phone):
    account = User.objects.create_user(phone_number=phone, password="pw")
    account.is_phone_verified = True
    account.save()
    api_client = APIClient()
    api_client.force_authenticate(account)
    return account, api_client


@pytest.fixture
def reviewer():
    account, api_client = person("+254700900001")
    assert api_client.post("/api/results/review/apply/").status_code == 201
    ReviewerGrant.objects.filter(account=account).update(status=ReviewerGrant.APPROVED)
    api_client.account = account
    return api_client


@pytest.fixture
def differing(station, mca_candidates):
    """Two uploads that read the form differently."""
    reading(station, mca_candidates, (10, 11))
    return reading(station, mca_candidates, (10, 12))


def read(api_client, item, candidates, counts, **overrides):
    return api_client.post(
        f"/api/results/review/items/{item['id']}/reading/",
        {
            "votes": {str(c.id): n for c, n in zip(candidates, counts)},
            "rejected_votes": 2,
            "disputed_votes": 0,
            "checklist": ANSWERS,
            **overrides,
        },
        format="json",
    )


def test_an_applicant_cannot_review_until_staff_approve():
    _, api_client = person("+254700900002")
    api_client.post("/api/results/review/apply/")

    assert api_client.get("/api/results/review/").data["grant"] == "applied"
    assert api_client.post("/api/results/review/next/").status_code == 403


def test_differing_uploads_go_to_two_reviewers_first(differing):
    items = ReviewItem.objects.all()

    assert {i.reason for i in items} == {ReviewItem.DIFFERENT_READING}
    assert all(i.priority and i.readings_needed == 2 for i in items)


def test_a_blind_reviewer_reading_supports_the_tally_it_matches(
    reviewer, differing, station, mca_candidates
):
    item = reviewer.post("/api/results/review/next/").data
    # Photo, form and candidates only: no figures from anyone.
    assert "votes" not in item and len(item["candidates"]) == 2

    assert read(reviewer, item, mca_candidates, (10, 11)).status_code == 201

    shown = public(station)
    # The other upload is now a lone different reading.
    assert shown["state"] == ResultState.DIFFERENT_READING
    assert shown["tallies"][0]["supports"] == "1 person and 1 reviewer"


def test_a_reading_needs_every_checklist_answer(reviewer, differing, mca_candidates):
    item = reviewer.post("/api/results/review/next/").data

    response = read(
        reviewer, item, mca_candidates, (10, 11), checklist={"stamp": "present"}
    )

    assert response.status_code == 400
    assert response.data["code"] == "checklist"


def test_earlier_reviews_show_only_after_the_reviewers_own(
    reviewer, differing, mca_candidates
):
    item = reviewer.post("/api/results/review/next/").data
    history = f"/api/results/review/items/{item['id']}/history/"
    assert reviewer.get(history).status_code == 404

    read(reviewer, item, mca_candidates, (10, 11))

    shown = reviewer.get(history).data
    assert shown["own"]["source"] == "KuraZetu reviewer"
    assert "equals_uploader" in shown


def test_a_reviewer_never_gets_an_upload_from_their_own_ward(
    reviewer, differing, station
):
    account = reviewer.account
    account.polling_center = station.polling_center
    account.save()

    assert reviewer.post("/api/results/review/next/").status_code == 204


def test_an_unreadable_photo_gives_no_support_and_leaves_the_queue(
    reviewer, differing, station
):
    item = reviewer.post("/api/results/review/next/").data

    reviewer.post(
        f"/api/results/review/items/{item['id']}/skip/",
        {"reason": "unreadable", "part": "whole"},
        format="json",
    )

    assert ReviewItem.objects.get(pk=item["id"]).closed_at is not None
    assert public(station)["state"] == ResultState.WAITING


def test_a_skipped_item_is_not_offered_to_that_reviewer_again(reviewer, differing):
    first = reviewer.post("/api/results/review/next/").data
    reviewer.post(f"/api/results/review/items/{first['id']}/skip/", {}, format="json")

    second = reviewer.post("/api/results/review/next/").data

    assert second["id"] != first["id"]


def staff_member():
    account, api_client = person("+254700900090")
    account.staff = True
    account.save()
    return account, api_client


def test_staff_see_open_applications_with_masked_phones(station):
    applicant, api_client = person("+254700900003")
    applicant.polling_center = station.polling_center
    applicant.save()
    api_client.post("/api/results/review/apply/")
    unverified, _ = person("+254700900004")
    ReviewerGrant.objects.create(account=unverified)
    unverified.is_phone_verified = False
    unverified.save()
    _, staff = staff_member()

    found = staff.get("/api/results/review/applications/").data["applications"]

    ward = station.polling_center.ward
    assert [(a["phone"], a["ward"], a["county"]) for a in found] == [
        ("+254700900XXX", ward.name, ward.constituency.county.name)
    ]
    assert staff.get("/api/results/dashboard/").data["reviewer_applications"] == 1


def test_only_staff_see_or_decide_applications():
    applicant, api_client = person("+254700900005")
    api_client.post("/api/results/review/apply/")
    grant = ReviewerGrant.objects.get(account=applicant)

    assert api_client.get("/api/results/review/applications/").status_code == 403
    assert (
        api_client.post(
            "/api/results/review/applications/decide/",
            {"ids": [grant.pk], "decision": "approved"},
            format="json",
        ).status_code
        == 403
    )
    assert (
        api_client.get("/api/results/dashboard/").data["reviewer_applications"] is None
    )


def test_staff_approval_lets_the_applicant_review_and_is_recorded():
    applicant, api_client = person("+254700900006")
    api_client.post("/api/results/review/apply/")
    grant = ReviewerGrant.objects.get(account=applicant)
    staff_account, staff = staff_member()

    response = staff.post(
        "/api/results/review/applications/decide/",
        {"ids": [grant.pk], "decision": "approved"},
        format="json",
    )

    assert response.data["decided"] == [grant.pk]
    grant.refresh_from_db()
    assert grant.decided_by == staff_account and grant.decided_at is not None
    assert api_client.get("/api/results/review/").data["may_review"] is True


def test_an_unverified_phone_cannot_be_approved_or_review():
    applicant, api_client = person("+254700900007")
    api_client.post("/api/results/review/apply/")
    grant = ReviewerGrant.objects.get(account=applicant)
    applicant.is_phone_verified = False
    applicant.save()
    _, staff = staff_member()

    response = staff.post(
        "/api/results/review/applications/decide/",
        {"ids": [grant.pk], "decision": "approved"},
        format="json",
    )

    assert response.data["decided"] == []
    ReviewerGrant.objects.filter(pk=grant.pk).update(status=ReviewerGrant.APPROVED)
    assert api_client.get("/api/results/review/").data["may_review"] is False
    assert api_client.post("/api/results/review/next/").status_code == 403


def test_reviewers_see_the_queue_and_which_items_are_held(
    reviewer, differing, mca_candidates, station
):
    item = reviewer.post("/api/results/review/next/").data
    read(reviewer, item, mca_candidates, (10, 11))
    other, other_client = person("+254700900009")
    other_client.post("/api/results/review/apply/")
    ReviewerGrant.objects.filter(account=other).update(status=ReviewerGrant.APPROVED)
    other_client.post("/api/results/review/next/")

    queue = reviewer.get("/api/results/review/queue/").data["items"]

    centre = station.polling_center
    assert sorted(
        (row["readings"], row["held"], row["station"], row["county"], row["race"])
        for row in queue
    ) == [
        (0, None, centre.name, centre.ward.constituency.county.name, "mca"),
        (1, "other", centre.name, centre.ward.constituency.county.name, "mca"),
    ]


def test_an_applicant_cannot_see_the_queue():
    _, api_client = person("+254700900008")
    api_client.post("/api/results/review/apply/")

    assert api_client.get("/api/results/review/queue/").status_code == 403


def jpeg():
    buffer = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(buffer, "JPEG")
    return ContentFile(buffer.getvalue(), "form.jpg")


def test_the_earlier_photo_of_a_changed_form_opens_after_the_reading(
    reviewer, station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    earlier = ResultUpload.objects.get()
    earlier.photo.save("earlier.jpg", jpeg())
    later, _ = person("+254700900010")
    changed = ResultUpload.objects.create(
        key=uuid.uuid4(),
        added_by=later,
        polling_station=station,
        race="mca",
        votes={str(c.id): n for c, n in zip(mca_candidates, (10, 12))},
        rejected_votes=2,
        disputed_votes=0,
        quality_checked=True,
        location_grade=earlier.location_grade,
        server_qr_result=earlier.server_qr_result,
        form_changed=True,
        disputes=earlier,
    )
    changed.photo.save("changed.jpg", jpeg())
    read_check = MachineCheck.objects.create(
        kind=MachineCheck.READ,
        upload=changed,
        polling_station=station,
        race="mca",
        input={},
        status=MachineCheck.DONE,
    )
    MachineCheck.objects.create(
        kind=MachineCheck.COMPARE,
        read_check=read_check,
        reference=earlier,
        polling_station=station,
        race="mca",
        input={},
        status=MachineCheck.DONE,
        reply={
            "differences": [
                {"part": "candidate_votes", "kind": "figure_reads_differently"}
            ]
        },
    )
    item = review.add_item(changed, ReviewItem.CHANGED_FORM)
    photo = f"/api/results/review/items/{item.pk}/earlier-photo/"

    assert reviewer.get(photo).status_code == 404
    given = reviewer.post("/api/results/review/next/").data
    assert given["id"] == item.pk
    read(reviewer, given, mca_candidates, (10, 12))

    history = reviewer.get(f"/api/results/review/items/{item.pk}/history/").data
    assert history["changed_form"]["earlier_photo"].endswith(photo)
    response = reviewer.get(photo)
    assert response.status_code == 200
    assert response["Content-Type"] == "image/jpeg"
