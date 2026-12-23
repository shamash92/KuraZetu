from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import Client
from django.urls import reverse

import pytest
from rest_framework.test import APIClient

User = get_user_model()

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("path", ["/api/accounts/signup/", "/api/accounts/login/"])
def test_the_legacy_token_routes_are_gone(path):
    assert APIClient().post(path, {}, format="json").status_code == 404


def test_legacy_password_reset_route_redirects_to_otp_flow(client):
    response = client.get(reverse("password_reset"))

    assert response.status_code == 302
    assert response["Location"] == "/ui/password-reset/"


class TestPushTokenView:
    def test_authenticated_user_can_update_their_push_token(self):
        user = User.objects.create_user(
            phone_number="+254712345678", password="pw12345"
        )
        client = APIClient()
        client.force_authenticate(user=user)

        response = client.post(
            reverse("push_token_api"),
            {"expo_push_token": "ExponentPushToken[example]"},
            format="json",
        )

        assert response.status_code == 200
        user.refresh_from_db()
        assert user.expo_push_token == "ExponentPushToken[example]"

    def test_push_token_update_requires_authentication(self):
        response = APIClient().post(
            reverse("push_token_api"),
            {"expo_push_token": "ExponentPushToken[example]"},
            format="json",
        )

        assert response.status_code == 401

    def test_push_token_update_rejects_a_missing_token(self):
        user = User.objects.create_user(
            phone_number="+254712345678", password="pw12345"
        )
        client = APIClient()
        client.force_authenticate(user=user)

        response = client.post(reverse("push_token_api"), {}, format="json")

        assert response.status_code == 400


class TestSocialCard:
    def test_the_card_asset_ships_with_the_static_files(self):
        assert finders.find("images/social/social-site.png") is not None

    def test_the_login_page_points_at_the_card(self, client):
        response = client.get(reverse("login"))

        content = response.content.decode()
        assert 'content="summary_large_image"' in content
        assert content.count("static/images/social/social-site.png") == 2
        assert "static/images/logo/icon.png" not in content


class TestBrandAssets:
    @pytest.mark.parametrize(
        "asset",
        [
            "images/logo/mark.svg",
            "images/logo/favicon.ico",
            "images/logo/icon.png",
            "images/logo/apple-touch-icon.png",
        ],
    )
    def test_the_logo_assets_ship_with_the_static_files(self, asset):
        assert finders.find(asset) is not None

    def test_the_pages_link_the_icons(self, client):
        content = client.get(reverse("login")).content.decode()

        assert 'rel="icon"' in content
        assert "static/images/logo/apple-touch-icon.png" in content


def test_a_second_login_post_lands_where_the_first_one_did():
    user = User.objects.create_user(
        phone_number="+254700000001", password="test-password-only"
    )
    user.is_phone_verified = True
    user.save(update_fields=("is_phone_verified",))
    client = Client(enforce_csrf_checks=True)
    client.get(reverse("login"))
    form = {
        "phone_number": "+254700000001",
        "password": "test-password-only",
        "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
    }

    first = client.post(reverse("login"), form)
    second = client.post(reverse("login"), form)

    assert first.status_code == second.status_code == 302
    assert second["Location"] == first["Location"]


def test_a_stale_form_links_back_to_itself():
    response = Client(enforce_csrf_checks=True).post(reverse("delete_account_confirm"))

    assert response.status_code == 403
    assert f'<a href="{reverse("delete_account_confirm")}">Try again</a>' in (
        response.content.decode()
    )


def test_an_unknown_address_shows_our_page_with_a_way_home(client):
    response = client.get("/no-such-page/")

    assert response.status_code == 404
    content = response.content.decode()
    assert "Page not found" in content
    assert "Go home" in content
    assert "Sign in" in content
