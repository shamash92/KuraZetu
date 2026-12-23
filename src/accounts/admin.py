from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.core.exceptions import PermissionDenied

from knox.models import AuthToken

from .deletion import delete_account
from .forms import MyAdminPasswordChangeForm, UserAdminChangeForm, UserAdminCreationForm
from .models import (
    NativeToken,
    PhoneVerificationChallenge,
    PhoneVerificationRateScope,
    PhoneVerificationSend,
    PhoneVerificationTicket,
    User,
    mask_phone_number,
)


class KeptContributionAdmin:
    """For models whose rows stay when the linked account is deleted."""

    account_link = "verified_by"

    @admin.display(description="Account")
    def account(self, obj):
        if obj.account_deleted:
            return f"Deleted account {obj.deletion_id}"
        return getattr(obj, self.account_link) or "-"

    def get_readonly_fields(self, request, obj=None):
        return (*super().get_readonly_fields(request, obj), "account")


class UserAdmin(BaseUserAdmin):

    form = UserAdminChangeForm
    add_form = UserAdminCreationForm
    change_password_form = MyAdminPasswordChangeForm
    change_user_password_template: str = "admin/auth/user/change_password.html"

    def masked_phone(self, obj):
        """Display masked phone number for privacy."""
        return mask_phone_number(obj.phone_number)

    masked_phone.short_description = "Phone Number"

    # The fields to be used in displaying the User model.
    # These override the definitions on the base UserAdmin
    # that reference specific fields on auth.User.
    list_display = (
        "masked_phone",
        "is_verified",
        "first_name",
        "last_name",
        "admin",
        "polling_center",
    )
    list_filter = ("admin", "is_verified", "is_phone_verified")

    autocomplete_fields = ["polling_center"]

    readonly_fields = (
        "expo_push_token",
        "live_suspended",
        "live_suspended_at",
        "live_suspended_by",
    )

    fieldsets = (
        (None, {"fields": ("phone_number", "password", "expo_push_token")}),
        (
            "Personal info",
            {"fields": ("first_name", "last_name", "polling_center", "gender", "age")},
        ),
        (
            "Permissions",
            {
                "fields": (
                    "staff",
                    "active",
                    "is_verified",
                    "is_phone_verified",
                    "groups",
                )
            },
        ),
        (
            "Live streaming",
            {"fields": ("live_suspended", "live_suspended_at", "live_suspended_by")},
        ),
    )
    # add_fieldsets is not a standard ModelAdmin attribute. UserAdmin
    # overrides get_fieldsets to use this attribute when creating a user.
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("phone_number", "password1", "password2"),
            },
        ),
    )
    search_fields = ("phone_number",)
    ordering = ("phone_number",)
    filter_horizontal = ()
    actions = ["delete_selected_accounts"]

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not (request.user.is_active and request.user.is_admin):
            actions.pop("delete_selected_accounts", None)
        return actions

    @admin.action(description="Delete selected accounts")
    def delete_selected_accounts(self, request, queryset):
        if not (request.user.is_active and request.user.is_admin):
            raise PermissionDenied
        deleted = 0
        skipped_self = False
        for account in queryset:
            if account.pk == request.user.pk:
                skipped_self = True
                continue
            delete_account(account, channel="admin", by=request.user)
            deleted += 1
        if deleted:
            self.message_user(
                request,
                f"Deleted {deleted} account{'' if deleted == 1 else 's'}.",
            )
        if skipped_self:
            self.message_user(
                request,
                "Your own account cannot be deleted here.",
                level=messages.WARNING,
            )

    def has_delete_permission(self, request, obj=None):
        # Built-in admin deletion skips accounts.deletion (marking uploads and
        # logging). Superusers delete accounts via delete_selected_accounts.
        return False


admin.site.register(User, UserAdmin)


class ReadOnlyPhoneVerificationAdmin(admin.ModelAdmin):
    """Security records are created and consumed only by the verification service."""

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PhoneVerificationChallenge)
class PhoneVerificationChallengeAdmin(ReadOnlyPhoneVerificationAdmin):
    list_display = (
        "masked_phone",
        "purpose",
        "failed_attempts",
        "expires_at",
        "locked_until",
        "updated_at",
    )
    list_filter = ("purpose",)
    search_fields = ("phone_number",)
    ordering = ("-updated_at",)
    readonly_fields = (
        "id",
        "phone_number",
        "purpose",
        "user",
        "expires_at",
        "failed_attempts",
        "locked_until",
        "created_at",
        "updated_at",
    )
    fields = readonly_fields

    @admin.display(description="Phone number", ordering="phone_number")
    def masked_phone(self, obj):
        return mask_phone_number(obj.phone_number)


@admin.register(PhoneVerificationSend)
class PhoneVerificationSendAdmin(ReadOnlyPhoneVerificationAdmin):
    list_display = ("masked_phone", "purpose", "outcome", "created_at")
    list_filter = ("purpose", "outcome")
    ordering = ("-created_at",)
    readonly_fields = (
        "challenge",
        "purpose",
        "phone_reference",
        "client_ip_reference",
        "outcome",
        "provider_message_id",
        "created_at",
    )
    fields = readonly_fields

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("challenge")

    @admin.display(description="Phone number")
    def masked_phone(self, obj):
        return mask_phone_number(obj.challenge.phone_number)


@admin.register(PhoneVerificationRateScope)
class PhoneVerificationRateScopeAdmin(ReadOnlyPhoneVerificationAdmin):
    list_display = ("kind", "purpose", "updated_at")
    list_filter = ("kind", "purpose")
    ordering = ("-updated_at",)
    readonly_fields = ("kind", "purpose", "updated_at")
    fields = readonly_fields


@admin.register(PhoneVerificationTicket)
class PhoneVerificationTicketAdmin(ReadOnlyPhoneVerificationAdmin):
    list_display = (
        "purpose",
        "masked_phone",
        "expires_at",
        "consumed_at",
        "created_at",
    )
    list_filter = ("purpose",)
    ordering = ("-created_at",)
    readonly_fields = (
        "challenge",
        "purpose",
        "expires_at",
        "consumed_at",
        "created_at",
    )
    fields = readonly_fields

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("challenge")

    @admin.display(description="Phone number")
    def masked_phone(self, obj):
        return mask_phone_number(obj.challenge.phone_number)


# Knox's own admin mints a working token for any account and shows full phone
# numbers. NativeToken lists the same tokens by masked phone instead.
admin.site.unregister(AuthToken)


@admin.register(NativeToken)
class NativeTokenAdmin(admin.ModelAdmin):
    """Which accounts are signed in on Native. Deleting a token signs it out."""

    list_display = ("masked_phone", "created", "expiry")
    search_fields = ("user__phone_number",)
    ordering = ("-created",)
    readonly_fields = ("masked_phone", "created", "expiry")
    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user")

    @admin.display(description="Phone number")
    def masked_phone(self, obj):
        return mask_phone_number(obj.user.phone_number)
