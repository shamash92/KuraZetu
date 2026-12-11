from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError

import pytest
from hypothesis import given
from hypothesis import strategies as st

from accounts.api.serializers import PhoneNumberSerializer

User = get_user_model()

# Local and international spellings of the same Kenyan number.
EQUIVALENT = ["+254712345678", "254712345678", "0712345678"]

KENYAN_SUBSCRIBER = st.from_regex(
    r"(?:7[0-9]{2}|10[0-8]|11[0-7])[0-9]{6}", fullmatch=True
)


class TestPhoneNumberSerializer:
    """The serializer no longer passes region explicitly and relies on
    PHONENUMBER_DEFAULT_REGION, so these cover what that kwarg used to do."""

    @given(subscriber=KENYAN_SUBSCRIBER)
    def test_accepts_and_normalises_kenyan_numbers(self, subscriber):
        canonical = f"+254{subscriber}"
        spellings = [canonical, f"254{subscriber}", f"0{subscriber}"]

        for spelling in spellings:
            serializer = PhoneNumberSerializer(data={"number": spelling})
            assert serializer.is_valid(), serializer.errors
            assert str(serializer.validated_data["number"]) == canonical

        # Normalising an already-canonical value is idempotent.
        again = PhoneNumberSerializer(data={"number": canonical})
        assert again.is_valid(), again.errors
        assert str(again.validated_data["number"]) == canonical

    def test_accepts_an_international_number(self):
        serializer = PhoneNumberSerializer(data={"number": "+14155552671"})

        assert serializer.is_valid(), serializer.errors
        assert str(serializer.validated_data["number"]) == "+14155552671"

    def test_rejects_a_number_that_is_not_a_number(self):
        serializer = PhoneNumberSerializer(data={"number": "not-a-phone"})

        assert not serializer.is_valid()


@pytest.mark.django_db
class TestCreateUserPhoneNumbers:
    @pytest.mark.parametrize("number", EQUIVALENT)
    def test_stores_every_spelling_in_the_same_form(self, number):
        user = User.objects.create_user(phone_number=number, password="pw")

        assert str(user.phone_number) == "+254712345678"

    @pytest.mark.parametrize("attempt", EQUIVALENT)
    def test_login_works_with_any_spelling_of_the_stored_number(self, attempt, rf):
        """The account is stored as +254712345678. Before the default region
        was set, only that exact spelling authenticated, so the login endpoint
        could accept a number as valid and then reject the credentials."""
        User.objects.create_user(phone_number="+254712345678", password="pw12345")

        assert (
            authenticate(
                request=rf.post("/accounts/login/"),
                username=attempt,
                password="pw12345",
            )
            is not None
        )

    def test_rejects_an_unparseable_number_with_guidance(self):
        with pytest.raises(ValidationError) as excinfo:
            User.objects.create_user(phone_number="12", password="pw")

        message = excinfo.value.messages[0]
        assert "+254712345678" in message
        assert "0712345678" in message
