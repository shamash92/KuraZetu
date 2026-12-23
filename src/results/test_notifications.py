import uuid

from django.contrib.auth import get_user_model

import pytest
from rest_framework.test import APIClient

from results import observations, review
from results.models import (
    MachineCheck,
    Notification,
    NotificationSwitch,
    PartyRepresentative,
    ResultUpload,
    ReviewerGrant,
    ReviewItem,
)
from results.test_confirmation import reading
from results.test_review import (  # noqa: F401 (pytest fixtures)
    ANSWERS,
    jpeg,
    other_centre,
    person,
    read,
    reviewer,
)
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


def test_a_form_changed_alert_is_confirmed_only_when_two_reviewers_see_it(
    reviewer, station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    earlier = ResultUpload.objects.get()
    earlier.photo.save("earlier.jpg", jpeg())
    later, _ = person("+254700700020")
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
    MachineCheck.objects.create(
        kind=MachineCheck.COMPARE,
        read_check=MachineCheck.objects.create(
            kind=MachineCheck.READ,
            upload=changed,
            polling_station=station,
            race="mca",
            input={},
            status=MachineCheck.DONE,
        ),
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
    observations.sync(station, "mca")

    def levels():
        return set(
            Notification.objects.filter(kind=Notification.FORM_CHANGED).values_list(
                "level", flat=True
            )
        )

    assert levels() == {"soft"}
    clients = [reviewer]
    for n in range(2):
        account, client = person(f"+25470070003{n}")
        account.polling_center = reviewer.account.polling_center
        account.save()
        ReviewerGrant.objects.create(account=account, status=ReviewerGrant.APPROVED)
        clients.append(client)
    url = f"/api/results/review/items/{item.pk}/differences/"
    # Different photo choices keep the item open for the third reviewer.
    for client, answer, choice, expected in zip(
        clients,
        ("seen", "not_seen", "seen"),
        ("second", "first", "cannot_tell"),
        ({"soft"}, {"soft"}, {"soft", "confirmed"}),
    ):
        given = client.post("/api/results/review/next/").data
        assert given["id"] == item.pk
        checklist = {**ANSWERS, "valid_total": 22}
        assert (
            read(
                client, given, mca_candidates, (10, 12), checklist=checklist
            ).status_code
            == 201
        )
        assert (
            client.post(
                url, {"answers": {"0": answer}, "choice": choice}, format="json"
            ).status_code
            == 204
        )
        assert levels() == expected
