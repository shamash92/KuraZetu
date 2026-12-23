import json
import logging
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.sessions.models import Session
from django.db import transaction
from django.urls import reverse

import pytest
from axes.models import AccessAttempt
from django_otp import DEVICE_ID_SESSION_KEY
from knox.models import AuthToken
from rest_framework.test import APIClient

from accounts.authentication import issue_native_token
from accounts.deletion import DeletionRefused, delete_account
from accounts.models import PhoneVerificationChallenge
from CommunityTally.logging_utils.formatters import JSONFormatter
from CommunityTally.logging_utils.request_id import RequestContextFilter
from results.models import (
    Aspirant,
    Party,
    PollingStationPresidentialExtras,
    PollingStationPresidentialResults,
    ResultUpload,
)
from specs.models import AuthorGrant, Record
from stations.models import (
    Constituency,
    County,
    PollingCenter,
    PollingCenterVerification,
    PollingStation,
    Ward,
)

User = get_user_model()
NUMBER = "+254700000001"
PASSWORD = "test-password-only"

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    user = User.objects.create_user(phone_number=NUMBER, password=PASSWORD)
    user.first_name = "Njoki"
    user.last_name = "Mwangi"
    user.is_phone_verified = True
    user.save()
    return user


@pytest.fixture
def deletion_log():
    lines = []

    class Collect(logging.Handler):
        def emit(self, record):
            lines.append(self.format(record))

    handler = Collect()
    handler.setFormatter(JSONFormatter())
    handler.addFilter(RequestContextFilter())
    logger = logging.getLogger("accounts.deletion")
    logger.addHandler(handler)
    yield lines
    logger.removeHandler(handler)


def contributions_by(user):
    """One row of every model that keeps its rows after the account is gone."""
    ward = Ward.objects.create(
        name="Ward",
        number=1,
        constituency=Constituency.objects.create(
            name="Constituency",
            number=1,
            county=County.objects.create(name="County", number=1),
        ),
    )
    center = PollingCenter.objects.create(
        name="Centre", code="001", ward=ward, verified_by=user
    )
    station = PollingStation.objects.create(
        polling_center=center,
        code="000000101",
        registered_voters=500,
        verified_by=user,
    )
    party = Party.objects.create(name="Party", short_name="P", verified_by=user)
    aspirant = Aspirant.objects.create(
        first_name="A", last_name="B", party=party, level="president", verified_by=user
    )
    return [
        center,
        station,
        party,
        aspirant,
        PollingCenterVerification.objects.create(
            polling_center=center, verified_by=user
        ),
        PollingStationPresidentialResults.objects.create(
            polling_station=station,
            presidential_candidate=aspirant,
            votes=10,
            added_by=user,
        ),
        PollingStationPresidentialExtras.objects.create(
            polling_station=station, added_by=user
        ),
        ResultUpload.objects.create(
            key=uuid.uuid4(),
            added_by=user,
            polling_station=station,
            race="president",
            votes={str(aspirant.id): 10},
            rejected_votes=0,
            disputed_votes=0,
            photo="result-uploads/test.jpg",
            quality_checked=True,
        ),
    ]


def delete_request(token, password=PASSWORD):
    return APIClient().post(
        reverse("native_delete_account_api"),
        {"password": password},
        format="json",
        HTTP_AUTHORIZATION=f"Bearer {token}",
    )


def test_deleting_an_account_keeps_its_uploads_without_the_person(
    user, deletion_log, client, django_capture_on_commit_callbacks
):
    _, token = issue_native_token(user)
    client.force_login(user)
    PhoneVerificationChallenge.objects.create(
        phone_number=NUMBER, purpose="password_reset"
    )
    kept = contributions_by(user)
    anonymous = PollingCenterVerification.objects.create(
        polling_center=kept[0], verified_by=None
    )
    user_pk = user.pk

    with django_capture_on_commit_callbacks(execute=True):
        response = delete_request(token)

    assert response.status_code == 204
    assert not User.objects.filter(pk=user_pk).exists()
    assert not AuthToken.objects.exists()
    assert not Session.objects.exists()
    assert not PhoneVerificationChallenge.objects.exists()

    rows = [type(row).objects.get(pk=row.pk) for row in kept]
    deletion_ids = {row.deletion_id for row in rows}
    assert len(deletion_ids) == 1 and None not in deletion_ids
    for row in rows:
        link = "added_by" if hasattr(row, "added_by") else "verified_by"
        assert getattr(row, f"{link}_id") is None
        assert row.account_deleted
    anonymous.refresh_from_db()
    assert not anonymous.account_deleted and anonymous.deletion_id is None

    [line] = deletion_log
    logged = json.loads(line)
    assert logged["deletion_id"] == str(deletion_ids.pop())
    assert logged["channel"] == "app"
    assert logged["request_id"] == "-" and logged["user_id"] == "-"
    assert "account_ref" not in logged
    for identifying in (NUMBER[4:], "Njoki", "Mwangi"):
        assert identifying not in line


def test_a_wrong_password_deletes_nothing_and_counts_towards_the_lock(user):
    _, token = issue_native_token(user)

    response = delete_request(token, password="wrong-password")

    assert response.status_code == 400
    assert User.objects.filter(pk=user.pk).exists()
    assert AccessAttempt.objects.get().failures_since_start == 1


@pytest.mark.parametrize("kind", ["staff", "author"])
def test_staff_and_author_accounts_are_told_to_ask_an_administrator(user, kind):
    if kind == "staff":
        user.staff = True
        user.save()
    else:
        AuthorGrant.objects.create(user=user)
    _, token = issue_native_token(user)

    response = delete_request(token)

    assert response.status_code == 403
    assert response.json()["code"] == "deletion_refused"
    assert User.objects.filter(pk=user.pk).exists()


def test_accounts_cannot_be_deleted_any_other_way(user):
    with pytest.raises(DeletionRefused), transaction.atomic():
        User.objects.filter(pk=user.pk).delete()
    assert User.objects.filter(pk=user.pk).exists()


def test_deleting_an_account_on_the_web_while_signed_out(
    user, client, deletion_log, django_capture_on_commit_callbacks
):
    assert client.get(reverse("delete_account")).status_code == 200
    assert client.get(reverse("delete_account_confirm")).status_code == 200

    wrong = client.post(
        reverse("delete_account_confirm"),
        {"phone_number": NUMBER, "password": "wrong-password"},
    )
    assert wrong.status_code == 200
    assert "Invalid phone number or password." in wrong.content.decode()
    assert User.objects.filter(pk=user.pk).exists()

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            reverse("delete_account_confirm"),
            {"phone_number": NUMBER, "password": PASSWORD},
            follow=True,
        )

    assert response.redirect_chain[-1][0] == reverse("delete_account_done")
    assert "Your account is deleted" in response.content.decode()
    assert not User.objects.filter(pk=user.pk).exists()
    assert json.loads(deletion_log[0])["channel"] == "web"


def test_deleting_the_signed_in_account_on_the_web_signs_it_out(user, client):
    client.force_login(user)

    client.post(
        reverse("delete_account_confirm"),
        {"phone_number": NUMBER, "password": PASSWORD},
    )

    assert "_auth_user_id" not in client.session
    assert not User.objects.filter(pk=user.pk).exists()


def test_a_signed_in_staff_account_is_refused_on_the_web(user, client):
    user.staff = True
    user.save()
    client.force_login(user)

    response = client.post(
        reverse("delete_account_confirm"),
        {"phone_number": NUMBER, "password": PASSWORD},
    )

    assert "Ask one to delete it." in response.content.decode()
    assert User.objects.filter(pk=user.pk).exists()


def test_the_web_form_shows_the_sign_in_lock(user, client, settings):
    settings.AXES_FAILURE_LIMIT = 1
    client.post(
        reverse("delete_account_confirm"),
        {"phone_number": NUMBER, "password": "wrong-password"},
    )

    response = client.post(
        reverse("delete_account_confirm"),
        {"phone_number": NUMBER, "password": PASSWORD},
    )

    assert response.status_code == 429
    assert "Too many failed login attempts." in response.content.decode()
    assert User.objects.filter(pk=user.pk).exists()


def admin_client(user):
    staff_client = APIClient()
    staff_client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
    device = user.totpdevice_set.create(name="phone", confirmed=True)
    session = staff_client.session
    session[DEVICE_ID_SESSION_KEY] = device.persistent_id
    session.save()
    return staff_client


@pytest.mark.parametrize("kind", ["staff", "admin", "author"])
def test_a_superuser_deletes_staff_admin_and_author_accounts_in_the_admin(
    user, kind, deletion_log, client, django_capture_on_commit_callbacks
):
    superuser = User.objects.create_superuser("+254700000009", PASSWORD)
    if kind == "staff":
        user.staff = True
        user.save()
    elif kind == "admin":
        user.staff = True
        user.admin = True
        user.save()
    else:
        AuthorGrant.objects.create(user=user)

    issue_native_token(user)
    client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
    target_session_key = client.session.session_key
    user.totpdevice_set.create(name="phone", confirmed=True)
    PhoneVerificationChallenge.objects.create(
        phone_number=NUMBER, purpose="password_reset"
    )
    kept = contributions_by(user)
    user_pk = user.pk
    superuser_client = admin_client(superuser)

    with django_capture_on_commit_callbacks(execute=True):
        response = superuser_client.post(
            reverse("admin:accounts_user_changelist"),
            {
                "action": "delete_selected_accounts",
                "_selected_action": [str(user_pk)],
            },
            follow=True,
        )

    assert response.status_code == 200
    assert "Deleted 1 account." in response.content.decode()
    assert not User.objects.filter(pk=user_pk).exists()
    assert User.objects.filter(pk=superuser.pk).exists()
    assert not AuthToken.objects.filter(user_id=user_pk).exists()
    assert not Session.objects.filter(pk=target_session_key).exists()
    assert Session.objects.filter(pk=superuser_client.session.session_key).exists()
    assert not PhoneVerificationChallenge.objects.exists()
    if kind == "author":
        assert not AuthorGrant.objects.exists()
        assert Record.objects.filter(
            action=Record.Action.AUTHOR_REVOKED, subject__isnull=True
        ).exists()

    rows = [type(row).objects.get(pk=row.pk) for row in kept]
    deletion_ids = {row.deletion_id for row in rows}
    assert len(deletion_ids) == 1 and None not in deletion_ids
    for row in rows:
        link = "added_by" if hasattr(row, "added_by") else "verified_by"
        assert getattr(row, f"{link}_id") is None
        assert row.account_deleted

    [line] = deletion_log
    logged = json.loads(line)
    assert logged["deletion_id"] == str(deletion_ids.pop())
    assert logged["channel"] == "admin"
    assert logged["request_id"] == "-" and logged["user_id"] == "-"
    assert "account_ref" not in logged
    for identifying in (NUMBER[4:], "Njoki", "Mwangi"):
        assert identifying not in line


def test_non_superuser_staff_cannot_delete_accounts_in_the_admin(user):
    user.staff = True
    user.save()
    staff = User.objects.create_staffuser("+254700000008", PASSWORD)
    group = Group.objects.create(name="User managers")
    group.permissions.add(
        *Permission.objects.filter(
            content_type__app_label="accounts",
            codename__in=("view_user", "change_user", "delete_user"),
        )
    )
    staff.groups.add(group)
    staff_client = admin_client(staff)

    changelist_url = reverse("admin:accounts_user_changelist")
    changelist = staff_client.get(changelist_url)
    assert changelist.status_code == 200
    assert "delete_selected_accounts" not in changelist.content.decode()

    staff_client.post(
        changelist_url,
        {
            "action": "delete_selected_accounts",
            "_selected_action": [str(user.pk)],
        },
        follow=True,
    )
    assert User.objects.filter(pk=user.pk).exists()
    assert (
        staff_client.post(
            reverse("admin:accounts_user_delete", args=[user.pk])
        ).status_code
        == 403
    )

    with pytest.raises(DeletionRefused):
        delete_account(user, channel="admin", by=staff)
    assert User.objects.filter(pk=user.pk).exists()


def test_a_superuser_cannot_delete_themselves_or_use_built_in_admin_delete(user):
    superuser = User.objects.create_superuser("+254700000009", PASSWORD)
    superuser_client = admin_client(superuser)

    assert (
        superuser_client.post(
            reverse("admin:accounts_user_delete", args=[user.pk])
        ).status_code
        == 403
    )
    response = superuser_client.post(
        reverse("admin:accounts_user_changelist"),
        {
            "action": "delete_selected_accounts",
            "_selected_action": [str(superuser.pk)],
        },
        follow=True,
    )
    assert response.status_code == 200
    assert "Your own account cannot be deleted here." in response.content.decode()
    assert User.objects.filter(pk=superuser.pk).exists()

    with pytest.raises(DeletionRefused):
        delete_account(superuser, channel="admin", by=superuser)

    inactive_admin = User.objects.create_superuser("+254700000010", PASSWORD)
    inactive_admin.active = False
    inactive_admin.save()
    with pytest.raises(DeletionRefused):
        delete_account(user, channel="admin", by=inactive_admin)
    assert User.objects.filter(pk=user.pk).exists()
