from django.contrib.auth import get_user_model

import pytest
from rest_framework.test import APIClient

from results.models import ResultState, ReviewerGrant, ReviewItem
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


def test_an_item_with_its_readings_is_still_given_once_when_the_queue_is_empty(
    reviewer, differing, mca_candidates
):
    ReviewItem.objects.update(readings_needed=1)
    first = reviewer.post("/api/results/review/next/").data
    read(reviewer, first, mca_candidates, (10, 11))
    second = reviewer.post("/api/results/review/next/").data
    read(reviewer, second, mca_candidates, (10, 11))
    assert ReviewItem.objects.filter(closed_at__isnull=True).count() == 0

    second_reviewer, other = person("+254700900009")
    other.post("/api/results/review/apply/")
    ReviewerGrant.objects.filter(account=second_reviewer).update(
        status=ReviewerGrant.APPROVED
    )
    given = other.post("/api/results/review/next/").data

    assert given["id"] in (first["id"], second["id"])
    assert read(other, given, mca_candidates, (10, 11)).status_code == 201
    assert reviewer.post("/api/results/review/next/").data is None
