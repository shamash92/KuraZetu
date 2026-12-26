from django.contrib import admin

from historical.models import (
    Aspirant2017,
    GovernorResults,
    MCAResults,
    MPResults,
    PresidentialResults,
    SenatorResults,
    WomenRepResults,
)

ASPIRANT_SEARCH_FIELDS = (
    "aspirant__first_name",
    "aspirant__last_name",
    "aspirant__surname",
)


class PresidentialResultsAdmin(admin.ModelAdmin):
    list_display = ("county", "aspirant", "aspirant_votes")
    list_filter = ("county",)
    search_fields = ("county__name", *ASPIRANT_SEARCH_FIELDS)


admin.site.register(PresidentialResults, PresidentialResultsAdmin)


class Aspirant2017Admin(admin.ModelAdmin):
    list_display = (
        "first_name",
        "last_name",
        "surname",
        "party",
        "level",
        "is_running_mate",
        "county",
        "constituency",
        "ward",
    )
    list_filter = ("county", "constituency", "party", "level")


admin.site.register(Aspirant2017, Aspirant2017Admin)


class GovernorResultsAdmin(admin.ModelAdmin):
    list_display = ("county", "aspirant", "running_mate", "aspirant_votes")
    list_filter = ("county",)
    search_fields = ("county__name", *ASPIRANT_SEARCH_FIELDS)


admin.site.register(GovernorResults, GovernorResultsAdmin)


class SenatorResultsAdmin(admin.ModelAdmin):
    list_display = ("county", "aspirant", "aspirant_votes")
    list_filter = ("county",)
    search_fields = ("county__name", *ASPIRANT_SEARCH_FIELDS)


admin.site.register(SenatorResults, SenatorResultsAdmin)


class WomenRepResultsAdmin(admin.ModelAdmin):
    list_display = ("county", "aspirant", "aspirant_votes")
    list_filter = ("county",)
    search_fields = ("county__name", *ASPIRANT_SEARCH_FIELDS)


admin.site.register(WomenRepResults, WomenRepResultsAdmin)


class MPResultsAdmin(admin.ModelAdmin):
    list_display = ("constituency", "aspirant", "aspirant_votes")
    list_filter = ("constituency",)
    search_fields = ("constituency__name", *ASPIRANT_SEARCH_FIELDS)


admin.site.register(MPResults, MPResultsAdmin)


class MCAResultsAdmin(admin.ModelAdmin):
    list_display = ("ward", "aspirant", "aspirant_votes")
    list_filter = ("ward",)
    search_fields = ("ward__name", *ASPIRANT_SEARCH_FIELDS)


admin.site.register(MCAResults, MCAResultsAdmin)
