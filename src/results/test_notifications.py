from django.contrib.auth import get_user_model

import pytest
from rest_framework.test import APIClient

from results.models import (
    Notification,
    NotificationSwitch,
    PartyRepresentative,
    ResultUpload,
)
from results.test_confirmation import reading
from results.test_review import read, reviewer  # noqa: F401 (pytest fixture)
from results.test_uploads import (  # noqa: F401 (pytest fixtures)
    mca_candidates,
    private_uploads,
    station,
    ward,
)

pytestmark = pytest.mark.django_db

User = get_user_model()


def kinds():
    return list(Notification.objects.order_by("pk").values_list("kind", flat=True))


def inbox(account):
    api_client = APIClient()
    api_client.force_authenticate(account)
    return api_client.get("/api/results/notifications/").data


def test_a_confirmed_result_tells_people_at_that_centre_without_counts(
    station, mca_candidates
):
    voter = User.objects.create_user(phone_number="+254700700001", password="pw")
    voter.polling_center = station.polling_center
    voter.save()
    elsewhere = User.objects.create_user(phone_number="+254700700002", password="pw")

    reading(station, mca_candidates, (10, 11))
    assert kinds() == []
    reading(station, mca_candidates, (10, 11))

    [note] = [n for n in inbox(voter) if n["kind"] == Notification.CONFIRMED_RESULT]
    assert "10" not in note["text"] and "11" not in note["text"]
    assert inbox(elsewhere) == []
    # The only station in the ward is confirmed: the 90% milestone, alone.
    assert (
        Notification.objects.filter(kind=Notification.MILESTONE)
        .get()
        .key.endswith(":90")
    )


def test_a_confirmed_result_is_announced_once(station, mca_candidates):
    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 12))
    reading(station, mca_candidates, (10, 11))

    assert kinds().count(Notification.CONFIRMED_RESULT) == 1


def test_different_readings_alert_representatives_and_reviewers_only(
    station, mca_candidates
):
    representative = User.objects.create_user(
        phone_number="+254700700003", password="pw"
    )
    PartyRepresentative.objects.create(
        account=representative, party=mca_candidates[0].party
    )
    voter = User.objects.create_user(phone_number="+254700700004", password="pw")
    voter.polling_center = station.polling_center
    voter.save()

    for counts in ((10, 11), (10, 11), (10, 12)):
        reading(station, mca_candidates, counts)

    texts = [n["text"] for n in inbox(representative)]
    assert any("Different readings were received" in t for t in texts)
    assert not any("Different" in n["text"] for n in inbox(voter))
    assert Notification.REVIEWS_WAITING in kinds()


def test_an_arithmetic_alert_is_soft_until_a_reviewer_sees_it(
    reviewer, station, mca_candidates
):
    from results.test_review import ANSWERS

    station.registered_voters = 20
    station.save()
    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 11))
    assert Notification.objects.get(kind=Notification.ARITHMETIC).level == "soft"

    item = reviewer.post("/api/results/review/next/").data
    read(reviewer, item, mca_candidates, (10, 11), checklist=ANSWERS)

    assert set(
        Notification.objects.filter(kind=Notification.ARITHMETIC).values_list(
            "level", flat=True
        )
    ) == {"soft", "confirmed"}


def test_staff_can_stop_a_kind_of_notification(station, mca_candidates):
    NotificationSwitch.objects.create(kind=Notification.CONFIRMED_RESULT)

    reading(station, mca_candidates, (10, 11))
    reading(station, mca_candidates, (10, 11))

    assert Notification.CONFIRMED_RESULT not in kinds()
    assert ResultUpload.objects.count() == 2


def test_a_party_reviewer_reads_an_alerted_item_without_adding_support(
    station, mca_candidates
):
    from results.models import ResultState, ReviewerGrant
    from results.test_confirmation import public
    from results.test_review import ANSWERS, person

    representative = User.objects.create_user(
        phone_number="+254700700010", password="pw"
    )
    PartyRepresentative.objects.create(
        account=representative, party=mca_candidates[0].party
    )
    nominee, party_reviewer = person("+254700700011")
    nominating = APIClient()
    nominating.force_authenticate(representative)
    assert (
        nominating.post(
            "/api/results/agents/reviewers/", {"phone": "0700700011"}, format="json"
        ).status_code
        == 201
    )
    ReviewerGrant.objects.filter(account=nominee).update(status=ReviewerGrant.APPROVED)
    for counts in ((10, 11), (10, 11), (10, 12)):
        reading(station, mca_candidates, counts)

    home = party_reviewer.get("/api/results/review/").data
    assert home["party_reviewer"] and home["items"]
    assert party_reviewer.post("/api/results/review/next/").status_code == 403
    item = party_reviewer.post(
        f"/api/results/review/items/{home['items'][0]['id']}/take/"
    ).data
    assert read(party_reviewer, item, mca_candidates, (10, 12)).status_code == 201

    assert public(station)["state"] == ResultState.DIFFERENT_READING
