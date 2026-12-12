import io
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import connections
from django.utils import timezone

import pytest
from PIL import Image
from rest_framework.test import APIClient

from results import confirmation, observations, review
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
from stations.models import PollingCenter, Ward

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
def other_centre(ward):
    other = Ward.objects.create(name="Other", number=2, constituency=ward.constituency)
    return PollingCenter.objects.create(name="Other", code="002", ward=other)


@pytest.fixture
def reviewer(other_centre):
    account, api_client = person("+254700900001")
    account.polling_center = other_centre
    account.save()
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
            "held_until": item["held_until"],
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


def test_an_unreadable_photo_gives_no_support_and_stays_in_the_queue(
    reviewer, differing, station
):
    item = reviewer.post("/api/results/review/next/").data

    reviewer.post(
        f"/api/results/review/items/{item['id']}/skip/",
        {"reason": "unreadable", "part": "whole", "held_until": item["held_until"]},
        format="json",
    )

    assert ReviewItem.objects.get(pk=item["id"]).closed_at is None
    assert public(station)["state"] == ResultState.WAITING


def test_a_skipped_item_is_not_offered_to_that_reviewer_again(reviewer, differing):
    first = reviewer.post("/api/results/review/next/").data
    reviewer.post(
        f"/api/results/review/items/{first['id']}/skip/",
        {"held_until": first["held_until"]},
        format="json",
    )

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
    context = staff.get("/api/results/dashboard/").data
    assert context["reviewer_applications"] == 1
    assert context["reviews_url"] == "/ui/review/"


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
    context = api_client.get("/api/results/dashboard/").data
    assert context["reviewer_applications"] is None
    assert context["reviews_url"] is None


def test_staff_approval_lets_the_applicant_review_and_is_recorded(other_centre):
    applicant, api_client = person("+254700900006")
    api_client.post("/api/results/review/apply/")
    applicant.polling_center = other_centre
    applicant.save()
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


def test_only_staff_see_the_queue_and_which_items_are_held(
    reviewer, differing, mca_candidates, station
):
    item = reviewer.post("/api/results/review/next/").data
    read(reviewer, item, mca_candidates, (10, 11))
    other, other_client = person("+254700900009")
    other.polling_center = reviewer.account.polling_center
    other.save()
    other_client.post("/api/results/review/apply/")
    ReviewerGrant.objects.filter(account=other).update(status=ReviewerGrant.APPROVED)
    other_client.post("/api/results/review/next/")

    assert reviewer.get("/api/results/review/queue/").status_code == 403
    _, staff = staff_member()
    page = staff.get("/api/results/review/queue/").data
    assert page["page"] == 1 and page["total"] == 2
    queue = page["items"]

    centre = station.polling_center
    assert sorted(
        (row["readings"], row["held"], row["station"], row["county"], row["race"])
        for row in queue
    ) == [
        (0, None, centre.name, centre.ward.constituency.county.name, "mca"),
        (1, "other", centre.name, centre.ward.constituency.county.name, "mca"),
    ]


def test_an_approved_reviewer_gets_the_reviews_link(reviewer):
    assert reviewer.get("/api/results/dashboard/").data["reviews_url"] == "/ui/review/"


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
    comparison = MachineCheck.objects.create(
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

    original = comparison.reply
    for bad in (None, {}, {"differences": []}, {"differences": [None]}):
        comparison.reply = bad
        comparison.save(update_fields=["reply"])
        assert reviewer.get("/api/results/review/").data["comparison"] is None
        assert (
            reviewer.get(f"/api/results/review/items/{item.pk}/history/").data[
                "changed_form"
            ]
            is None
        )
    _, operator = staff_member()
    assert (
        "restore"
        in operator.get("/api/results/review/queue/").data["items"][0]["reason"]
    )
    assert reviewer.post("/api/results/review/next/").status_code == 204
    comparison.reply = original
    comparison.reference = changed
    comparison.save()
    assert reviewer.get("/api/results/review/").data["comparison"] is None
    comparison.reference = earlier
    comparison.save()
    assert reviewer.get("/api/results/review/").data["comparison"] == item.pk

    history = reviewer.get(f"/api/results/review/items/{item.pk}/history/").data
    assert history["changed_form"]["earlier_photo"].endswith(photo)
    response = reviewer.get(photo)
    assert response.status_code == 200
    assert response["Content-Type"] == "image/jpeg"

    url = f"/api/results/review/items/{item.pk}/differences/"
    answers = {"answers": {"0": "seen"}, "choice": "second"}
    assert (
        reviewer.post(
            url, {**answers, "answers": {"1": "seen"}}, format="json"
        ).status_code
        == 400
    )
    assert reviewer.post(url, answers, format="json").status_code == 204
    assert public(station)["state"] == ResultState.WAITING
    for n, choice in enumerate(("first", "second")):
        account, client = person(f"+25470090003{n}")
        account.polling_center = reviewer.account.polling_center
        account.save()
        ReviewerGrant.objects.create(account=account, status=ReviewerGrant.APPROVED)
        given = client.post("/api/results/review/next/").data
        assert read(client, given, mca_candidates, (10, 12)).status_code == 201
        assert (
            client.post(url, {**answers, "choice": choice}, format="json").status_code
            == 204
        )
        if choice == "first":
            assert public(station)["tallies"] == []
            stats = operator.get("/api/results/review/stats/").data
            assert stats["unresolved"] == 1
            assert stats["read_twice"] == 1 and stats["readings_differ"] == 0
            seen = client.get("/api/results/review/stats/").data
            assert seen["mine"] == 1 and seen["read_twice"] == 1
            assert "waiting" not in seen and "unresolved" not in seen
    assert public(station)["state"] == ResultState.CONFIRMED
    assert confirmation.current(station, "mca").tallies[0]["votes"] == changed.votes
    ReviewerGrant.objects.filter(account=reviewer.account).update(
        status=ReviewerGrant.REMOVED
    )
    assert reviewer.get(photo).status_code == 403
    assert (
        reviewer.get(f"/api/results/review/items/{item.pk}/history/").status_code == 403
    )
    assert reviewer.post(url, answers, format="json").status_code == 403


def test_skip_ends_photo_access_and_removed_reviewers_lose_history(reviewer, differing):
    item = reviewer.post("/api/results/review/next/").data
    assert reviewer.post("/api/results/review/next/").data == item
    base = f"/api/results/review/items/{item['id']}/"
    reviewer.post(base + "skip/", {"held_until": item["held_until"]}, format="json")
    assert reviewer.get(base + "photo/").status_code == 404
    ReviewerGrant.objects.filter(account=reviewer.account).update(
        status=ReviewerGrant.REMOVED
    )
    assert reviewer.get("/api/results/review/mine/").status_code == 403


def test_missing_registration_and_party_roles_prevent_assignment(reviewer, differing):
    reviewer.account.role = "party_agent"
    reviewer.account.save()
    assert reviewer.post("/api/results/review/next/").status_code == 403
    reviewer.account.role = "voter"
    reviewer.account.polling_center = None
    reviewer.account.save()
    assert reviewer.post("/api/results/review/next/").status_code == 403


def test_reclaiming_a_photo_does_not_revive_an_old_draft(
    reviewer, differing, mca_candidates
):
    first = reviewer.post("/api/results/review/next/").data
    ReviewItem.objects.filter(pk=first["id"]).update(held_until=timezone.now())
    current = reviewer.post("/api/results/review/next/").data
    assert current["id"] == first["id"]
    assert read(reviewer, first, mca_candidates, (10, 11)).status_code == 400
    assert read(reviewer, current, mca_candidates, (10, 11)).status_code == 201


@pytest.mark.django_db(transaction=True)
def test_two_tabs_claim_the_same_photo(reviewer, differing):
    start = Barrier(2)

    def claim():
        try:
            start.wait(timeout=10)
            return review.next_item(reviewer.account).pk
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = [pool.submit(claim) for _ in range(2)]
        assert claims[0].result(timeout=15) == claims[1].result(timeout=15)
    assert ReviewItem.objects.filter(held_by=reviewer.account).count() == 1


def test_reviewer_observations_replace_machine_totals_without_changing_support(
    reviewer, station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    original = ResultUpload.objects.get()
    reading(station, mca_candidates, (10, 11))
    MachineCheck.objects.create(
        kind=MachineCheck.READ,
        upload=original,
        polling_station=station,
        race="mca",
        input={},
        status=MachineCheck.DONE,
        reply={
            "totals": {"valid_votes_in_counts": {"value": 22, "legibility": "clear"}}
        },
    )
    assert observations.flags(station, "mca") == ["Arithmetic"]
    review.add_item(original, ReviewItem.ARITHMETIC)
    given = reviewer.post("/api/results/review/next/").data
    changed = {**ANSWERS, "figure_changed": "yes", "stamp": "cannot_tell"}
    assert (
        read(reviewer, given, mca_candidates, (10, 11), checklist=changed).status_code
        == 201
    )
    assert observations.for_photo(original) == ("Reviewer", changed)
    assert observations.flags(station, "mca") == ["Visible figure change"]
    assert confirmation.current(station, "mca").tallies[0]["count"] == 3
    other, client = person("+254700900084")
    other.polling_center = reviewer.account.polling_center
    other.save()
    ReviewerGrant.objects.create(account=other, status=ReviewerGrant.APPROVED)
    given = client.post("/api/results/review/next/").data
    assert read(client, given, mca_candidates, (10, 11)).status_code == 201
    assert observations.flags(station, "mca") == ["Reviewers disagree"]
    assert public(station)["state"] == ResultState.CONFIRMED


def test_extra_readings_stay_blind_and_leave_completion_time_alone(
    reviewer, station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    original = ResultUpload.objects.get()
    item = review.add_item(original, ReviewItem.UPLOADER_ASKED)
    given = reviewer.post("/api/results/review/next/").data
    assert read(reviewer, given, mca_candidates, (10, 11)).status_code == 201
    item.refresh_from_db()
    completed = item.closed_at
    assert completed and reviewer.post("/api/results/review/next/").status_code == 204

    account, other = person("+254700900082")
    account.polling_center = reviewer.account.polling_center
    account.save()
    ReviewerGrant.objects.create(account=account, status=ReviewerGrant.APPROVED)
    home = other.get("/api/results/review/").data
    assert home["additional"] and home["counts"] == {"priority": 0, "other": 0}
    given = other.post("/api/results/review/next/").data
    assert given["id"] == item.pk and "votes" not in given and "reason" not in given
    assert other.get(f"/api/results/review/items/{item.pk}/history/").status_code == 404
    assert other.post("/api/results/review/next/").data == given
    assert read(other, given, mca_candidates, (10, 11)).status_code == 201
    item.refresh_from_db()
    assert item.closed_at == completed and item.reviews.count() == 2
    assert other.post("/api/results/review/next/").status_code == 204
    assert confirmation.current(station, "mca").tallies[0]["count"] == 3
