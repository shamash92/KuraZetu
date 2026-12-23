from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html, format_html_join

from accounts.admin import KeptContributionAdmin
from results import observations, reading
from results.dashboard_access import may_onboard
from results.dashboard_models import DashboardMember, MediaHouse, ResultsDashboard
from results.models import (
    ApprovedAgent,
    Aspirant,
    MachineCheck,
    Notification,
    NotificationSwitch,
    Party,
    PartyRepresentative,
    PollingStationGovernorResults,
    PollingStationMCAResults,
    PollingStationMpResults,
    PollingStationPresidentialExtras,
    PollingStationPresidentialResults,
    PollingStationSenatorResults,
    PollingStationWomenRepResults,
    ReadingSwitch,
    ResultFlag,
    ResultUpload,
    Review,
    ReviewerGrant,
    ReviewItem,
    Strike,
    UploadDeviceFix,
)


class AspirantAdmin(KeptContributionAdmin, admin.ModelAdmin):
    list_display = (
        "first_name",
        "last_name",
        "party",
        "level",
        "county",
        "constituency",
        "ward",
        "is_verified",
    )
    search_fields = (
        "first_name",
        "last_name",
        "surname",
        "party__name",
        "level",
        "county__name",
        "constituency__name",
        "ward__name",
    )
    list_filter = ("is_verified", "level", "party", "county", "constituency", "ward")
    autocomplete_fields = ["constituency", "ward"]

    ordering = ("-is_verified",)


admin.site.register(Aspirant, AspirantAdmin)


class PartyAdmin(KeptContributionAdmin, admin.ModelAdmin):
    list_display = ("name", "short_name", "is_verified", "party_colour_hex")
    search_fields = ("name", "short_name")
    list_filter = ("is_verified",)
    ordering = ("-is_verified",)


admin.site.register(Party, PartyAdmin)


class PollingStationPresidentialResultsAdmin(KeptContributionAdmin, admin.ModelAdmin):
    account_link = "added_by"
    list_display = (
        "polling_station",
        "presidential_candidate",
        "votes",
        "is_verified",
    )
    autocomplete_fields = ["polling_station"]
    search_fields = (
        "polling_station__polling_center__name",
        "presidential_candidate__first_name",
        "presidential_candidate__last_name",
    )
    list_filter = (
        "is_verified",
        "polling_station__polling_center__ward__constituency__county",
    )
    ordering = ("-is_verified",)


admin.site.register(
    PollingStationPresidentialResults,
    PollingStationPresidentialResultsAdmin,
)


class PollingStationPresidentialExtrasAdmin(KeptContributionAdmin, admin.ModelAdmin):
    account_link = "added_by"

    list_display = (
        "polling_station",
        "rejected_votes",
        "rejected_objected_to_votes",
        "disputed_votes",
        "valid_votes_cast",
        "is_verified",
        "account",
    )

    autocomplete_fields = [
        "polling_station",
    ]
    search_fields = ("polling_station__polling_center__name", "added_by")
    list_filter = ("is_verified",)


admin.site.register(
    PollingStationPresidentialExtras,
    PollingStationPresidentialExtrasAdmin,
)


class PollingStationGovernorResultsAdmin(admin.ModelAdmin):
    autocomplete_fields = ["polling_station", "governor_candidate"]

    list_display = (
        "polling_station",
        "governor_candidate",
        "votes",
    )


admin.site.register(
    PollingStationGovernorResults,
    PollingStationGovernorResultsAdmin,
)


class PollingStationSenatorResultsAdmin(admin.ModelAdmin):
    autocomplete_fields = ["polling_station", "senator_candidate"]

    list_display = (
        "polling_station",
        "senator_candidate",
        "votes",
    )
    search_fields = (
        "polling_station__polling_center__name",
        "senator_candidate__first_name",
        "senator_candidate__last_name",
    )


admin.site.register(
    PollingStationSenatorResults,
    PollingStationSenatorResultsAdmin,
)


class PollingStationWomenRepResultsAdmin(admin.ModelAdmin):
    autocomplete_fields = ["polling_station", "woman_rep_candidate"]

    list_display = (
        "polling_station",
        "woman_rep_candidate",
        "votes",
    )
    search_fields = (
        "polling_station__polling_center__name",
        "woman_rep_candidate__first_name",
    )


admin.site.register(
    PollingStationWomenRepResults,
    PollingStationWomenRepResultsAdmin,
)


class PollingStationMpResultsAdmin(admin.ModelAdmin):
    autocomplete_fields = ["polling_station"]

    list_display = (
        "polling_station",
        "mp_candidate",
        "votes",
    )
    search_fields = (
        "polling_station__polling_center__name",
        "mp_candidate__first_name",
        "mp_candidate__last_name",
    )


admin.site.register(
    PollingStationMpResults,
    PollingStationMpResultsAdmin,
)


class PollingStationMCAResultsAdmin(admin.ModelAdmin):
    autocomplete_fields = ["polling_station"]

    list_display = (
        "polling_station",
        "mca_candidate",
        "votes",
    )
    search_fields = (
        "polling_station__polling_center__name",
        "mca_candidate__first_name",
        "mca_candidate__last_name",
    )


admin.site.register(
    PollingStationMCAResults,
    PollingStationMCAResultsAdmin,
)


@admin.register(ResultUpload)
class ResultUploadAdmin(admin.ModelAdmin):
    """Uploads, read-only. The uploader's account is not shown, and where they
    stood only to staff allowed to view upload device fixes: an upload made
    away from the centre can show someone's home."""

    list_display = (
        "created_at",
        "polling_station",
        "race",
        "location_grade",
        "server_qr_result",
        "distance_to_centre_m",
        "fix_accuracy_m",
        "quality_checked",
        "form_changed",
        "is_current",
    )
    list_filter = (
        "race",
        "location_grade",
        "server_qr_result",
        "quality_checked",
        "form_changed",
        "polling_station__polling_center__ward__constituency__county",
    )
    search_fields = ("polling_station__code", "polling_station__polling_center__name")
    list_select_related = ("polling_station__polling_center",)
    ordering = ("-created_at",)
    fields = (
        "id",
        "polling_station",
        "race",
        "tally",
        "rejected_votes",
        "disputed_votes",
        "location_grade",
        "distance_to_centre_m",
        "fix_accuracy_m",
        "server_qr_result",
        "server_qr_value",
        "quality_checked",
        "captured_at",
        "created_at",
        "form_changed",
        "is_current",
        "photo_observations",
        "station_flags",
        "photo_links",
    )
    readonly_fields = (*fields, "device_position")

    def get_fields(self, request, obj=None):
        if request.user.has_perm("results.view_uploaddevicefix"):
            return (*self.fields, "device_position")
        return self.fields

    @admin.display(description="Device position (latitude, longitude)")
    def device_position(self, upload):
        fix = UploadDeviceFix.objects.filter(upload=upload).first()
        # A PostGIS point holds longitude as x and latitude as y.
        return f"{fix.point.y:.6f}, {fix.point.x:.6f}" if fix else None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Tally")
    def tally(self, upload):
        names = {
            str(aspirant.id): f"{aspirant.first_name} {aspirant.last_name}"
            for aspirant in Aspirant.objects.filter(pk__in=upload.votes)
        }
        return format_html_join(
            "",
            "<div>{}: {}</div>",
            ((names.get(key, key), votes) for key, votes in upload.votes.items()),
        )

    @admin.display(description="Photo observations")
    def photo_observations(self, upload):
        source, answers = observations.for_photo(upload)
        return format_html(
            "<strong>{}</strong>{}",
            source,
            format_html_join(
                "",
                "<div>{} — {}</div>",
                (
                    (
                        key.replace("_", " ").capitalize(),
                        (
                            str(value).replace("_", " ")
                            if value is not None
                            else "unknown"
                        ),
                    )
                    for key, value in sorted(answers.items())
                ),
            ),
        )

    @admin.display(description="Current station and race flags")
    def station_flags(self, upload):
        return (
            ", ".join(observations.flags(upload.polling_station, upload.race)) or "None"
        )

    @admin.display(description="Photo")
    def photo_links(self, upload):
        def link(which, label):
            url = reverse("admin:results_resultupload_photo", args=[upload.id, which])
            return format_html('<a href="{}" target="_blank">{}</a>', url, label)

        if not upload.preview:
            return link("full", "Photo")
        return format_html(
            "{} · {}", link("preview", "Preview"), link("full", "Full photo")
        )

    def get_urls(self):
        return [
            path(
                "<uuid:upload_id>/photo/<str:which>/",
                self.admin_site.admin_view(self.photo_view),
                name="results_resultupload_photo",
            ),
        ] + super().get_urls()

    def photo_view(self, request, upload_id, which):
        """The photo is private storage, so staff get it through the server."""
        if not self.has_view_permission(request):
            raise PermissionDenied
        if which not in ("full", "preview"):
            raise Http404
        upload = get_object_or_404(ResultUpload, pk=upload_id)
        stored = (
            upload.preview if which == "preview" and upload.preview else upload.photo
        )
        response = FileResponse(stored.open("rb"), content_type="image/jpeg")
        response["Cache-Control"] = "private, no-store"
        return response


@admin.register(MachineCheck)
class MachineCheckAdmin(admin.ModelAdmin):
    """Machine readings, read-only, to study what the model gets wrong.

    The account is not shown.
    """

    list_display = (
        "created_at",
        "polling_station",
        "race",
        "status",
        "outcome",
        "error",
        "reason",
        "model",
        "duration_ms",
    )
    list_filter = ("status", "outcome", "error", "server_qr_result", "race", "model")
    search_fields = ("polling_station__code",)
    list_select_related = ("polling_station__polling_center",)
    ordering = ("-created_at",)
    fields = (
        "id",
        "polling_station",
        "race",
        "status",
        "outcome",
        "error",
        "reason",
        "server_qr_result",
        "server_qr_value",
        "attempts",
        "model",
        "duration_ms",
        "usage",
        "provider_request_id",
        "created_at",
        "finished_at",
        "upload",
        "photo_links",
        "input",
        "reply",
    )
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Reason")
    def reason(self, check):
        """Why a reading failed, with the provider's own words when given."""
        if not check.error:
            return ""
        last = (check.attempts or [{}])[-1]
        detail = last.get("detail")
        reason = reading.ERROR_REASONS.get(check.error, check.error)
        return f"{reason} {detail}" if detail else reason

    @admin.display(description="Photo")
    def photo_links(self, check):
        def link(which, label):
            url = reverse("admin:results_machinecheck_photo", args=[check.id, which])
            return format_html('<a href="{}" target="_blank">{}</a>', url, label)

        return format_html(
            "{} · {}", link("model", "What the model read"), link("full", "Full photo")
        )

    def get_urls(self):
        return [
            path(
                "<uuid:check_id>/photo/<str:which>/",
                self.admin_site.admin_view(self.photo_view),
                name="results_machinecheck_photo",
            ),
        ] + super().get_urls()

    def photo_view(self, request, check_id, which):
        """The photo is private storage, so staff get it through the server."""
        if not self.has_view_permission(request):
            raise PermissionDenied
        if which not in ("full", "model"):
            raise Http404
        check = get_object_or_404(MachineCheck, pk=check_id)
        stored = check.model_copy if which == "model" else check.photo
        response = FileResponse(stored.open("rb"), content_type="image/jpeg")
        response["Cache-Control"] = "private, no-store"
        return response


@admin.register(MediaHouse)
class MediaHouseAdmin(admin.ModelAdmin):
    search_fields = ["name"]
    list_display = ["name"]


class DashboardMemberInline(admin.TabularInline):
    model = DashboardMember
    fields = [
        "phone_number",
        "is_owner",
        "can_stream",
        "can_view_dashboard",
        "user",
        "created_at",
    ]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_view_permission(self, request, obj=None):
        return may_onboard(request.user)

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ResultsDashboard)
class ResultsDashboardAdmin(admin.ModelAdmin):
    """Find a dashboard; owners, viewers and activation change on its access page."""

    list_display = ["name", "kind", "active", "access_page"]
    list_filter = ["kind", "active"]
    search_fields = ["name", "members__phone_number"]
    fields = ["name", "kind", "active", "created_at", "access_page"]
    readonly_fields = fields
    inlines = [DashboardMemberInline]

    @admin.display(description="Access page")
    def access_page(self, dashboard):
        return format_html(
            '<a href="/ui/dashboards/{}/access/">Manage access</a>', dashboard.pk
        )

    def has_view_permission(self, request, obj=None):
        return may_onboard(request.user)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def _decide(status):
    @transaction.atomic
    def action(modeladmin, request, queryset):
        accounts = list(
            queryset.select_for_update().values_list("account_id", flat=True)
        )
        queryset.update(
            status=status, decided_at=timezone.now(), decided_by=request.user
        )
        if status != ReviewerGrant.APPROVED:
            ReviewItem.objects.filter(held_by_id__in=accounts).update(
                held_by=None, held_until=None
            )

    action.__name__ = f"mark_{status}"
    action.short_description = f"Mark selected grants {status}"
    return action


@admin.register(ReviewerGrant)
class ReviewerGrantAdmin(admin.ModelAdmin):
    """Approving, declining and removing a grant is recorded with the time
    and the staff account; the admin log keeps each change."""

    list_display = ("account", "party", "status", "applied_at", "decided_at")
    list_filter = ("status", "party")
    search_fields = ("account__phone_number",)
    readonly_fields = ("applied_at", "decided_at", "decided_by")
    autocomplete_fields = ("account",)
    actions = [
        _decide(ReviewerGrant.APPROVED),
        _decide(ReviewerGrant.DECLINED),
        _decide(ReviewerGrant.REMOVED),
    ]

    def save_model(self, request, obj, form, change):
        if "status" in form.changed_data:
            obj.decided_at = timezone.now()
            obj.decided_by = request.user
        super().save_model(request, obj, form, change)
        if obj.status != ReviewerGrant.APPROVED or obj.party_id:
            ReviewItem.objects.filter(held_by=obj.account).update(
                held_by=None, held_until=None
            )


class ReviewInline(admin.TabularInline):
    model = Review
    extra = 0
    fields = ("created_at", "reviewer", "party", "kind", "votes", "checklist")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReviewItem)
class ReviewItemAdmin(admin.ModelAdmin):
    """Staff see which reviewer made which review; no one else does."""

    list_display = ("upload", "reason", "priority", "created_at", "closed_at")
    list_filter = ("reason", "priority", ("closed_at", admin.EmptyFieldListFilter))
    readonly_fields = (
        "upload",
        "reason",
        "priority",
        "readings_needed",
        "created_at",
        "closed_at",
        "held_by",
        "held_until",
    )
    inlines = [ReviewInline]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ResultFlag)
class ResultFlagAdmin(admin.ModelAdmin):
    """Flags are raised and withdrawn by code. Staff only clear a
    form-changed flag, which records who cleared it and when."""

    list_display = (
        "polling_station",
        "race",
        "kind",
        "raised_at",
        "withdrawn_at",
        "cleared_by",
    )
    list_filter = ("kind", "race", ("withdrawn_at", admin.EmptyFieldListFilter))
    search_fields = ("polling_station__code",)
    readonly_fields = list_display
    actions = ["clear_form_changed"]

    @admin.action(description="Clear the selected form-changed flags")
    def clear_form_changed(self, request, queryset):
        flags = queryset.filter(kind=ResultFlag.FORM_CHANGED, withdrawn_at__isnull=True)
        for flag in flags:
            observations.clear_form_changed(flag, request.user)
        cleared = len(flags)
        self.message_user(
            request,
            f"Cleared {cleared} form-changed flag{'' if cleared == 1 else 's'}.",
        )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PartyRepresentative)
class PartyRepresentativeAdmin(admin.ModelAdmin):
    list_display = ("account", "party", "active", "approved_at")
    list_filter = ("active", "party")
    autocomplete_fields = ("account",)
    readonly_fields = ("approved_at", "approved_by")

    def save_model(self, request, obj, form, change):
        if not change:
            obj.approved_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(ApprovedAgent)
class ApprovedAgentAdmin(admin.ModelAdmin):
    """Who registered each agent and when, for staff."""

    list_display = ("account", "party", "registered_by", "registered_at", "revoked_at")
    list_filter = ("party", ("revoked_at", admin.EmptyFieldListFilter))
    readonly_fields = ("account", "party", "registered_by", "registered_at")

    def has_add_permission(self, request):
        return False


@admin.register(NotificationSwitch)
class NotificationSwitchAdmin(admin.ModelAdmin):
    """Stop all notifications, or one kind, at once."""

    list_display = ("kind", "stopped")
    list_editable = ("stopped",)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "kind", "level", "audience", "text")
    list_filter = ("kind", "level", "audience")
    readonly_fields = [f.name for f in Notification._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReadingSwitch)
class ReadingSwitchAdmin(admin.ModelAdmin):
    """Switch machine reading off at once, for everyone."""

    list_display = ("__str__", "off", "changed_at")
    list_editable = ("off",)


@admin.register(Strike)
class StrikeAdmin(admin.ModelAdmin):
    """Removing a strike lifts a suspension; who removed it is recorded."""

    list_display = ("account", "created_at", "removed_at", "removed_by")
    list_filter = (("removed_at", admin.EmptyFieldListFilter),)
    readonly_fields = ("account", "upload", "created_at", "removed_at", "removed_by")
    actions = ["remove"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Remove the selected strikes")
    def remove(self, request, queryset):
        queryset.filter(removed_at__isnull=True).update(
            removed_at=timezone.now(), removed_by=request.user
        )
