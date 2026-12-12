from django.contrib.auth import get_user_model

import pytest
from rest_framework.test import APIClient

from results.agents import TAG
from results.models import ApprovedAgent, PartyRepresentative, ResultUpload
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


def test_a_representative_registers_agents_with_verified_accounts_only(
    representative,
):
    verified("+254700800002")

    response = representative.post(
        "/api/results/agents/",
        {"phones": ["0700800002", "0700800003"]},
        format="json",
    )

    assert response.data["approved"] == ["+254700800002"]
    assert response.data["refused"][0]["phone"] == "0700800XXX"
    listing = representative.get("/api/results/agents/").data
    assert [a["phone"] for a in listing["agents"]] == ["+254700800002"]
    assert listing["refused"][0]["reason"].startswith("No account")
    assert listing["refused"][0]["phone"] == "0700800XXX"


def test_an_account_without_a_grant_sees_no_agents():
    other = APIClient()
    other.force_authenticate(verified("+254700800009"))

    assert other.get("/api/results/agents/").data == {"representative": False}


def test_an_agents_upload_shows_at_once_with_a_tag_until_confirmed(
    representative, station, mca_candidates
):
    reading(station, mca_candidates, (10, 11))
    agent = uploader()
    representative.post(
        "/api/results/agents/", {"phones": [str(agent.phone_number)]}, format="json"
    )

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
    representative.post(
        "/api/results/agents/", {"phones": [str(agent.phone_number)]}, format="json"
    )
    assert public(station)["tagged"]

    approved = ApprovedAgent.objects.get(account=agent)
    representative.post(f"/api/results/agents/{approved.pk}/revoke/")

    assert public(station)["tagged"] == []


def test_only_a_representative_gets_the_agents_link(representative):
    assert (
        representative.get("/api/results/dashboard/").data["agents_url"]
        == "/ui/agents/"
    )
    other = APIClient()
    other.force_authenticate(verified("+254700800009"))
    assert other.get("/api/results/dashboard/").data["agents_url"] is None
