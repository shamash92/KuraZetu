from datetime import timedelta
from importlib import import_module

from django.apps import apps
from django.contrib.auth import get_user_model
from django.utils import timezone

import pytest
from rest_framework.test import APIClient

from accounts.deletion import delete_account
from accounts.phone_verification import fake_sms_gateway
from results import agents, tasks
from results.agents import TAG
from results.models import (
    AgentInvitation,
    ApprovedAgent,
    Party,
    PartyRepresentative,
    ResultUpload,
    ReviewerGrant,
)
from results.test_confirmation import public, reading
from results.test_uploads import (  # noqa: F401 (pytest fixtures)
    mca_candidates,
    private_uploads,
    station,
    ward,
)

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def representative(mca_candidates):
    account = User.objects.create_user(phone_number="+254700800001", password="pw")
    PartyRepresentative.objects.create(account=account, party=mca_candidates[0].party)
    api_client = APIClient()
    api_client.force_authenticate(account)
    return api_client


def uploader():
    """The account that made the latest upload, made an agent's."""
    account = ResultUpload.objects.latest("created_at").added_by
    account.is_phone_verified = True
    account.save()
    return account


def verified(phone):
    account = User.objects.create_user(phone_number=phone, password="pw")
    account.is_phone_verified = True
    account.save()
    return account


def client_for(account):
    api_client = APIClient()
    api_client.force_authenticate(account)
    return api_client


def invite(representative, *phones):
    return representative.post(
        "/api/results/agents/", {"phones": list(phones)}, format="json"
    ).data


def accept(account):
    """The account accepts its one open invitation."""
    found = client_for(account).get("/api/results/agents/invitations/").data
    [invitation] = found["invitations"]
    return client_for(account).post(
        f"/api/results/agents/invitations/{invitation['id']}/accept/"
    )


def make_agent(representative, account):
    invite(representative, str(account.phone_number))
    assert accept(account).status_code == 204


def test_nobody_is_an_agent_until_they_accept(representative):
    person = verified("+254700800002")

    sent = invite(representative, "0700800002", "12345")

    assert sent["invited"] == ["0700800XXX"]
    assert sent["refused"] == [
        {"phone": "12XXX", "reason": "This is not a valid phone number."}
    ]
    listing = representative.get("/api/results/agents/").data
    assert listing["agents"] == []
    assert [(i["phone"], i["status"]) for i in listing["invitations"]] == [
        ("+254700800XXX", "open")
    ]

    assert accept(person).status_code == 204

    listing = representative.get("/api/results/agents/").data
    assert [a["phone"] for a in listing["agents"]] == ["+254700800002"]
    assert listing["invitations"] == []


def test_the_invitation_sms_names_the_party_and_links_to_the_app(
    representative, mca_candidates, monkeypatch, django_capture_on_commit_callbacks
):
    fake_sms_gateway.clear()
    monkeypatch.setattr(
        tasks.send_agent_invitation, "delay", tasks.send_agent_invitation
    )

    with django_capture_on_commit_callbacks(execute=True):
        invite(representative, "0700800004")

    party = mca_candidates[0].party.name
    assert list(fake_sms_gateway.sent_messages) == [
        {
            "phone_number": "+254700800004",
            "message": f"Kura Zetu: {party} invited you to be its agent. "
            "Open the app to accept: https://kurazetu.com/ui/invitation/",
        }
    ]


def test_only_the_verified_owner_of_the_number_sees_or_answers_it(representative):
    invite(representative, "0700800005")
    unverified = User.objects.create_user(phone_number="+254700800005", password="pw")
    stranger = verified("+254700800006")
    invitation = AgentInvitation.objects.get()

    assert client_for(unverified).get("/api/results/agents/invitations/").data == {
        "invitations": []
    }
    answered = client_for(stranger).post(
        f"/api/results/agents/invitations/{invitation.pk}/accept/"
    )
    assert answered.status_code == 409
    assert not ApprovedAgent.objects.exists()


def test_a_decline_ends_it_and_blocks_the_party_for_thirty_days(representative):
    person = verified("+254700800007")
    invite(representative, "0700800007")
    invitation = AgentInvitation.objects.get()

    client_for(person).post(f"/api/results/agents/invitations/{invitation.pk}/decline/")

    assert not ApprovedAgent.objects.exists()
    listing = representative.get("/api/results/agents/").data
    assert [i["status"] for i in listing["invitations"]] == ["declined"]
    AgentInvitation.objects.update(created_at=timezone.now() - timedelta(days=8))
    assert invite(representative, "0700800007")["refused"][0]["reason"] == (
        "This number declined an invitation in the last 30 days."
    )


def test_one_invitation_a_week_and_it_expires_after_fourteen_days(representative):
    person = verified("+254700800008")
    invite(representative, "0700800008")

    assert invite(representative, "0700800008")["refused"][0]["reason"] == (
        "This number was invited in the last 7 days."
    )

    AgentInvitation.objects.update(created_at=timezone.now() - timedelta(days=15))
    assert client_for(person).get("/api/results/agents/invitations/").data == {
        "invitations": []
    }
    listing = representative.get("/api/results/agents/").data
    assert [i["status"] for i in listing["invitations"]] == ["expired"]


def test_a_representative_sends_a_limited_number_a_day(representative, monkeypatch):
    monkeypatch.setattr(agents, "DAILY_INVITATIONS", 1)

    sent = invite(representative, "0700800010", "0700800011")

    assert sent["invited"] == ["0700800XXX"]
    assert sent["refused"][0]["reason"].startswith("Over today's limit of 1")


def test_reviewers_and_other_parties_agents_are_refused(representative, mca_candidates):
    reviewer = verified("+254700800012")
    ReviewerGrant.objects.create(account=reviewer, status=ReviewerGrant.APPROVED)
    other_agent = verified("+254700800013")
    other_party = Party.objects.create(name="Party Z", short_name="Z")
    ApprovedAgent.objects.create(account=other_agent, party=other_party)

    sent = invite(representative, "0700800012", "0700800013")

    assert sent["invited"] == []
    assert [r["reason"] for r in sent["refused"]] == [
        "This account is a reviewer and cannot also be an agent.",
        "This number is an agent of another party.",
    ]
    assert not AgentInvitation.objects.exists()


def test_an_agent_cannot_apply_or_be_approved_to_review(representative):
    person = verified("+254700800014")
    grant = ReviewerGrant.objects.create(account=person)
    make_agent(representative, person)
    staff = verified("+254700800015")
    staff.staff = True
    staff.save()

    assert client_for(person).post("/api/results/review/apply/").status_code == 403
    decided = client_for(staff).post(
        "/api/results/review/applications/decide/",
        {"ids": [grant.pk], "decision": "approved"},
        format="json",
    )
    assert decided.data["decided"] == []


def test_an_account_without_a_grant_sees_no_agents():
    other = APIClient()
    other.force_authenticate(verified("+254700800009"))

    assert other.get("/api/results/agents/").data == {"representative": False}


def test_an_agents_upload_shows_at_once_with_a_tag_until_confirmed(
    representative, station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    agent = uploader()
    make_agent(representative, agent)

    shown = public(station)
    [tagged] = shown["tagged"]
    assert tagged["supports"] == TAG
    assert sorted(r["votes"] for r in tagged["data"]) == [10, 11]
    # Not in the public result tables.
    assert shown["data"] == []

    reading(station, mca_candidates, (10, 11))

    shown = public(station)
    assert shown["tagged"] == []
    assert sorted(r["votes"] for r in shown["data"]) == [10, 11]


def test_revoking_an_agent_hides_their_unconfirmed_upload(
    representative, station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    agent = uploader()
    make_agent(representative, agent)
    assert public(station)["tagged"]

    approved = ApprovedAgent.objects.get(account=agent)
    representative.post(f"/api/results/agents/{approved.pk}/revoke/")

    assert public(station)["tagged"] == []


def test_the_account_role_follows_the_approval(representative):
    person = verified("+254700800020")
    make_agent(representative, person)
    person.refresh_from_db()
    assert person.role == "party_agent"

    approved = ApprovedAgent.objects.get(account=person)
    representative.post(f"/api/results/agents/{approved.pk}/revoke/")
    person.refresh_from_db()
    assert person.role == "voter"

    AgentInvitation.objects.all().delete()
    make_agent(representative, person)
    ApprovedAgent.objects.filter(account=person, revoked_at=None).first().delete()
    person.refresh_from_db()
    assert person.role == "voter"


def test_saving_the_account_after_approval_keeps_the_agent_role(mca_candidates):
    person = verified("+254700800021")
    ApprovedAgent.objects.create(account=person, party=mca_candidates[0].party)

    person.save()

    person.refresh_from_db()
    assert person.role == "party_agent"


def test_an_old_revoked_approval_does_not_change_another_role(mca_candidates):
    person = verified("+254700800022")
    approval = ApprovedAgent.objects.create(
        account=person, party=mca_candidates[0].party
    )
    approval.revoked_at = timezone.now()
    approval.save()
    User.objects.filter(pk=person.pk).update(role="observer")

    ApprovedAgent.objects.get(pk=approval.pk).save()

    person.refresh_from_db()
    assert person.role == "observer"


def test_an_agent_account_can_be_deleted(mca_candidates):
    person = verified("+254700800023")
    ApprovedAgent.objects.create(account=person, party=mca_candidates[0].party)

    delete_account(person, "app")

    assert not ApprovedAgent.objects.exists()


def test_the_migration_gives_the_role_only_to_approved_agents(mca_candidates):
    approved, self_picked, observer = (
        verified(f"+25470080003{digit}") for digit in range(3)
    )
    ApprovedAgent.objects.create(account=approved, party=mca_candidates[0].party)
    User.objects.filter(pk=approved.pk).update(role="voter")
    User.objects.filter(pk=self_picked.pk).update(role="party_agent")
    User.objects.filter(pk=observer.pk).update(role="observer")

    migration = import_module("results.migrations.0033_agent_roles_from_approvals")
    migration.sync_agent_roles(apps, None)

    roles = dict(User.objects.values_list("pk", "role"))
    assert roles[approved.pk] == "party_agent"
    assert roles[self_picked.pk] == "voter"
    assert roles[observer.pk] == "observer"


def test_only_a_representative_gets_the_agents_link(representative):
    assert (
        representative.get("/api/results/dashboard/").data["agents_url"]
        == "/ui/agents/"
    )
    other = APIClient()
    other.force_authenticate(verified("+254700800009"))
    assert other.get("/api/results/dashboard/").data["agents_url"] is None
