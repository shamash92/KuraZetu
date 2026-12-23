"""Staff review of uploads: who may review, what waits for a review, and
each review stored."""

from django.conf import settings
from django.db import models


class ReviewerGrant(models.Model):
    """An account's application to review, and the staff decision on it.

    Separate from the account's role and from staff status. A grant naming
    a party is a party reviewer's.
    """

    APPLIED = "applied"
    APPROVED = "approved"
    DECLINED = "declined"
    REMOVED = "removed"
    STATUSES = [
        (APPLIED, "Applied"),
        (APPROVED, "Approved"),
        (DECLINED, "Declined"),
        (REMOVED, "Removed"),
    ]

    account = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviewer_grant",
    )
    party = models.ForeignKey(
        "results.Party", on_delete=models.PROTECT, null=True, blank=True
    )
    status = models.CharField(max_length=10, choices=STATUSES, default=APPLIED)
    applied_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewer_decisions",
    )

    class Meta:
        indexes = [
            models.Index(fields=["status"], name="results_revgrant_status_idx"),
        ]

    def __str__(self):
        return f"{self.account} - {self.status}"


class ReviewItem(models.Model):
    """One upload waiting for reviewer readings."""

    UPLOADER_ASKED = "uploader_asked"
    CHANGED_FIGURE = "changed_figure"
    DIFFERENT_READING = "different_reading"
    ARITHMETIC = "arithmetic"
    CHANGED_FORM = "changed_form"
    CONTRADICTED = "contradicted"
    STREAM_OUTLIER = "stream_outlier"
    SCREEN_PHOTO = "screen_photo"
    REASONS = [
        (UPLOADER_ASKED, "Uploader asked"),
        (CHANGED_FIGURE, "Changed figure reported"),
        (DIFFERENT_READING, "Different reading"),
        (ARITHMETIC, "Arithmetic"),
        (CHANGED_FORM, "Changed form"),
        (CONTRADICTED, "Contradicted entry"),
        (STREAM_OUTLIER, "Stream outlier"),
        (SCREEN_PHOTO, "Photograph of a screen"),
    ]
    # Given out first, and read by two different reviewers.
    PRIORITY = {DIFFERENT_READING, ARITHMETIC, CHANGED_FORM}

    upload = models.ForeignKey(
        "results.ResultUpload", on_delete=models.CASCADE, related_name="review_items"
    )
    reason = models.CharField(max_length=20, choices=REASONS)
    priority = models.BooleanField(default=False)
    readings_needed = models.PositiveSmallIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    # Set when the item has its readings or its upload stops counting.
    closed_at = models.DateTimeField(null=True, blank=True)
    held_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="held_review_items",
    )
    held_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["upload", "reason"],
                condition=models.Q(closed_at__isnull=True),
                name="one_open_review_item_per_reason",
            )
        ]
        indexes = [
            models.Index(
                fields=["-priority", "created_at"],
                condition=models.Q(closed_at__isnull=True),
                name="results_revitem_open_q_idx",
            ),
            models.Index(
                fields=["held_until"],
                condition=models.Q(closed_at__isnull=True, held_until__isnull=False),
                name="results_revitem_held_idx",
            ),
        ]

    def __str__(self):
        return f"{self.upload_id} - {self.reason}"


class Review(models.Model):
    """One reviewer's answer on one item. Never changed once stored, except
    the answers about a changed form's differences."""

    READING = "reading"
    UNREADABLE = "unreadable"
    SKIPPED = "skipped"
    KINDS = [
        (READING, "Reading"),
        (UNREADABLE, "Cannot read"),
        (SKIPPED, "Skipped"),
    ]

    item = models.ForeignKey(
        ReviewItem, on_delete=models.CASCADE, related_name="reviews"
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="reviews",
    )
    # Set for a party reviewer's review, which is never a support.
    party = models.ForeignKey(
        "results.Party", on_delete=models.PROTECT, null=True, blank=True
    )
    kind = models.CharField(max_length=10, choices=KINDS)
    # Aspirant id (as text) to votes, for every candidate in the race.
    votes = models.JSONField(null=True, blank=True)
    rejected_votes = models.PositiveIntegerField(null=True, blank=True)
    disputed_votes = models.PositiveIntegerField(null=True, blank=True)
    # The form checklist: question code to answer.
    checklist = models.JSONField(default=dict, blank=True)
    # For an unreadable photo: the candidate figures, the totals, or all.
    unreadable_part = models.CharField(max_length=20, blank=True)
    # For a changed form: each reported difference to "seen", "not_seen" or
    # "cannot_tell".
    photo_choice = models.CharField(max_length=12, blank=True)
    differences = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.item_id} - {self.kind}"


class PartyRepresentative(models.Model):
    """An account staff approved to manage one party's agents. Separate from
    the account's role and from staff status."""

    account = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="party_representative",
    )
    party = models.ForeignKey("results.Party", on_delete=models.PROTECT)
    active = models.BooleanField(default=True)
    approved_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_representatives",
    )

    def __str__(self):
        return f"{self.account} - {self.party}"


class ApprovedAgent(models.Model):
    """An account a party representative registered as the party's agent."""

    account = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="agent_approvals",
    )
    party = models.ForeignKey("results.Party", on_delete=models.PROTECT)
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="registered_agents",
    )
    registered_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["account"],
                condition=models.Q(revoked_at__isnull=True),
                name="one_party_per_agent",
            )
        ]

    def __str__(self):
        return f"{self.account} - {self.party}"


class AgentInvitation(models.Model):
    """A party's request, sent by SMS to one phone number, for that person to
    become its agent. Only the account with that verified number answers it,
    and an open invitation ends unanswered after a fixed number of days."""

    OPEN = "open"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    STATUSES = [(OPEN, "Open"), (ACCEPTED, "Accepted"), (DECLINED, "Declined")]

    party = models.ForeignKey("results.Party", on_delete=models.PROTECT)
    phone_number = models.CharField(max_length=32, db_index=True)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sent_agent_invitations",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    sms_sent_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=OPEN)
    answered_at = models.DateTimeField(null=True, blank=True)
    account = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="agent_invitations",
    )

    def __str__(self):
        return f"{self.party} - {self.status}"


class RefusedAgentNumber(models.Model):
    """A phone number a representative submitted that could not be approved."""

    party = models.ForeignKey("results.Party", on_delete=models.CASCADE)
    phone_number = models.CharField(max_length=32)
    reason = models.CharField(max_length=200)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    submitted_at = models.DateTimeField(auto_now_add=True)


class Notification(models.Model):
    """One notification or alert, sent once for its key. Holds no vote
    counts. Who receives it follows from its audience."""

    CONFIRMED_RESULT = "confirmed_result"
    MILESTONE = "milestone"
    DISCREPANCY = "discrepancy"
    REVIEWS_WAITING = "reviews_waiting"
    ARITHMETIC = "arithmetic"
    ALTERATION = "alteration"
    FORM_CHANGED = "form_changed"
    KINDS = [
        (CONFIRMED_RESULT, "Confirmed result"),
        (MILESTONE, "Milestone"),
        (DISCREPANCY, "Different readings"),
        (REVIEWS_WAITING, "Priority reviews waiting"),
        (ARITHMETIC, "Does not add up"),
        (ALTERATION, "Changed figure"),
        (FORM_CHANGED, "Form changed"),
    ]

    SOFT = "soft"
    CONFIRMED = "confirmed"
    WITHDRAWN = "withdrawn"
    LEVELS = [(SOFT, "Soft"), (CONFIRMED, "Confirmed"), (WITHDRAWN, "Withdrawn")]

    # People registered at the station's centre, people in an electoral
    # area, every party representative, or reviewers.
    CENTRE = "centre"
    AREA = "area"
    REPRESENTATIVES = "representatives"
    REVIEWERS = "reviewers"
    AUDIENCES = [
        (CENTRE, "Centre"),
        (AREA, "Area"),
        (REPRESENTATIVES, "Representatives"),
        (REVIEWERS, "Reviewers"),
    ]

    key = models.CharField(max_length=200, unique=True)
    kind = models.CharField(max_length=20, choices=KINDS)
    level = models.CharField(max_length=10, choices=LEVELS, blank=True)
    audience = models.CharField(max_length=20, choices=AUDIENCES)
    polling_station = models.ForeignKey(
        "stations.PollingStation", on_delete=models.CASCADE, null=True, blank=True
    )
    race = models.CharField(max_length=40, blank=True)
    # For a milestone: "county", "constituency", "ward" or "national", and id.
    area_level = models.CharField(max_length=20, blank=True)
    area_id = models.PositiveIntegerField(null=True, blank=True)
    text = models.CharField(max_length=400)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.key


class NotificationPreference(models.Model):
    """What a person has switched off. Everything is on by default."""

    account = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preference",
    )
    stations = models.BooleanField(default=True)
    milestones = models.BooleanField(default=True)
    alerts = models.BooleanField(default=True)


class Strike(models.Model):
    """A contradicted entry against an account. At STRIKE_LIMIT strikes the
    account cannot upload until staff remove one. Shown only to its owner
    and to staff."""

    account = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="strikes"
    )
    upload = models.OneToOneField(
        "results.ResultUpload", on_delete=models.CASCADE, related_name="strike"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    removed_at = models.DateTimeField(null=True, blank=True)
    removed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )


STRIKE_LIMIT = 3


class ReadingSwitch(models.Model):
    """Staff switch machine reading off; a request then ends at once with
    ``switched_off`` and the person types the counts."""

    off = models.BooleanField(default=True)
    changed_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "Machine reading is off" if self.off else "Machine reading is on"


class NotificationSwitch(models.Model):
    """Staff stop all notifications, or one kind, at once."""

    ALL = "all"

    kind = models.CharField(
        max_length=20, unique=True, choices=[(ALL, "All")] + Notification.KINDS
    )
    stopped = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.kind}: {'stopped' if self.stopped else 'on'}"
