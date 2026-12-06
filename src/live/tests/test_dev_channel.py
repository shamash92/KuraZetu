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


def client(signed_in):
    api = APIClient()
    if signed_in:
        user = get_user_model().objects.create_user(
            phone_number="+254700000001", password="test-password-only"
        )
        api.force_authenticate(user)
    return api


@override_settings(DEBUG=True, **CHANNEL)
def test_signed_in_user_gets_the_dev_channel():
    response = client(signed_in=True).get(reverse("live_dev_channel_api"))

    assert response.status_code == 200
    assert response.json() == {
        "ingest_url": CHANNEL["AWS_IVS_INGEST_SERVER_URL"],
        "stream_key": CHANNEL["AWS_IVS_STREAM_KEY"],
        "playback_url": CHANNEL["AWS_IVS_PLAYBACK_URL"],
    }


@override_settings(DEBUG=True, **CHANNEL)
def test_signed_out_user_gets_nothing():
    response = client(signed_in=False).get(reverse("live_dev_channel_api"))

    assert response.status_code == 401
    assert "stream_key" not in response.content.decode()


@override_settings(DEBUG=False, **CHANNEL)
def test_channel_is_hidden_when_debug_is_off():
    response = client(signed_in=True).get(reverse("live_dev_channel_api"))

    assert response.status_code == 404
