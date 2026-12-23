import uuid

from django.contrib.auth import get_user_model
from django.contrib.gis.db import models as gis_models
from django.core.exceptions import ValidationError
from django.core.files.storage import storages
from django.db import models
from django.utils.translation import gettext_lazy as _

from results.location import COUNTABLE, GRADES, LOCATION_UNKNOWN
from results.qr import COUNTS as QR_COUNTS
from results.qr import NOT_CHECKED
from results.qr import RESULTS as QR_RESULTS
from stations.models import Constituency, County, PollingStation, Ward

User = get_user_model()


def party_logo_upload_fn(instance, filename):
    extension = filename.split(".")[-1]
    return f"party/logos/{instance.short_name}.{extension}"


class Party(models.Model):
    class Meta:
        verbose_name = "Party"
        verbose_name_plural = "Parties"
        unique_together = ("name", "short_name")

    name = models.CharField(max_length=140, unique=True)
    short_name = models.CharField(max_length=20)
    logo = models.FileField(
        upload_to=party_logo_upload_fn, max_length=300, blank=True, null=True
    )
    party_colour_hex = models.CharField(
        max_length=7,
        default="#000000",
        help_text=_("Hex colour code for the party. e.g. #000000"),
    )
    is_verified = models.BooleanField(default=False)

    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    # Set by accounts.deletion when the linked account is deleted.
    account_deleted = models.BooleanField(default=False, editable=False)
    deletion_id = models.UUIDField(null=True, blank=True, db_index=True, editable=False)

    date_created = models.DateTimeField(auto_now_add=True)
    date_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.short_name:
            self.short_name = self.short_name.upper()

        super().save(*args, **kwargs)


def aspirant_pic_upload_fn(instance, filename):
    extension = filename.split(".")[-1]
    return f"party/aspirants/{instance.first_name}.{extension}"


class Aspirant(models.Model):
    class Meta:
        verbose_name = "Aspirant"
        verbose_name_plural = "Aspirants"
        indexes = [
            models.Index(
                fields=["level", "county"], name="results_asp_level_county_idx"
            ),
            models.Index(
                fields=["level", "constituency"], name="results_asp_level_const_idx"
            ),
            models.Index(fields=["level", "ward"], name="results_asp_level_ward_idx"),
        ]

    LEVEL_CHOICES = [
        ("president", _("President")),
        ("governor", _("Governor")),
        ("senator", _("Senator")),
        ("mp", _("Member of Parliament")),
        ("women_rep", _("Women Representative")),
        ("mca", _("Member of County Assembly")),
    ]

    first_name = models.CharField(max_length=120)
    last_name = models.CharField(max_length=120)
    surname = models.CharField(max_length=120, blank=True, null=True)

    party = models.ForeignKey(Party, on_delete=models.CASCADE)

    level = models.CharField(max_length=40, choices=LEVEL_CHOICES)

    passport_photo = models.FileField(
        upload_to=aspirant_pic_upload_fn, blank=True, null=True
    )
    county = models.ForeignKey(County, on_delete=models.SET_NULL, null=True, blank=True)
    constituency = models.ForeignKey(
        Constituency, on_delete=models.SET_NULL, null=True, blank=True
    )
    ward = models.ForeignKey(Ward, on_delete=models.SET_NULL, null=True, blank=True)
    registered_by = models.CharField(max_length=255, blank=True, null=True)
    is_verified = models.BooleanField(default=False)

    verified_by_party = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    # Set by accounts.deletion when the linked account is deleted.
    account_deleted = models.BooleanField(default=False, editable=False)
    deletion_id = models.UUIDField(null=True, blank=True, db_index=True, editable=False)

    def clean(self):
        if self.level == "president" and (
            self.county or self.constituency or self.ward
        ):
            raise ValidationError(
                _(
                    "President should not be associated with any county, constituency, or ward."
                )
            )
        if self.level == "governor" and (
            self.constituency or self.ward or not self.county
        ):
            raise ValidationError(
                _(
                    "Governor must be associated with a county but not a constituency or ward."
                )
            )
        if self.level == "senator" and (
            self.constituency or self.ward or not self.county
        ):
            raise ValidationError(
                _(
                    "Senator must be associated with a county but not a constituency or ward."
                )
            )
        if self.level == "mp" and (self.ward or self.county or not self.constituency):
            raise ValidationError(
                _(
                    "Member of Parliament must be associated with a constituency but not a county only or ward."
                )
            )
        if self.level == "women_rep" and (
            self.constituency or self.ward or not self.county
        ):
            raise ValidationError(
                _(
                    "Women Representative must be associated with a county only but not a constituency or ward."
                )
            )
        if self.level == "mca" and (self.constituency or self.county or not self.ward):
            raise ValidationError(
                _("Member of County Assembly must be associated with a ward only.")
            )

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return " ".join(
            part for part in (self.first_name, self.last_name, self.surname) if part
        )

    def __str__(self):
        return f"{self.level} - {self.first_name} {self.last_name} - {self.party.name}"


class PollingStationPresidentialResults(models.Model):
    class Meta:
        verbose_name = "Polling Station Presidential Results"
        verbose_name_plural = "Polling Station Presidential Results"
        unique_together = ("polling_station", "presidential_candidate")

    polling_station = models.ForeignKey(
        PollingStation,
        on_delete=models.CASCADE,
        related_name="presidential_polling_station",
    )
    presidential_candidate = models.ForeignKey(
        Aspirant, on_delete=models.CASCADE, related_name="presidential_candidate"
    )
    votes = models.PositiveIntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    added_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="presidential_results_uploaded_by",
    )
    # Set by accounts.deletion when the linked account is deleted.
    account_deleted = models.BooleanField(default=False, editable=False)
    deletion_id = models.UUIDField(null=True, blank=True, db_index=True, editable=False)

    def clean(self):
        if self.presidential_candidate.level != "president":
            raise ValidationError(_("Candidate is not running for president."))

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


def upload_to_presidential_extras(instance, filename):

    polling_center = instance.polling_station.polling_center
    ward = polling_center.ward
    constituency = ward.constituency
    county = constituency.county
    return f"forms/34A/{county.name}/{constituency.name}/{ward.name}/{polling_center.name}/{instance.polling_station.code}/{filename}"


class PollingStationPresidentialExtras(models.Model):
    class Meta:
        verbose_name = "Polling Station Presidential Extras"
        verbose_name_plural = "Polling Station Presidential Extras"

    polling_station = models.ForeignKey(
        PollingStation,
        on_delete=models.CASCADE,
        related_name="presidential_extras_polling_station",
    )

    form_34A = models.FileField(
        upload_to=upload_to_presidential_extras,
        blank=True,
        null=True,
    )  # Form 34A is the official results form for presidential elections

    rejected_votes = models.PositiveIntegerField(default=0)
    rejected_objected_to_votes = models.PositiveIntegerField(
        default=0
    )  # votes rejected by presiding officer but objected to by party agents
    disputed_votes = models.PositiveIntegerField(default=0)
    valid_votes_cast = models.PositiveIntegerField(default=0)

    is_verified = models.BooleanField(default=False)
    added_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="presidential_extras_uploaded_by",
    )
    # Set by accounts.deletion when the linked account is deleted.
    account_deleted = models.BooleanField(default=False, editable=False)
    deletion_id = models.UUIDField(null=True, blank=True, db_index=True, editable=False)

    def __str__(self) -> str:
        return f"Pres extras for {self.polling_station}"


class PollingStationGovernorResults(models.Model):
    class Meta:
        unique_together = ("polling_station", "governor_candidate")
        verbose_name = "Polling Station Governor Results"
        verbose_name_plural = "Polling Station Governor Results"

    polling_station = models.ForeignKey(
        PollingStation,
        on_delete=models.CASCADE,
        related_name="governor_polling_station",
    )
    governor_candidate = models.ForeignKey(
        Aspirant, on_delete=models.CASCADE, related_name="governor_candidate"
    )
    votes = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.polling_station} - {self.governor_candidate} - {self.votes}"

    def clean(self):
        if self.governor_candidate.level != "governor":
            raise ValidationError(_("Candidate is not running for governor."))

        if self.governor_candidate and self.polling_station:
            station_county = (
                self.polling_station.polling_center.ward.constituency.county
            )
            governor_county = self.governor_candidate.county

            if station_county != governor_county:
                raise ValidationError(
                    _(
                        "Governor candidate must be from the same county as the polling station."
                    )
                )

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class PollingStationSenatorResults(models.Model):
    class Meta:
        unique_together = ("polling_station", "senator_candidate")
        verbose_name = "Polling Station Senator Results"
        verbose_name_plural = "Polling Station Senator Results"

    polling_station = models.ForeignKey(
        PollingStation, on_delete=models.CASCADE, related_name="senator_polling_station"
    )
    senator_candidate = models.ForeignKey(
        Aspirant, on_delete=models.CASCADE, related_name="senator_candidate"
    )
    votes = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.polling_station} - {self.senator_candidate} - {self.votes}"

    def clean(self):
        if self.senator_candidate.level != "senator":
            raise ValidationError(_("Candidate is not running for senator."))

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class PollingStationWomenRepResults(models.Model):
    class Meta:
        unique_together = ("polling_station", "woman_rep_candidate")
        verbose_name = "Polling Station  Women Rep Results"
        verbose_name_plural = "Polling Station Women Rep Results"

    polling_station = models.ForeignKey(
        PollingStation,
        on_delete=models.CASCADE,
        related_name="woman_rep_polling_station",
    )
    woman_rep_candidate = models.ForeignKey(
        Aspirant, on_delete=models.CASCADE, related_name="woman_rep_candidate"
    )
    votes = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.polling_station} - {self.woman_rep_candidate} - {self.votes}"

    def clean(self):
        if self.woman_rep_candidate.level != "women_rep":
            raise ValidationError(_("Candidate is not running for Women Rep."))

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class PollingStationMpResults(models.Model):
    class Meta:
        unique_together = ("polling_station", "mp_candidate")
        verbose_name = "Polling Station MP Results"
        verbose_name_plural = "Polling Station MP Results"

    polling_station = models.ForeignKey(
        PollingStation, on_delete=models.CASCADE, related_name="mp_polling_station"
    )
    mp_candidate = models.ForeignKey(
        Aspirant, on_delete=models.CASCADE, related_name="mp_candidate"
    )
    votes = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.polling_station} - {self.mp_candidate} - {self.votes}"

    def clean(self):
        if self.mp_candidate.level != "mp":
            raise ValidationError(_("Candidate is not running for MP."))

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class PollingStationMCAResults(models.Model):
    class Meta:
        unique_together = ("polling_station", "mca_candidate")
        verbose_name = "Polling Station MCA Results"
        verbose_name_plural = "Polling Station MCA Results"

    polling_station = models.ForeignKey(
        PollingStation, on_delete=models.CASCADE, related_name="mca_polling_station"
    )
    mca_candidate = models.ForeignKey(
        Aspirant, on_delete=models.CASCADE, related_name="mca_candidate"
    )
    votes = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.polling_station} - {self.mca_candidate} - {self.votes}"

    def clean(self):
        if self.mca_candidate.level != "mca":
            raise ValidationError(_("Candidate is not running for MCA."))

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


def upload_storage():
    # Its own storage: results form photos are never served at a public address.
    return storages["uploads"]


def _upload_folder(upload):
    # Sorted by place so the bucket can be browsed by hand. The numbers match
    # the Code boxes on the form: county, constituency, ward, then station.
    station = upload.polling_station
    ward = station.polling_center.ward
    constituency = ward.constituency
    return (
        f"result-uploads/{constituency.county.number:03d}/{constituency.number:03d}"
        f"/{ward.number:04d}/{station.code}/{upload.race}"
    )


def upload_photo_path(instance, filename):
    # Named by the upload's random id, so it sits beside its preview.
    return f"{_upload_folder(instance)}/{instance.id}.jpg"


def upload_preview_path(instance, filename):
    return f"{_upload_folder(instance)}/{instance.id}-preview.jpg"


class ResultUpload(models.Model):
    """One photo of a results form and one tally, from one account: typed,
    or copied from the earlier upload the person agrees with.

    A requested retake preserves the original evidence. Only one upload is
    current for each account, station and race.
    """

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["added_by", "polling_station", "race"],
                condition=models.Q(is_current=True),
                name="one_current_upload_per_account_station_race",
            ),
        ]
        indexes = [
            models.Index(
                fields=["polling_station", "race", "created_at"],
                condition=models.Q(is_current=True),
                name="results_upload_curr_st_idx",
            ),
        ]

    RACE_CHOICES = Aspirant.LEVEL_CHOICES

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Generated once by the application; a repeated request returns this row.
    key = models.UUIDField(unique=True, editable=False)
    added_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="result_uploads"
    )
    polling_station = models.ForeignKey(
        PollingStation, on_delete=models.PROTECT, related_name="result_uploads"
    )
    race = models.CharField(max_length=40, choices=RACE_CHOICES)
    # Aspirant id (as text) to votes, for every candidate in the race.
    votes = models.JSONField()
    rejected_votes = models.PositiveIntegerField()
    disputed_votes = models.PositiveIntegerField()
    photo = models.FileField(storage=upload_storage, upload_to=upload_photo_path)
    # A smaller copy that loads quickly; empty when the photo is already small.
    preview = models.FileField(
        storage=upload_storage, upload_to=upload_preview_path, blank=True
    )
    # False when the photo was taken with Capture anyway.
    quality_checked = models.BooleanField()
    # Assigned by the server; a grade sent by the application is ignored.
    # Uploads stored before the check existed had no fix.
    location_grade = models.CharField(
        max_length=20, choices=GRADES, default=LOCATION_UNKNOWN
    )
    # Kept after the position itself is deleted; alone they place nobody.
    fix_accuracy_m = models.FloatField(null=True, blank=True)
    distance_to_centre_m = models.FloatField(null=True, blank=True)
    # The form's QR code as the server read it from the photo. A failed read
    # never blocks an upload; uploads stored before the check are not_checked.
    server_qr_result = models.CharField(
        max_length=20, choices=QR_RESULTS, default=NOT_CHECKED
    )
    # The 17 digits read, or empty when no form code was read.
    server_qr_value = models.CharField(max_length=17, blank=True)
    # When the device says the photo was taken.
    captured_at = models.DateTimeField(null=True, blank=True)
    # The earlier upload this one agrees with. Nothing was typed:
    # the tally is a copy of that upload's.
    agrees_with = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="agreements",
    )
    # The earlier upload this one disagrees with: the one its photo was
    # compared with. Empty for a first upload and for an agreement.
    disputes = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="disputed_by",
    )
    # The photo shows an earlier upload's sheet with a figure changed since
    # that photo was taken. Keep the observation even after review.
    form_changed = models.BooleanField(default=False)
    review_excluded = models.BooleanField(default=False)
    # On the newer upload, which photograph reviewers chose for this pair.
    resolved_photo = models.CharField(max_length=6, blank=True)
    # The photo shows the same sheet as an earlier upload, but the figures
    # typed differ from it. Never counts until a reviewer reads those figures.
    contradicted = models.BooleanField(default=False)
    is_current = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # Set by accounts.deletion when the linked account is deleted.
    account_deleted = models.BooleanField(default=False, editable=False)
    deletion_id = models.UUIDField(null=True, blank=True, db_index=True, editable=False)

    def __str__(self) -> str:
        return f"{self.polling_station} - {self.race} - {self.created_at}"

    @property
    def countable(self):
        return (
            self.location_grade in COUNTABLE
            and self.server_qr_result in QR_COUNTS
            and not self.review_excluded
            and not self.contradicted
        )


class UploadDeviceFix(gis_models.Model):
    """Where the device was, kept apart from the upload so it can be deleted
    on its own (6 months after election day) and never reaches an API
    response. In the admin, only staff allowed to view it see it."""

    upload = models.OneToOneField(
        ResultUpload, on_delete=models.CASCADE, related_name="device_fix"
    )
    point = gis_models.PointField(srid=4326)


def check_photo_path(instance, filename):
    return f"{_upload_folder(instance)}/checks/{instance.id}.jpg"


def check_model_copy_path(instance, filename):
    return f"{_upload_folder(instance)}/checks/{instance.id}-model.jpg"


class MachineCheck(models.Model):
    """One machine check of a photo, before entry: a reading, or a comparison
    with an earlier upload's photo when the person agrees with it.

    Never changed once done or failed. Not public, and the reply never
    reaches the phone; the phone gets the outcome and the figures read one
    way.
    """

    READ = "read"
    COMPARE = "compare"
    KINDS = [(READ, "Reading"), (COMPARE, "Comparison")]

    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    STATUSES = [(RUNNING, "Running"), (DONE, "Done"), (FAILED, "Failed")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=10, choices=KINDS, default=READ)
    # Kept for the limits on machine readings.
    account = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="machine_checks"
    )
    # The earlier upload the person agrees with, set on both checks of an
    # agreement: the reading of the new photo and the comparison. A
    # comparison made for a person who does not agree also names the upload
    # it was compared with; its reading names none.
    reference = models.ForeignKey(
        ResultUpload,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="agreement_checks",
    )
    # For a comparison: the reading of the same new photo.
    read_check = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="comparisons",
    )
    polling_station = models.ForeignKey(
        PollingStation, on_delete=models.PROTECT, related_name="machine_checks"
    )
    race = models.CharField(max_length=40, choices=Aspirant.LEVEL_CHOICES)
    # The photo as taken, and the copy the model read. A comparison keeps
    # only the copy of the earlier upload's photo; the new photo's copy is
    # its reading's. Both are deleted at once when the photo is not a
    # results form.
    photo = models.FileField(
        storage=upload_storage, upload_to=check_photo_path, blank=True
    )
    model_copy = models.FileField(
        storage=upload_storage, upload_to=check_model_copy_path, blank=True
    )
    # Everything the model was given.
    input = models.JSONField()
    # The form's QR code, read by the server before the model is called.
    server_qr_result = models.CharField(
        max_length=20, choices=QR_RESULTS, default=NOT_CHECKED
    )
    server_qr_value = models.CharField(max_length=17, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=RUNNING)
    # An outcome code when done; an error code when failed.
    outcome = models.CharField(max_length=40, blank=True)
    error = models.CharField(max_length=40, blank=True)
    # Each model tried, in order, with its error code or None.
    attempts = models.JSONField(default=list)
    reply = models.JSONField(null=True, blank=True)
    model = models.CharField(max_length=60, blank=True)
    provider_request_id = models.CharField(max_length=100, blank=True)
    usage = models.JSONField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    # Set when the person submits the prefilled form.
    upload = models.ForeignKey(
        ResultUpload,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="machine_checks",
    )

    def __str__(self) -> str:
        return f"{self.polling_station} - {self.race} - {self.status}"


class ResultState(models.Model):
    """One change of the public state of a station and race, with the
    tallies and supports that caused it. Never edited; the newest row is the
    current state."""

    NO_RESULT = "no_result"
    WAITING = "waiting"
    CONFIRMED = "confirmed"
    DIFFERENT_READING = "different_reading"
    CONTESTED = "contested"
    STATES = [
        (NO_RESULT, "No result"),
        (WAITING, "Waiting"),
        (CONFIRMED, "Confirmed"),
        (DIFFERENT_READING, "Different reading received"),
        (CONTESTED, "Contested"),
    ]

    polling_station = models.ForeignKey(
        PollingStation, on_delete=models.PROTECT, related_name="result_states"
    )
    race = models.CharField(max_length=40, choices=Aspirant.LEVEL_CHOICES)
    state = models.CharField(max_length=20, choices=STATES)
    # Every tally with a support: its figures and the ids of its supports.
    tallies = models.JSONField(default=list)
    # The index in tallies of the tally in the public result tables, if any.
    published = models.PositiveSmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["polling_station", "race", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.polling_station} - {self.race} - {self.state}"


class ResultFlag(models.Model):
    """A private flag on a station and race, raised and withdrawn by fixed
    rules in code. Never public; it changes no state, tally or total. One row
    per kind, so a flag raised again reuses its row."""

    ARITHMETIC = "arithmetic"
    ALTERATION = "alteration"
    FORM_CHANGED = "form_changed"
    KINDS = [
        (ARITHMETIC, "Arithmetic"),
        (ALTERATION, "Visible figure change"),
        (FORM_CHANGED, "Changed form"),
    ]

    polling_station = models.ForeignKey(
        PollingStation, on_delete=models.PROTECT, related_name="result_flags"
    )
    race = models.CharField(max_length=40, choices=Aspirant.LEVEL_CHOICES)
    kind = models.CharField(max_length=20, choices=KINDS)
    raised_at = models.DateTimeField()
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    # Only staff withdraw a form-changed flag; the clearing is recorded here.
    cleared_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["polling_station", "race", "kind"], name="one_flag_per_kind"
            )
        ]

    def __str__(self) -> str:
        return f"{self.polling_station} - {self.race} - {self.kind}"


# Kept in a separate module so result ingestion does not carry access-policy code.
from results.dashboard_models import (  # noqa: E402, F401
    DashboardMember,
    MediaHouse,
    ResultsDashboard,
)
from results.review_models import (  # noqa: E402, F401
    AgentInvitation,
    ApprovedAgent,
    Notification,
    NotificationPreference,
    NotificationSwitch,
    PartyRepresentative,
    ReadingSwitch,
    RefusedAgentNumber,
    Review,
    ReviewerGrant,
    ReviewItem,
    Strike,
)
