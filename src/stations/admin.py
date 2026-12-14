from django.contrib import admin

from leaflet.admin import LeafletGeoAdmin

from accounts.admin import KeptContributionAdmin
from stations.models import (
    Constituency,
    County,
    PollingCenter,
    PollingCenterVerification,
    PollingStation,
    Ward,
)


@admin.register(County)
class CountyAdmin(LeafletGeoAdmin):
    list_display = (
        "name",
        "number",
    )
    search_fields = ("name", "slug")
    ordering = ("number",)


@admin.register(Constituency)
class ConstituencyAdmin(LeafletGeoAdmin):
    list_display = ("name", "number", "county")
    list_select_related = ("county",)
    search_fields = ("name",)
    list_filter = ("county",)
    ordering = ("number",)


@admin.register(Ward)
class WardAdmin(LeafletGeoAdmin):
    readonly_fields = ("number",)
    list_select_related = ("constituency__county",)
    list_display = (
        "name",
        "number",
        "constituency",
        "constituency__county",
    )
    search_fields = ("name", "number")
    list_filter = ("constituency",)
    ordering = ("constituency__county",)


@admin.register(PollingCenter)
class PollingCenterAdmin(KeptContributionAdmin, LeafletGeoAdmin):
    readonly_fields = ("code",)
    list_select_related = ("ward__constituency__county",)
    list_display = (
        "name",
        "code",
        "number_of_streams",
        "location_upvotes",
        "is_verified",
        "ward",
        "ward__constituency",
        "ward__constituency__county",
    )

    search_fields = (
        "name",
        "code",
        "ward__constituency__county__name",
        "ward__constituency__name",
    )
    list_filter = ("is_verified", "ward__constituency__county")
    ordering = ("ward__constituency__county",)


@admin.register(PollingStation)
class PollingStationAdmin(KeptContributionAdmin, LeafletGeoAdmin):
    list_select_related = ("polling_center__ward__constituency__county",)
    list_display = (
        "polling_center",
        "code",
        "stream_number",
        "polling_center__ward",
        "polling_center__ward__constituency",
        "polling_center__ward__constituency__county",
    )

    search_fields = (
        "polling_center__name",
        "code",
        "polling_center__ward__constituency__county__name",
        "polling_center__ward__constituency__name",
    )
    list_filter = ("polling_center",)
    ordering = ("polling_center__ward__constituency__county",)


@admin.register(PollingCenterVerification)
class PollingCenterVerificationAdmin(KeptContributionAdmin, LeafletGeoAdmin):
    list_select_related = ("polling_center", "verified_by")
    list_display = (
        "polling_center",
        "account",
        "is_upvote",
        "ai_suggestion",
        "ai_model",
        "nominatim",
        "date_modified",
    )
    search_fields = ("polling_center__name", "ai_model")
    list_filter = (
        "polling_center__ward__constituency__county",
        "is_upvote",
        "ai_suggestion",
        "ai_model",
        "nominatim",
    )
    autocomplete_fields = [
        "polling_center",
    ]
