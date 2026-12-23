from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

import pytest

from live.models import LiveWindow

pytestmark = pytest.mark.django_db


def test_live_is_open_only_inside_a_window():
    now = timezone.now()
    LiveWindow.objects.create(
        label="Count",
        starts_at=now - timedelta(hours=1),
        ends_at=now + timedelta(hours=1),
    )

    assert LiveWindow.is_open(now)
    assert not LiveWindow.is_open(now + timedelta(hours=2))
    assert not LiveWindow.is_open(now - timedelta(hours=2))


def test_a_window_must_end_after_it_starts():
    now = timezone.now()
    with pytest.raises(IntegrityError), transaction.atomic():
        LiveWindow.objects.create(label="Backwards", starts_at=now, ends_at=now)
