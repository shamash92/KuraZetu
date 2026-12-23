from django.contrib.auth import get_user_model
from django.contrib.gis.db import models as gis_models
from django.db import models
from django.utils.text import slugify

User = get_user_model()


class County(gis_models.Model):
    class Meta:

        verbose_name = "County"
        verbose_name_plural = "Counties"

    name = models.CharField(max_length=255, unique=True)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    number = models.PositiveIntegerField(unique=True, editable=False)

    boundary = gis_models.PolygonField(blank=True, null=True)
    multi_boundary = gis_models.MultiPolygonField(
        srid=4326, blank=True, null=True
    )  # For Mombasa only

    is_diaspora = models.BooleanField(default=False)
    is_prisons = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Constituency(gis_models.Model):
    class Meta:

        verbose_name = "Constituency"
        verbose_name_plural = "Constituencies"

    name = models.CharField(max_length=255, unique=True)
    county = models.ForeignKey(
        County, on_delete=models.CASCADE, related_name="constituencies"
    )
    boundary = gis_models.PolygonField(blank=True, null=True)
    number = models.PositiveIntegerField(unique=True, editable=False)
    is_diaspora = models.BooleanField(default=False)
    is_prisons = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Ward(gis_models.Model):
    name = models.CharField(max_length=255, unique=True)
    constituency = models.ForeignKey(
        Constituency,
        on_delete=models.CASCADE,
        related_name="wards",
    )
    boundary = gis_models.PolygonField(
        blank=True,
        null=True,
    )
    number = models.PositiveIntegerField(unique=True, editable=False)
    is_diaspora = models.BooleanField(default=False)
    is_prisons = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class PollingCenter(gis_models.Model):
    class Meta:

        verbose_name = "Polling Center"
        verbose_name_plural = "Polling Centers"

        unique_together = ("code", "ward", "name")
        indexes = [
            models.Index(
                fields=["id"],
                condition=models.Q(is_verified=False, pin_location__isnull=False),
                name="pc_unverified_pinned_id_idx",
            ),
            models.Index(
                fields=["ward", "id"],
                condition=models.Q(is_verified=False, pin_location__isnull=False),
                name="pc_unverified_ward_id_idx",
            ),
        ]

    code = models.CharField(max_length=8, editable=False)
    name = models.CharField(max_length=255)

    ward = models.ForeignKey(Ward, on_delete=models.CASCADE)

    number_of_streams = models.PositiveIntegerField(default=1)

    pin_location = gis_models.PointField(blank=True, null=True)
    pin_location_error = models.CharField(max_length=255, blank=True, null=True)

    # How far an upload may be from the pin and still match the centre.
    radius = models.FloatField(default=0.1, help_text="km")
    boundary = gis_models.PolygonField(blank=True, null=True)

    is_verified = models.BooleanField(default=False)
    # A situation where certain polling centers are actually located outside the provided ward boundaries
    is_outside_ward_boundary = models.BooleanField(default=False)
    location_upvotes = models.PositiveIntegerField(default=0)
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    # Set by accounts.deletion when the linked account is deleted.
    account_deleted = models.BooleanField(default=False, editable=False)
    deletion_id = models.UUIDField(null=True, blank=True, db_index=True, editable=False)

    def __str__(self):
        return str(self.name)

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        # Snapshot the persisted values so save() can diff pin_location and
        # boundary against them instead of re-fetching the row. A field that
        # was deferred at load time is left unsnapshotted, and save() falls
        # back to fetching the row.
        if "pin_location" in field_names:
            instance._db_pin_location = instance.pin_location
        if "boundary" in field_names:
            instance._db_boundary = instance.boundary
        return instance

    def save(self, *args, **kwargs):
        creating = self._state.adding
        update_boundary = False

        if not creating:
            if hasattr(self, "_db_pin_location") and hasattr(self, "_db_boundary"):
                old_pin_location = self._db_pin_location
                old_boundary = self._db_boundary
            else:
                # The instance was not loaded through the ORM (or one of the
                # fields was deferred), so the persisted values are unknown.
                old = type(self).objects.get(pk=self.pk)
                old_pin_location = old.pin_location
                old_boundary = old.boundary

            if old_pin_location != self.pin_location:
                update_boundary = True
            if self.pin_location and self.boundary is None:
                update_boundary = True
            if old_boundary != self.boundary:
                if self.boundary is None:
                    pass
                else:
                    self.pin_location = self.boundary.centroid
        else:
            update_boundary = True

        if update_boundary and self.pin_location:
            center = self.pin_location
            radius = self.radius * 0.008
            circle = center.buffer(radius)
            self.boundary = circle

        if self.boundary and self.pin_location is None:
            self.pin_location = self.boundary.centroid

        super().save(*args, **kwargs)

        # The persisted values now match the instance, so a second save() on
        # it must diff against these, not the values from the original load.
        self._db_pin_location = self.pin_location
        self._db_boundary = self.boundary


class PollingStation(models.Model):
    class Meta:

        verbose_name = "Polling Station"
        verbose_name_plural = "Polling Stations"
        unique_together = ("polling_center", "code")

    polling_center = models.ForeignKey(
        PollingCenter, on_delete=models.CASCADE, related_name="streams"
    )

    stream_number = models.PositiveIntegerField(blank=True, null=True)

    code = models.CharField(max_length=30, editable=False, unique=True)
    registered_voters = models.PositiveIntegerField()

    date_created = models.DateTimeField(auto_now_add=True)
    date_modified = models.DateTimeField(auto_now=True)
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

    def __str__(self):
        return f"{self.polling_center} - Stream {self.code}"

    def save(self, *args, **kwargs):
        if not self.stream_number:
            num = self.code[-2:]
            self.stream_number = int(num)

        super().save(*args, **kwargs)


class PollingCenterVerification(gis_models.Model):
    class Meta:

        verbose_name = "Polling Center Verification"
        verbose_name_plural = "Polling Center Verifications"
        indexes = [
            models.Index(
                fields=["polling_center", "is_upvote"],
                name="pcv_center_upvote_idx",
            ),
            models.Index(
                fields=["polling_center", "verified_by"],
                name="pcv_center_user_idx",
            ),
            models.Index(
                fields=["verified_by", "polling_center"],
                name="pcv_user_center_idx",
            ),
        ]

    polling_center = models.ForeignKey(
        PollingCenter, on_delete=models.CASCADE, related_name="verifications"
    )

    number_of_streams = models.PositiveIntegerField(default=1)

    pin_location = gis_models.PointField(blank=True, null=True)
    comments = models.CharField(max_length=255, blank=True, null=True)

    radius = models.FloatField(default=0.05, help_text="km")
    boundary = gis_models.PolygonField(blank=True, null=True)

    anonymous_verification = models.BooleanField(default=False)
    is_upvote = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    # Set by accounts.deletion when the linked account is deleted.
    account_deleted = models.BooleanField(default=False, editable=False)
    deletion_id = models.UUIDField(null=True, blank=True, db_index=True, editable=False)

    ai_suggestion = models.BooleanField(default=False)
    ai_model = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="Name of the AI model used, e.g., 'claude-4.7-xhigh', 'gemini-3.5-flash'.",
    )
    nominatim = models.BooleanField(default=False)

    # Set when the suggestion falls far from the dominant cluster. Stored for
    # transparency but ignored by consensus.
    is_outlier = models.BooleanField(default=False)
    # Set when the suggested pin is outside the centre's ward. Also ignored by
    # consensus; enough of these mark a centre whose site is outside its ward.
    is_outside_ward_boundary = models.BooleanField(default=False)

    date_modified = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.polling_center.name)

    def save(self, *args, **kwargs):
        update_boundary = False

        if self.pin_location:
            center = self.pin_location
            radius = self.radius * 0.008
            circle = center.buffer(radius)
            self.boundary = circle

        super().save(*args, **kwargs)
