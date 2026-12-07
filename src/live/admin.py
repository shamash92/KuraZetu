from django.contrib import admin

from live.models import LiveStream, LiveWindow


@admin.register(LiveWindow)
class LiveWindowAdmin(admin.ModelAdmin):
    """Staff open live streaming for the count by adding a window."""

    list_display = ["label", "starts_at", "ends_at"]
    search_fields = ["label"]


@admin.register(LiveStream)
class LiveStreamAdmin(admin.ModelAdmin):
    """Every stream, newest first. Streams are created and ended by the app."""

    list_display = [
        "shown_name",
        "shown_organisation",
        "polling_station",
        "state",
        "end_reason",
        "is_staff_test",
        "created_at",
    ]
    list_filter = ["state", "end_reason", "is_staff_test"]
    search_fields = ["shown_name", "shown_organisation", "polling_station__code"]
    readonly_fields = [field.name for field in LiveStream._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
