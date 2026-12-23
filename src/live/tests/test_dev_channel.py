from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse

import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

CHANNEL = {
    "AWS_IVS_INGEST_SERVER_URL": "rtmps://ingest.example.test:443/app/",
    "AWS_IVS_STREAM_KEY": "sk_test_only",
    "AWS_IVS_PLAYBACK_URL": "https://playback.example.test/channel.m3u8",
}


def client(role=None, staff=False):
    api = APIClient()
    if role is not None:
        user = get_user_model().objects.create_user(
            phone_number="+254700000001", password="test-password-only"
        )
        user.role = role
        user.staff = staff
        user.save()
        api.force_authenticate(user)
    return api


def get_channel(api):
    return api.get(reverse("live_dev_channel_api"))


@pytest.mark.parametrize(
    "role, staff",
    [("party_agent", False), ("observer", False), ("voter", True)],
)
@override_settings(DEBUG=True, **CHANNEL)
def test_streamers_get_the_whole_channel(role, staff):
    response = get_channel(client(role, staff))

    assert response.status_code == 200
    assert response.json() == {
        "can_stream": True,
        "ingest_url": CHANNEL["AWS_IVS_INGEST_SERVER_URL"],
        "stream_key": CHANNEL["AWS_IVS_STREAM_KEY"],
        "playback_url": CHANNEL["AWS_IVS_PLAYBACK_URL"],
    }


@pytest.mark.parametrize("role", ["voter", "media", "candidate"])
@override_settings(DEBUG=True, **CHANNEL)
def test_other_accounts_may_only_watch(role):
    response = get_channel(client(role))

    assert response.status_code == 200
    assert response.json() == {
        "can_stream": False,
        "playback_url": CHANNEL["AWS_IVS_PLAYBACK_URL"],
    }


@override_settings(DEBUG=True, **CHANNEL)
def test_signed_out_user_gets_nothing():
    response = get_channel(client())

    assert response.status_code == 401
    assert "stream_key" not in response.content.decode()


@override_settings(DEBUG=False, **CHANNEL)
def test_channel_is_hidden_when_debug_is_off():
    response = get_channel(client("party_agent"))

    assert response.status_code == 404
