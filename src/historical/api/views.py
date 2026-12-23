import hashlib
import json

from django.core.cache import cache
from django.http import HttpResponseNotModified

from rest_framework.generics import ListAPIView
from rest_framework.response import Response

from historical.api.serializers import (
    GovernorResultsSerializer,
    MCAResultsSerializer,
    MPResultsSerializer,
    PresidentialResultsSerializer,
    SenatorResultsSerializer,
    WomenRepResultsSerializer,
)
from historical.models import (
    GovernorResults,
    MCAResults,
    MPResults,
    PresidentialResults,
    SenatorResults,
    WomenRepResults,
)

HISTORICAL_CACHE_TTL = 60 * 60 * 24  # 24 hours; historical data is immutable.
HISTORICAL_CACHE_CONTROL = f"public, max-age={HISTORICAL_CACHE_TTL}"


def _compute_etag(payload):
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]
    return f'"{digest}"'


class CachedHistoricalResultsView(ListAPIView):
    pagination_class = None
    office = ""
    area_kwarg = ""
    area_filter = ""
    model = None
    select_related_fields = ()
    defer_fields = ()

    def get_queryset(self):
        area_number = self.kwargs.get(self.area_kwarg)
        year = self.kwargs.get("year")
        return (
            self.model.objects.filter(
                **{self.area_filter: area_number, "aspirant__year": year}
            )
            .select_related(*self.select_related_fields)
            .defer(*self.defer_fields)
        )

    def _cache_key(self):
        area_number = self.kwargs.get(self.area_kwarg)
        year = self.kwargs.get("year")
        return f"historical:{self.office}:v1:{year}:{area_number}"

    def list(self, request, *args, **kwargs):
        cache_key = self._cache_key()
        cached = cache.get(cache_key)
        if cached is None:
            queryset = self.filter_queryset(self.get_queryset())
            data = self.get_serializer(queryset, many=True).data
            etag = _compute_etag(data)
            cache.set(cache_key, (data, etag), timeout=HISTORICAL_CACHE_TTL)
        else:
            data, etag = cached

        if request.headers.get("If-None-Match") == etag:
            response = HttpResponseNotModified()
            response["ETag"] = etag
            response["Cache-Control"] = HISTORICAL_CACHE_CONTROL
            return response

        response = Response(data)
        response["ETag"] = etag
        response["Cache-Control"] = HISTORICAL_CACHE_CONTROL
        return response


class PresidentialResultsByCountyAndYearView(CachedHistoricalResultsView):
    office = "presidential"
    area_kwarg = "county_number"
    area_filter = "county__number"
    model = PresidentialResults
    serializer_class = PresidentialResultsSerializer
    select_related_fields = ("county", "aspirant")
    defer_fields = ("county__boundary", "county__multi_boundary")


class GovernorResultsByCountyAndYearView(CachedHistoricalResultsView):
    office = "governor"
    area_kwarg = "county_number"
    area_filter = "county__number"
    model = GovernorResults
    serializer_class = GovernorResultsSerializer
    select_related_fields = ("county", "aspirant__party", "running_mate")
    defer_fields = ("county__boundary", "county__multi_boundary")


class SenatorResultsByCountyAndYearView(CachedHistoricalResultsView):
    office = "senator"
    area_kwarg = "county_number"
    area_filter = "county__number"
    model = SenatorResults
    serializer_class = SenatorResultsSerializer
    select_related_fields = ("county", "aspirant__party")
    defer_fields = ("county__boundary", "county__multi_boundary")


class WomenRepResultsByCountyAndYearView(CachedHistoricalResultsView):
    office = "women-rep"
    area_kwarg = "county_number"
    area_filter = "county__number"
    model = WomenRepResults
    serializer_class = WomenRepResultsSerializer
    select_related_fields = ("county", "aspirant__party")
    defer_fields = ("county__boundary", "county__multi_boundary")


class MPResultsByConstituencyAndYearView(CachedHistoricalResultsView):
    office = "mp"
    area_kwarg = "constituency_number"
    area_filter = "constituency__number"
    model = MPResults
    serializer_class = MPResultsSerializer
    select_related_fields = ("constituency", "aspirant__party")
    defer_fields = ("constituency__boundary",)


class MCAResultsByWardAndYearView(CachedHistoricalResultsView):
    office = "mca"
    area_kwarg = "ward_number"
    area_filter = "ward__number"
    model = MCAResults
    serializer_class = MCAResultsSerializer
    select_related_fields = ("ward", "aspirant__party")
    defer_fields = ("ward__boundary",)
