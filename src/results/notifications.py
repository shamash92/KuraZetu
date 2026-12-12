"""Notifications made from recorded changes of state and flags, never from
a model's reply. Each is sent once for its key and holds no vote counts."""

import logging

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q

import requests

from results import confirmation, tasks
from results.models import (
    Notification,
    NotificationPreference,
    NotificationSwitch,
    PartyRepresentative,
    ResultState,
    ReviewerGrant,
    ReviewItem,
)
from results.races import RACES
from stations.models import PollingStation

log = logging.getLogger("results.notifications")
User = get_user_model()

MILESTONES = (25, 50, 75, 90)
RACE_NAMES = {
    "president": "Presidential",
    "governor": "Governor",
    "senator": "Senator",
    "women_rep": "Woman Rep",
    "mp": "MP",
    "mca": "MCA",
}
SOFT_NOTE = (
    " An automated check noticed this. Nobody has reviewed it yet. It may be wrong."
)
SEEN_NOTE = " A reviewer has seen this."
WITHDRAWN_NOTE = " A reviewer looked and found nothing."
EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"

# The states with a confirmed tally.
REPORTED = {
    ResultState.CONFIRMED,
    ResultState.DIFFERENT_READING,
    ResultState.CONTESTED,
}
DISCREPANCY = {ResultState.DIFFERENT_READING, ResultState.CONTESTED}


def place(station, race_key):
    return (
        f"{station.polling_center.name}, stream {station.stream_number}, "
        f"{RACE_NAMES[race_key]}"
    )


def on_state_change(station, race_key, before, after):
    """Notify about a new state of a station and race."""
    if after == ResultState.CONFIRMED:
        create(
            f"confirmed:{station.pk}:{race_key}",
            Notification.CONFIRMED_RESULT,
            Notification.CENTRE,
            f"A result is confirmed at {place(station, race_key)}.",
            polling_station=station,
            race=race_key,
        )
    if after in REPORTED:
        milestone(station, race_key)
    if after in DISCREPANCY and before != after:
        create(
            f"discrepancy:{station.pk}:{race_key}:{after}",
            Notification.DISCREPANCY,
            Notification.REPRESENTATIVES,
            f"Different readings were received at {place(station, race_key)}.",
            polling_station=station,
            race=race_key,
            level=Notification.CONFIRMED,
        )
        reviews_waiting()


def on_flag(station, race_key, kind, level):
    """An alert to every party representative about a flag, once per
    station, race, kind and level."""
    texts = {
        Notification.ARITHMETIC: (
            f"At {place(station, race_key)}, the candidate votes on the form "
            "do not add up to the total written on it."
        ),
        Notification.ALTERATION: (
            f"A figure on the form at {place(station, race_key)} appears to "
            "have been written over or corrected."
        ),
        Notification.FORM_CHANGED: (
            f"The form at {place(station, race_key)} appears different in two "
            "photographs."
        ),
    }
    notes = {
        Notification.SOFT: SOFT_NOTE,
        Notification.CONFIRMED: SEEN_NOTE,
        Notification.WITHDRAWN: WITHDRAWN_NOTE,
    }
    base = f"{kind}:{station.pk}:{race_key}"
    sent = set(
        Notification.objects.filter(key__startswith=f"{base}:").values_list(
            "level", flat=True
        )
    )
    # Nothing to withdraw without a soft alert, and one confirmed alert or
    # one withdrawal at most.
    if level == Notification.WITHDRAWN and Notification.SOFT not in sent:
        return None
    if level != Notification.SOFT and sent & {
        Notification.CONFIRMED,
        Notification.WITHDRAWN,
    }:
        return None
    created = create(
        f"{base}:{level}",
        kind,
        Notification.REPRESENTATIVES,
        texts[kind] + notes[level],
        polling_station=station,
        race=race_key,
        level=level,
    )
    if created is not None and level != Notification.WITHDRAWN:
        reviews_waiting()
    return created


def reviews_waiting():
    """Tell reviewers priority reviews wait, without naming a station."""
    waiting = ReviewItem.objects.filter(closed_at__isnull=True, priority=True)
    oldest = waiting.order_by("created_at").first()
    if oldest is None:
        return
    create(
        f"reviews_waiting:{oldest.pk}",
        Notification.REVIEWS_WAITING,
        Notification.REVIEWERS,
        "Priority reviews are waiting.",
        level=Notification.CONFIRMED,
    )


def reporting_share(station, race_key):
    """The electoral area of the race at the station, and the share of its
    stations with a confirmed tally."""
    race = RACES[race_key]
    ward = station.polling_center.ward
    area_level, area_id, area_name, stations = {
        "national": ("national", None, "Kenya", PollingStation.objects.all()),
        "county": (
            "county",
            ward.constituency.county_id,
            ward.constituency.county.name,
            PollingStation.objects.filter(
                polling_center__ward__constituency__county_id=ward.constituency.county_id
            ),
        ),
        "constituency": (
            "constituency",
            ward.constituency_id,
            ward.constituency.name,
            PollingStation.objects.filter(
                polling_center__ward__constituency_id=ward.constituency_id
            ),
        ),
        "ward": (
            "ward",
            ward.pk,
            ward.name,
            PollingStation.objects.filter(polling_center__ward_id=ward.pk),
        ),
    }[race.scope]
    total = stations.count()
    reported = sum(
        state in REPORTED
        for state in confirmation.station_states(stations, race_key).values()
    )
    return area_level, area_id, area_name, (100 * reported / total if total else 0)


def milestone(station, race_key):
    area_level, area_id, area_name, share = reporting_share(station, race_key)
    reached = [m for m in MILESTONES if share >= m]
    if not reached:
        return
    top = reached[-1]
    base = f"milestone:{race_key}:{area_level}:{area_id}"
    if Notification.objects.filter(
        key__in=[f"{base}:{m}" for m in MILESTONES if m >= top]
    ).exists():
        return
    create(
        f"{base}:{top}",
        Notification.MILESTONE,
        Notification.AREA,
        f"{RACE_NAMES[race_key]} results: {top}% of stations in {area_name} "
        "have a confirmed result.",
        race=race_key,
        area_level=area_level,
        area_id=area_id,
    )


def stopped(kind):
    return NotificationSwitch.objects.filter(
        kind__in=[NotificationSwitch.ALL, kind], stopped=True
    ).exists()


def create(key, kind, audience, text, **fields):
    """Record a notification once for its key and send it in the
    background. Returns it, or None when it was already sent or stopped."""
    if stopped(kind):
        return None
    try:
        with transaction.atomic():
            notification = Notification.objects.create(
                key=key, kind=kind, audience=audience, text=text, **fields
            )
    except IntegrityError:
        return None
    transaction.on_commit(lambda: tasks.send_notification.delay(notification.pk))
    return notification


def recipients(notification):
    """The accounts a notification reaches, minus those who switched it off."""
    off = {
        Notification.CENTRE: Q(notification_preference__stations=False),
        Notification.AREA: Q(notification_preference__milestones=False),
        Notification.REPRESENTATIVES: Q(notification_preference__alerts=False),
        Notification.REVIEWERS: Q(notification_preference__alerts=False),
    }[notification.audience]
    if notification.audience == Notification.CENTRE:
        accounts = User.objects.filter(
            polling_center_id=notification.polling_station.polling_center_id
        )
    elif notification.audience == Notification.AREA:
        path = {
            "national": None,
            "county": "polling_center__ward__constituency__county_id",
            "constituency": "polling_center__ward__constituency_id",
            "ward": "polling_center__ward_id",
        }[notification.area_level]
        accounts = (
            User.objects.filter(**{path: notification.area_id})
            if path
            else User.objects.filter(polling_center__isnull=False)
        )
    elif notification.audience == Notification.REPRESENTATIVES:
        accounts = User.objects.filter(
            pk__in=PartyRepresentative.objects.filter(active=True).values("account")
        )
    else:
        accounts = User.objects.filter(
            pk__in=ReviewerGrant.objects.filter(
                status=ReviewerGrant.APPROVED, party__isnull=True
            ).values("account")
        )
    return accounts.exclude(off)


def for_account(account):
    """The notifications an account can read in the application, newest
    first; confirmed alerts above soft ones."""
    centre = account.polling_center
    ward = centre.ward if centre else None
    audiences = Q(pk__in=[])
    if centre is not None:
        audiences |= Q(
            audience=Notification.CENTRE, polling_station__polling_center=centre
        )
        audiences |= Q(audience=Notification.AREA, area_level="national")
        audiences |= Q(audience=Notification.AREA, area_level="ward", area_id=ward.pk)
        audiences |= Q(
            audience=Notification.AREA,
            area_level="constituency",
            area_id=ward.constituency_id,
        )
        audiences |= Q(
            audience=Notification.AREA,
            area_level="county",
            area_id=ward.constituency.county_id,
        )
    if PartyRepresentative.objects.filter(account=account, active=True).exists():
        audiences |= Q(audience=Notification.REPRESENTATIVES)
    if ReviewerGrant.objects.filter(
        account=account, status=ReviewerGrant.APPROVED
    ).exists():
        audiences |= Q(audience=Notification.REVIEWERS)
    return Notification.objects.filter(audiences).order_by("-created_at")


def push(notification):
    """Send to every recipient with a push token. A failure changes no
    result."""
    tokens = list(
        recipients(notification)
        .exclude(expo_push_token__isnull=True)
        .exclude(expo_push_token="")
        .values_list("expo_push_token", flat=True)
    )
    priority = (
        "high"
        if notification.audience
        in (Notification.REPRESENTATIVES, Notification.REVIEWERS)
        and notification.level != Notification.SOFT
        else "default"
    )
    for start in range(0, len(tokens), 100):
        try:
            requests.post(
                EXPO_PUSH_URL,
                json=[
                    {
                        "to": token,
                        "title": "Kura Zetu",
                        "body": notification.text,
                        "priority": priority,
                        "data": {
                            "station": (
                                notification.polling_station.code
                                if notification.polling_station_id
                                else None
                            ),
                            "race": notification.race,
                        },
                    }
                    for token in tokens[start : start + 100]
                ],
                timeout=10,
            ).raise_for_status()
        except requests.RequestException:
            log.exception("push failed", extra={"notification": notification.pk})
