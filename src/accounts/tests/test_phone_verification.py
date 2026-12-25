import re
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

import pytest
from knox.models import AuthToken
from rest_framework.test import APIClient

from accounts.authentication import issue_native_token
from accounts.models import (
    PhoneVerificationChallenge,
    PhoneVerificationSend,
    PhoneVerificationTicket,
)
from accounts.phone_verification import (
    InvalidPhoneVerificationCode,
    PhoneVerificationRateLimited,
    fake_sms_gateway,
    start_verification,
    verify_code,
)
from stations.models import Constituency, County, PollingCenter, Ward

User = get_user_model()
NUMBER = "+254700000001"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_fake_sms_gateway():
    fake_sms_gateway.clear()
    yield
    fake_sms_gateway.clear()


@pytest.fixture
def otp_request():
    return RequestFactory().post("/", REMOTE_ADDR="192.0.2.1")


@pytest.fixture
def polling_center():
    county = County.objects.create(name="OTP County", number=201)
    constituency = Constituency.objects.create(
        name="OTP Constituency", county=county, number=201
    )
    ward = Ward.objects.create(name="OTP Ward", constituency=constituency, number=201)
    return PollingCenter.objects.create(name="OTP Center", code="201", ward=ward)


def latest_code():
    message = fake_sms_gateway.sent_messages[-1]["message"]
    return re.search(r"code: (\d{6})", message).group(1)


def start_signup_verification(otp_request):
    return start_verification(
        phone_number=NUMBER,
        purpose=PhoneVerificationChallenge.Purpose.SIGNUP,
        request=otp_request,
    )


def test_fake_gateway_records_one_single_part_otp_without_persisting_the_code(
    otp_request,
):
    start_signup_verification(otp_request)

    code = latest_code()
    challenge = PhoneVerificationChallenge.objects.get()
    assert len(fake_sms_gateway.sent_messages) == 1
    assert fake_sms_gateway.sent_messages[-1]["message"] == (
        f"<#> Kura Zetu code: {code}\nDo not share this code."
    )
    assert challenge.code_digest != code
    assert code not in challenge.code_digest


def test_resend_cooldown_then_three_send_cap(otp_request):
    start_signup_verification(otp_request)

    with pytest.raises(PhoneVerificationRateLimited) as error:
        start_signup_verification(otp_request)
    assert error.value.code == "phone_verification_resend_cooldown"
    assert 1 <= error.value.retry_after_seconds <= 120

    PhoneVerificationSend.objects.update(
        created_at=timezone.now() - timedelta(seconds=121)
    )
    start_signup_verification(otp_request)
    PhoneVerificationSend.objects.update(
        created_at=timezone.now() - timedelta(seconds=121)
    )
    start_signup_verification(otp_request)

    with pytest.raises(PhoneVerificationRateLimited) as error:
        start_signup_verification(otp_request)
    assert error.value.code == "phone_verification_rate_limited"
    assert PhoneVerificationSend.objects.count() == 3


def test_expired_code_does_not_consume_wrong_code_attempts(otp_request):
    verification = start_signup_verification(otp_request)
    code = latest_code()
    challenge = PhoneVerificationChallenge.objects.get()
    challenge.expires_at = timezone.now() - timedelta(seconds=1)
    challenge.save(update_fields=("expires_at",))

    with pytest.raises(InvalidPhoneVerificationCode):
        verify_code(challenge_id=verification.challenge_id, code=code)

    challenge.refresh_from_db()
    assert challenge.failed_attempts == 0
    assert challenge.locked_until is None


def test_three_wrong_codes_lock_the_phone_and_purpose(otp_request):
    verification = start_signup_verification(otp_request)
    wrong_code = "999999" if latest_code() != "999999" else "888888"

    for _ in range(3):
        with pytest.raises(InvalidPhoneVerificationCode):
            verify_code(challenge_id=verification.challenge_id, code=wrong_code)

    challenge = PhoneVerificationChallenge.objects.get()
    assert challenge.code_digest == ""
    assert challenge.locked_until > timezone.now()
    with pytest.raises(PhoneVerificationRateLimited) as error:
        start_signup_verification(otp_request)
    assert error.value.code == "phone_verification_temporarily_blocked"


def test_password_reset_request_is_generic_and_sends_for_an_unknown_number():
    response = APIClient().post(
        reverse("password_reset_phone_verification_start_api"),
        {"phone_number": NUMBER},
        format="json",
    )

    assert response.status_code == 202
    assert response.data["message"] == (
        "If this number can receive messages, a code is on its way."
    )
    assert len(fake_sms_gateway.sent_messages) == 1


def verified_signup_payload(client, polling_center):
    start = client.post(
        reverse("signup_phone_verification_start_api"),
        {"phone_number": NUMBER},
        format="json",
    )
    code = latest_code()
    verified = client.post(
        reverse("phone_verification_code_api"),
        {"challenge_id": start.data["data"]["challenge_id"], "code": code},
        format="json",
    )
    return {
        "verification_ticket": verified.data["data"]["verification_ticket"],
        "accepted_terms": True,
        "password": "A-long-unique-password-123!",
        "ward_code": str(polling_center.ward.number),
        "polling_center": polling_center.code,
        "first_name": "Test",
        "last_name": "Voter",
        "age": 30,
        "gender": "F",
        "role": "voter",
    }


@pytest.mark.parametrize(
    "requested_role",
    [
        None,
        "voter",
        "candidate",
        "media",
        "observer",
        "party_agent",
        "party_rep",
        "election_officer",
        "other",
        "invalid",
    ],
)
def test_verified_signup_ticket_creates_a_phone_verified_voter_once(
    polling_center, requested_role, monkeypatch
):
    events = []
    monkeypatch.setattr(
        "accounts.api.phone_verification_views.log_event",
        lambda request, event, **kwargs: events.append((event, kwargs)),
    )
    client = APIClient()
    payload = verified_signup_payload(client, polling_center)
    if requested_role is None:
        payload.pop("role")
    else:
        payload["role"] = requested_role

    response = client.post(reverse("signup_completion_api"), payload, format="json")

    assert response.status_code == 201
    assert "token" not in response.data["data"]
    user = User.objects.get(phone_number=NUMBER)
    assert client.session["_auth_user_id"] == str(user.pk)
    assert user.is_phone_verified is True
    assert user.terms_accepted_at is not None
    assert user.terms_version == settings.TERMS_VERSION
    assert events == [
        (
            "auth.signup_succeeded",
            {"user": user, "terms_version": settings.TERMS_VERSION},
        )
    ]
    assert user.role == "voter"
    assert user.polling_center == polling_center
    assert (
        client.post(
            reverse("signup_completion_api"), payload, format="json"
        ).status_code
        == 400
    )


@pytest.mark.parametrize("accepted_terms", [None, False])
def test_signup_without_accepting_the_terms_makes_no_account(
    polling_center, accepted_terms
):
    client = APIClient()
    payload = verified_signup_payload(client, polling_center)
    if accepted_terms is None:
        payload.pop("accepted_terms")
    else:
        payload["accepted_terms"] = accepted_terms

    response = client.post(reverse("signup_completion_api"), payload, format="json")

    assert response.status_code == 400
    assert "accepted_terms" in response.data
    assert not User.objects.filter(phone_number=NUMBER).exists()


@pytest.mark.parametrize("field", ["first_name", "last_name"])
@pytest.mark.parametrize("name", ["23232", "12 34", "--'"])
def test_signup_with_a_name_without_letters_makes_no_account(
    polling_center, field, name
):
    client = APIClient()
    payload = verified_signup_payload(client, polling_center)
    payload[field] = name

    response = client.post(reverse("signup_completion_api"), payload, format="json")

    assert response.status_code == 400
    assert response.data[field] == ["Enter a name with at least one letter."]
    assert not User.objects.filter(phone_number=NUMBER).exists()


@pytest.mark.parametrize("name", ["Anne-Marie", "Ng'ang'a", "ወርቅነሽ", "John 3"])
def test_signup_accepts_names_with_letters_in_any_script(polling_center, name):
    client = APIClient()
    payload = {**verified_signup_payload(client, polling_center), "first_name": name}

    response = client.post(reverse("signup_completion_api"), payload, format="json")

    assert response.status_code == 201
    assert User.objects.get(phone_number=NUMBER).first_name == name


def test_native_signup_issues_a_knox_token_without_a_web_session(polling_center):
    client = APIClient()
    payload = verified_signup_payload(client, polling_center)
    payload["client"] = "native"

    response = client.post(reverse("signup_completion_api"), payload, format="json")

    assert response.status_code == 201
    assert response.data["data"]["expiry"]
    user = User.objects.get(phone_number=NUMBER)
    assert AuthToken.objects.filter(user=user).count() == 1
    assert "_auth_user_id" not in client.session
    session = APIClient().get(
        reverse("native_session_api"),
        HTTP_AUTHORIZATION=f"Bearer {response.data['data']['token']}",
    )
    assert session.status_code == 200


def test_verified_signup_code_for_existing_user_returns_existing_account():
    User.objects.create_user(
        phone_number=NUMBER,
        password="Old-long-unique-password-123!",
    )
    client = APIClient()
    start = client.post(
        reverse("signup_phone_verification_start_api"),
        {"phone_number": NUMBER},
        format="json",
    )

    verified = client.post(
        reverse("phone_verification_code_api"),
        {"challenge_id": start.data["data"]["challenge_id"], "code": latest_code()},
        format="json",
    )

    assert verified.status_code == 200
    assert verified.data["data"] == {"outcome": "existing_account"}
    assert PhoneVerificationTicket.objects.count() == 0
    challenge = PhoneVerificationChallenge.objects.get()
    assert challenge.code_digest == ""


def test_unverified_login_requires_password_reset_before_issuing_credentials():
    user = User.objects.create_user(
        phone_number=NUMBER,
        password="Old-long-unique-password-123!",
    )
    client = APIClient()

    response = client.post(
        reverse("native_login_api"),
        {
            "phone_number": NUMBER,
            "password": "Old-long-unique-password-123!",
            "expo_push_token": "ExponentPushToken[unverified]",
        },
        format="json",
    )

    assert response.status_code == 200
    assert response.data["code"] == "phone_verification_required"
    assert "token" not in response.data
    user.refresh_from_db()
    assert user.is_phone_verified is False
    assert user.expo_push_token is None


def test_web_login_redirects_an_unverified_account_to_password_reset(client):
    User.objects.create_user(
        phone_number=NUMBER,
        password="Old-long-unique-password-123!",
    )

    response = client.post(
        reverse("login"),
        {"phone_number": NUMBER, "password": "Old-long-unique-password-123!"},
    )

    assert response.status_code == 302
    assert response["Location"] == "/ui/password-reset/?reason=phone_unverified"
    assert "_auth_user_id" not in client.session
    assert client.session["password_reset_phone_number"] == NUMBER

    prefill = client.get(reverse("password_reset_phone_prefill_api"))

    assert prefill.status_code == 200
    assert prefill.json()["data"]["phone_number"] == NUMBER


def test_verified_reset_ticket_changes_the_existing_password():
    user = User.objects.create_user(
        phone_number=NUMBER,
        password="Old-long-unique-password-123!",
    )
    issue_native_token(user)
    client = APIClient()
    start = client.post(
        reverse("password_reset_phone_verification_start_api"),
        {"phone_number": NUMBER},
        format="json",
    )
    verified = client.post(
        reverse("phone_verification_code_api"),
        {"challenge_id": start.data["data"]["challenge_id"], "code": latest_code()},
        format="json",
    )

    response = client.post(
        reverse("password_reset_completion_api"),
        {
            "verification_ticket": verified.data["data"]["verification_ticket"],
            "new_password": "New-long-unique-password-123!",
        },
        format="json",
    )

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.check_password("New-long-unique-password-123!")
    assert user.is_phone_verified is True
    assert not AuthToken.objects.filter(user=user).exists()
