from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from results.location import GRADES, LOCATION_UNKNOWN


class LiveWindowQuerySet(models.QuerySet):
    def open_at(self, moment):
        return self.filter(starts_at__lte=moment, ends_at__gt=moment)


class LiveWindow(models.Model):
    """A period, set by staff, when streaming is open."""

    label = models.CharField(max_length=120)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    objects = LiveWindowQuerySet.as_manager()

    class Meta:
        ordering = ["starts_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")),
                name="live_window_ends_after_start",
            )
        ]

    def __str__(self):
        return self.label

    @classmethod
    def is_open(cls, moment=None):
        return cls.objects.open_at(moment or timezone.now()).exists()


class LiveStream(models.Model):
    """One person streaming one polling station once."""

    class State(models.TextChoices):
        STARTING = "starting", "Starting"
        LIVE = "live", "Live"
        RECONNECTING = "reconnecting", "Reconnecting"
        ENDED = "ended", "Ended"

    class EndReason(models.TextChoices):
        NEVER_CONNECTED = "never_connected", "Never connected"
        CONNECTION_LOST = "connection_lost", "Connection lost"
        STREAMER_ENDED = "streamer_ended", "Ended by the streamer"
        LIVE_CLOSED = "live_closed", "Live window closed"
        STAFF_ENDED = "staff_ended", "Ended by staff"

    streamer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="live_streams"
    )
    # Who pays. Empty only for a staff test stream.
    organisation = models.ForeignKey(
        "results.ResultsDashboard",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="live_streams",
    )
    polling_station = models.ForeignKey(
        "stations.PollingStation", on_delete=models.PROTECT, related_name="live_streams"
    )
    # Staff test streams never appear in the public feed.
    is_staff_test = models.BooleanField(default=False)

    state = models.CharField(
        max_length=12, choices=State.choices, default=State.STARTING
    )
    end_reason = models.CharField(max_length=20, choices=EndReason.choices, blank=True)
    # The video provider's id for the channel this stream used.
    provider_id = models.CharField(max_length=255, blank=True)
    # Set from the organisation's plan when the stream starts.
    viewer_limit = models.PositiveIntegerField()

    # Copied when the stream starts, so later profile changes do not
    # rewrite what viewers were shown.
    shown_name = models.CharField(max_length=80)
    shown_role = models.CharField(max_length=40)
    shown_organisation = models.CharField(max_length=160)

    # The location check at the start. The position itself is not kept;
    # these alone place nobody.
    location_grade = models.CharField(
        max_length=20, choices=GRADES, default=LOCATION_UNKNOWN
    )
    fix_accuracy_m = models.FloatField(null=True, blank=True)
    distance_to_centre_m = models.FloatField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    live_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # One running stream per account.
            models.UniqueConstraint(
                fields=["streamer"],
                condition=~Q(state="ended"),
                name="one_running_stream_per_streamer",
            ),
            # An ended stream always says why and when.
            models.CheckConstraint(
                condition=Q(state="ended", ended_at__isnull=False) & ~Q(end_reason="")
                | ~Q(state="ended") & Q(end_reason=""),
                name="live_stream_end_reason_matches_state",
            ),
            # Every stream is paid for, except staff tests.
            models.CheckConstraint(
                condition=Q(is_staff_test=True) | Q(organisation__isnull=False),
                name="live_stream_has_payer",
            ),
        ]

    def __str__(self):
        return f"{self.shown_name} at {self.polling_station.code}"
