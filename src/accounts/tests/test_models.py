from django.contrib.auth import get_user_model

import pytest
from hypothesis import given
from hypothesis import strategies as st

from accounts.api.serializers import UserSerializer

User = get_user_model()


class TestUserModel:
    @pytest.mark.parametrize(
        "first_name, last_name, full_name, short_name",
        [
            ("John", "Doe", "John Doe", "John"),
            ("John", "", "John", "John"),
            ("", "Doe", "Doe", "Doe"),
            ("", "", "+254700000XXX", "+254700000XXX"),
        ],
    )
    def test_display_names(self, first_name, last_name, full_name, short_name):
        user = User(
            phone_number="+254700000000",
            first_name=first_name,
            last_name=last_name,
        )

        assert user.get_full_name() == full_name
        assert user.get_short_name() == short_name

    @given(subscriber=st.from_regex(r"[17][0-9]{8}", fullmatch=True))
    def test_phone_fallback_never_exposes_last_three_digits(self, subscriber):
        number = f"+254{subscriber}"
        user = User(phone_number=number)
        masked = f"{number[:-3]}XXX"

        assert user.get_full_name() == masked
        assert user.get_short_name() == masked
        assert user.get_full_name() != number

    @pytest.mark.django_db
    @pytest.mark.parametrize(
        "factory, expected_staff, expected_admin, expected_perm",
        [
            ("create_user", False, False, False),
            ("create_staffuser", True, False, False),
            ("create_superuser", True, True, True),
        ],
    )
    def test_user_roles_and_permissions(
        self, factory, expected_staff, expected_admin, expected_perm
    ):
        user = getattr(User.objects, factory)(
            phone_number="+254700000000", password="testpassword"
        )

        assert user.check_password("testpassword")
        assert user.is_staff is expected_staff
        assert user.is_admin is expected_admin
        assert user.has_perm("accounts.add_user") is expected_perm
        assert user.has_module_perms("accounts") is expected_perm


def test_the_user_api_never_writes_a_role():
    serializer = UserSerializer(
        User(phone_number="+254700000000"), data={"role": "party_agent"}, partial=True
    )

    assert serializer.is_valid()
    assert "role" not in serializer.validated_data
