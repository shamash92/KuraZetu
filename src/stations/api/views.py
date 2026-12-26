import hashlib
import math
import random

from django.contrib.gis.db import models as gis_models
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point, Polygon
from django.core.cache import cache
from django.db import transaction
from django.db.models import Case, Count, F, Func, Max, Min, Q, Value, When
from django.http import HttpResponse, HttpResponseNotModified
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from accounts.authentication import WEB_AND_NATIVE_AUTHENTICATION
from results.location import phone_check
from stations.api.serializers import (
    CommunityNotesPollingCenterSerializer,
    ConstituencySerializer,
    CountySerializer,
    PartiallyVerifiedPollingCenterBoundarySerializer,
    PollingCenterBoundarySerializer,
    PollingCenterSerializer,
    PollingStationInfoSerializer,
    PollingStationSerializer,
    WardSerializer,
)
from stations.models import (
    Constituency,
    County,
    PollingCenter,
    PollingCenterVerification,
    PollingStation,
    Ward,
)
from stations.verification import recompute_consensus

BOUNDARY_CACHE_TTL = 60 * 60 * 24
POLLING_CENTER_LIST_CACHE_TTL = 60 * 5


class SimplifyPreserveTopology(Func):
    function = "ST_SimplifyPreserveTopology"
    output_field = gis_models.PolygonField()


class CachedBoundaryListAPIView(ListAPIView):
    """Serve an unpaginated GeoJSON FeatureCollection with server cache and ETag."""

    pagination_class = None
    cache_prefix = ""
    cache_ttl = BOUNDARY_CACHE_TTL
    cache_control = "public, max-age=86400, stale-while-revalidate=604800"

    def _cache_key(self):
        parts = [f"{k}={self.kwargs[k]}" for k in sorted(self.kwargs)]
        suffix = ":".join(parts) if parts else "all"
        return f"stations:geojson:{self.cache_prefix}:{suffix}"

    def get(self, request, *args, **kwargs):
        cache_key = self._cache_key()
        cached = cache.get(cache_key)
        if cached is None:
            serializer = self.get_serializer(self.get_queryset(), many=True)
            payload_bytes = JSONRenderer().render(serializer.data)
            etag = f'"{hashlib.sha256(payload_bytes).hexdigest()[:16]}"'
            cache.set(cache_key, (payload_bytes, etag), timeout=self.cache_ttl)
        else:
            payload_bytes, etag = cached

        if request.META.get("HTTP_IF_NONE_MATCH") == etag:
            response = HttpResponseNotModified()
            response["ETag"] = etag
            response["Cache-Control"] = self.cache_control
            return response

        response = HttpResponse(payload_bytes, content_type="application/json")
        response["ETag"] = etag
        response["Cache-Control"] = self.cache_control
        return response


class CountiesBoundariesListAPIView(CachedBoundaryListAPIView):
    """
    List all County Boundaries
    """

    cache_prefix = "counties"
    queryset = County.objects.all()
    serializer_class = CountySerializer

    def get_queryset(self):
        return (
            County.objects.all()
            .defer("boundary")
            .annotate(
                boundary_simplified=SimplifyPreserveTopology("boundary", Value(0.005))
            )
            .order_by("name")
        )


class ConstituenciesBoundariesListAPIView(CachedBoundaryListAPIView):
    """
    List all Constituencies Boundaries
    """

    cache_prefix = "constituencies"
    queryset = Constituency.objects.all()
    serializer_class = ConstituencySerializer

    def get_queryset(self, *args, **kwargs):
        county_number = self.kwargs.get("county_number")
        return (
            Constituency.objects.filter(county__number=int(county_number))
            .defer("boundary")
            .annotate(
                boundary_simplified=SimplifyPreserveTopology("boundary", Value(0.001))
            )
            .order_by("name")
        )


class WardBoundariesListAPIView(CachedBoundaryListAPIView):
    """
    List all Ward Boundaries
    """

    cache_prefix = "wards"
    queryset = Ward.objects.all()
    serializer_class = WardSerializer

    def get_queryset(self, *args, **kwargs):
        constituency_number = self.kwargs.get("constituency_number")
        return (
            Ward.objects.filter(constituency__number=constituency_number)
            .defer("boundary")
            .annotate(
                boundary_simplified=SimplifyPreserveTopology("boundary", Value(0.0005))
            )
            .order_by("name")
        )


class WardPollingCenterListAPIView(CachedBoundaryListAPIView):
    """
    List all Ward Polling Centers
    """

    cache_prefix = "ward_centers"
    cache_ttl = POLLING_CENTER_LIST_CACHE_TTL
    cache_control = "public, max-age=300, stale-while-revalidate=600"
    queryset = PollingCenter.objects.all()
    serializer_class = PollingCenterSerializer

    def get_queryset(self, *args, **kwargs):
        ward_number = self.kwargs.get("ward_number")
        return PollingCenter.objects.filter(ward__number=ward_number).order_by("name")


MAX_PROXIMITY_METERS = 20_000
MAX_PROXIMITY_RESULTS = 200


class ProximityAnonThrottle(AnonRateThrottle):
    rate = "60/minute"


class WardPollingCenterFromLocationListAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ProximityAnonThrottle]

    queryset = PollingCenter.objects.all()
    serializer_class = PollingCenterSerializer

    def post(self, *args, **kwargs):
        data = self.request.data

        distance = kwargs.get("distance_meters", 5000)
        if distance <= 0:
            return Response(
                {"error": "Distance must be greater than zero."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        distance = min(distance, MAX_PROXIMITY_METERS)
        distance_km = distance / 1000

        latitude = data.get("latitude")
        longitude = data.get("longitude")

        if latitude is None or longitude is None:
            return Response(
                {"error": "Latitude and Longitude are required."},
                status=status.HTTP_200_OK,
            )

        try:
            latitude = float(latitude)
            longitude = float(longitude)
        except (TypeError, ValueError):
            return Response(
                {"error": "Latitude and Longitude must be valid numbers."},
                status=status.HTTP_200_OK,
            )

        if (
            not math.isfinite(latitude)
            or not math.isfinite(longitude)
            or not (-90.0 <= latitude <= 90.0)
            or not (-180.0 <= longitude <= 180.0)
        ):
            return Response(
                {"error": "Latitude and Longitude must be valid coordinates."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_location = Point(longitude, latitude, srid=4326)
        # Bounding-box prefilter invokes the PostGIS GiST index before
        # ST_DistanceSphere checks exact metres on the reduced candidate set.
        dlat = (distance / 111_000.0) * 1.05
        dlon = dlat / max(math.cos(math.radians(latitude)), 0.01)
        bbox = Polygon.from_bbox(
            (longitude - dlon, latitude - dlat, longitude + dlon, latitude + dlat)
        )
        bbox.srid = 4326

        qs = (
            PollingCenter.objects.filter(
                pin_location__bboverlaps=bbox,
                pin_location__distance_lte=(user_location, distance),
            )
            .annotate(distance_from_user=Distance("pin_location", user_location))
            .order_by("distance_from_user", "name")[:MAX_PROXIMITY_RESULTS]
        )

        centers = list(qs)
        if not centers:
            return Response(
                {"error": f"No polling centers found within {distance_km} km."},
                status=status.HTTP_200_OK,
            )
        serializer = PollingCenterSerializer(centers, many=True)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


def _round_payload(polling_center, user):
    """A pinverify round: the center and its suggestions.

    When ``user`` has already verified the center, the round also carries
    their own verification, flagged under ``error``.
    """
    verified_by_qs = PollingCenterVerification.objects.filter(
        polling_center=polling_center,
    ).select_related("polling_center", "verified_by")
    user_verification = verified_by_qs.filter(verified_by=user).first()

    suggestions_qs = verified_by_qs.filter(is_upvote=False)

    if user_verification is not None:
        # Others' suggestions still come back, so the volunteer sees their
        # own pin among everyone else's.
        return {
            "error": "You have already verified this polling center",
            "data": PollingCenterBoundarySerializer(polling_center).data,
            "user_verification": PartiallyVerifiedPollingCenterBoundarySerializer(
                user_verification
            ).data,
            "partially_verified": PartiallyVerifiedPollingCenterBoundarySerializer(
                suggestions_qs.exclude(verified_by=user), many=True
            ).data,
        }

    return {
        "data": PollingCenterBoundarySerializer(polling_center).data,
        "partially_verified": PartiallyVerifiedPollingCenterBoundarySerializer(
            suggestions_qs, many=True
        ).data,
    }


def _pick_random_unverified_center(qs):
    """Pick a random unverified pinned centre without ORDER BY RANDOM()."""
    filtered = qs.filter(is_verified=False, pin_location__isnull=False)
    bounds = filtered.aggregate(min_id=Min("id"), max_id=Max("id"))
    min_id, max_id = bounds["min_id"], bounds["max_id"]
    if min_id is None or max_id is None:
        return None
    target_id = random.randint(min_id, max_id)
    ordered = filtered.select_related("ward__constituency__county").order_by("id")
    chosen = ordered.filter(id__gte=target_id).first()
    if chosen is None:
        chosen = ordered.first()
    return chosen


class RandomUnverifiedPollingCenterAPIView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [AllowAny]

    serializer_class = PollingCenterSerializer

    def get(self, request, *args, **kwargs):
        user = self.request.user
        admin_level = kwargs.get("admin_level")

        total_stations_count = 0
        verified_stations_count = 0

        if user.is_authenticated:
            user_center = None
            if admin_level in LEVEL_LOOKUPS and user.polling_center_id is not None:
                user_center = (
                    PollingCenter.objects.select_related("ward__constituency__county")
                    .filter(pk=user.polling_center_id)
                    .first()
                )

            if admin_level in LEVEL_LOOKUPS and user_center is not None:
                lookup, area_of = LEVEL_LOOKUPS[admin_level]
                area = area_of(user_center)
                scoped_centers = PollingCenter.objects.filter(**{lookup: area})
                total_stations_count = scoped_centers.count()
                verified_stations_count = PollingCenterVerification.objects.filter(
                    **{f"polling_center__{lookup}": area},
                    verified_by=user,
                ).count()
                random_unverified_polling_center = _pick_random_unverified_center(
                    scoped_centers
                )
            else:
                random_unverified_polling_center = _pick_random_unverified_center(
                    PollingCenter.objects.all()
                )

            if random_unverified_polling_center is None:
                return Response(
                    {
                        "data": None,
                        "partially_verified": {
                            "type": "FeatureCollection",
                            "features": [],
                        },
                        "total_stations_count": total_stations_count,
                        "verified_stations_count": verified_stations_count,
                    },
                    status=status.HTTP_200_OK,
                )

            return Response(
                {
                    **_round_payload(random_unverified_polling_center, user),
                    "total_stations_count": total_stations_count,
                    "verified_stations_count": verified_stations_count,
                },
                status=status.HTTP_200_OK,
            )
        else:
            random_unverified_polling_center = _pick_random_unverified_center(
                PollingCenter.objects.all()
            )
            boundary_data = (
                PollingCenterBoundarySerializer(random_unverified_polling_center).data
                if random_unverified_polling_center is not None
                else None
            )

            return Response(
                {
                    "data": boundary_data,
                },
                status=status.HTTP_200_OK,
            )


# Admin level -> lookup from a PollingCenter to the user's matching area.
LEVEL_LOOKUPS = {
    "ward": ("ward", lambda center: center.ward),
    "constituency": (
        "ward__constituency",
        lambda center: center.ward.constituency,
    ),
    "county": (
        "ward__constituency__county",
        lambda center: center.ward.constituency.county,
    ),
}


class LevelPollingCentersAPIView(APIView):
    """Every center in the caller's ward, constituency or county, in play order.

    The caller's own center comes first, then unverified centers that already
    have a pin (the easy rounds), then unlocated ones with no pin, then
    verified ones, each by ward and station code. The client walks this list
    so a round never repeats a center.
    """

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def get(self, request, admin_level):
        if admin_level not in LEVEL_LOOKUPS:
            return Response(
                {"error": "Level must be ward, constituency or county."},
                status=status.HTTP_404_NOT_FOUND,
            )
        own_center = request.user.polling_center
        if own_center is None:
            return Response(
                {"error": "Set your polling center to play by level."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        lookup, area_of = LEVEL_LOOKUPS[admin_level]
        area = area_of(own_center)

        centers = (
            PollingCenter.objects.filter(**{lookup: area})
            .annotate(
                suggestion_count=Count(
                    "verifications",
                    filter=Q(
                        verifications__is_upvote=False,
                        verifications__pin_location__isnull=False,
                    ),
                )
            )
            .order_by(
                Case(
                    When(id=own_center.id, then=0),
                    When(is_verified=True, then=3),
                    When(pin_location__isnull=True, then=2),
                    default=1,
                ),
                "ward__number",
                "code",
                "id",
            )
            .values("id", "name", "code", "is_verified", "suggestion_count")
        )

        return Response(
            {
                "results": list(centers),
                "total_stations_count": len(centers),
                "verified_stations_count": PollingCenterVerification.objects.filter(
                    **{f"polling_center__{lookup}": area},
                    verified_by=request.user,
                ).count(),
            },
            status=status.HTTP_200_OK,
        )


class PollingCenterRoundAPIView(APIView):
    """One center as a pinverify round, with every suggestion made for it."""

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        polling_center = get_object_or_404(
            PollingCenter.objects.select_related("ward__constituency__county"),
            pk=pk,
        )
        return Response(
            _round_payload(polling_center, request.user),
            status=status.HTTP_200_OK,
        )


class VerificationPollingCenterAPIView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [AllowAny]

    queryset = PollingCenter.objects.all()
    serializer_class = PollingCenterSerializer

    def post(self, *args, **kwargs):
        data = self.request.data

        user = self.request.user

        latitude = data.get("latitude")
        longitude = data.get("longitude")
        pollingCenterDBId = data.get("pollingCenterDBId")
        isUpvote = data.get("isUpvote", False)

        if latitude is None or longitude is None or pollingCenterDBId is None:
            return Response(
                {"error": "Latitude, Longitude and Polling Center ID are required."},
                status=status.HTTP_200_OK,
            )

        try:
            polling_center = PollingCenter.objects.select_related("ward").get(
                pk=pollingCenterDBId
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling Center does not exist."},
                status=status.HTTP_200_OK,
            )

        if isUpvote is True:
            # A school just over the ward line can still be right, so a signed-in
            # volunteer may confirm it; the vote is flagged for staff review.
            ward = polling_center.ward
            pin_outside_ward = bool(
                polling_center.pin_location
                and ward
                and ward.boundary
                and not ward.boundary.contains(polling_center.pin_location)
            )
            if pin_outside_ward and not user.is_authenticated:
                return Response(
                    {"error": "Sign in to confirm a pin outside its ward."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if (
                user.is_authenticated
                and PollingCenterVerification.objects.filter(
                    polling_center=polling_center,
                    verified_by=user,
                ).exists()
            ):
                return Response(
                    {"error": "You have already verified this polling center"},
                    status=status.HTTP_200_OK,
                )

            with transaction.atomic():
                PollingCenter.objects.filter(pk=polling_center.pk).update(
                    location_upvotes=F("location_upvotes") + 1
                )
                if user.is_authenticated:
                    PollingCenterVerification.objects.create(
                        polling_center=polling_center,
                        pin_location=polling_center.pin_location,
                        verified_by=user,
                        is_upvote=True,
                        is_outside_ward_boundary=pin_outside_ward,
                    )
                polling_center.refresh_from_db(fields=["location_upvotes"])

            return Response(
                {
                    "message": "Polling Center location upvoted successfully",
                    "location_upvotes": polling_center.location_upvotes,
                },
                status=status.HTTP_200_OK,
            )

        try:
            latitude = float(latitude)
            longitude = float(longitude)
        except (TypeError, ValueError):
            return Response(
                {"error": "Latitude and Longitude must be valid numbers."},
                status=status.HTTP_200_OK,
            )

        suggested_location = Point(
            float(longitude), float(latitude)
        )  # Note: (x, y) = (lon, lat)

        # Ward guard: a suggestion is only valid inside the center's own ward.
        ward = polling_center.ward
        if ward and ward.boundary and not ward.boundary.contains(suggested_location):
            return Response(
                {"error": f"Pin is outside {ward.name} ward."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            x = PollingCenterVerification.objects.create(
                polling_center=polling_center,
                pin_location=suggested_location,
                verified_by=user if user.is_authenticated else None,
            )
        except Exception:
            return Response(
                {"error": "Suggested pin could not be saved."},
                status=status.HTTP_200_OK,
            )

        consensus = recompute_consensus(polling_center)

        return Response(
            {"message": "Suggested pin saved successfully", "consensus": consensus},
            status=status.HTTP_200_OK,
        )


class AIPollingCenterVerificationAPIView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        data = request.data
        school_name = data.get("school_name")
        ward_name = data.get("ward_name")
        latitude = data.get("latitude")
        longitude = data.get("longitude")
        ai_model = data.get("ai_model", "unknown-ai-model")
        nominatim = bool(data.get("nominatim", False))

        if not school_name or not ward_name or latitude is None or longitude is None:
            return Response(
                {
                    "error": "school_name, ward_name, latitude, and longitude are required fields."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            latitude = float(latitude)
            longitude = float(longitude)
        except (TypeError, ValueError):
            return Response(
                {"error": "latitude and longitude must be valid float numbers."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            ward = Ward.objects.get(name__iexact=ward_name)
        except Ward.DoesNotExist:
            ward = Ward.objects.filter(name__icontains=ward_name).first()
            if not ward:
                return Response(
                    {"error": f"Ward '{ward_name}' not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        try:
            polling_center = PollingCenter.objects.get(
                ward=ward, name__iexact=school_name
            )
        except PollingCenter.DoesNotExist:
            polling_center = PollingCenter.objects.filter(
                ward=ward, name__icontains=school_name
            ).first()
            if not polling_center:
                available_centers = PollingCenter.objects.filter(ward=ward).values_list(
                    "name", flat=True
                )
                return Response(
                    {
                        "error": f"Polling Center (School) '{school_name}' not found in Ward '{ward.name}'.",
                        "available_centers_in_ward": list(available_centers),
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

        suggested_location = Point(longitude, latitude)  # Point expects (lon, lat)

        # Ward guard: AI suggestions are subject to the same in-ward rule.
        if ward.boundary and not ward.boundary.contains(suggested_location):
            return Response(
                {"error": f"Pin is outside {ward.name} ward."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            verification = PollingCenterVerification.objects.create(
                polling_center=polling_center,
                pin_location=suggested_location,
                ai_suggestion=True,
                ai_model=ai_model,
                nominatim=nominatim,
                comments=f"AI Suggestion using {ai_model} (Nominatim: {nominatim})",
                verified_by=(
                    request.user
                    if request.user and request.user.is_authenticated
                    else None
                ),
            )

            consensus = recompute_consensus(polling_center)

            return Response(
                {
                    "message": "AI suggested location saved successfully.",
                    "polling_center": polling_center.name,
                    "ward": ward.name,
                    "verification_id": verification.id,
                    "consensus": consensus,
                },
                status=status.HTTP_201_CREATED,
            )
        except Exception as e:
            return Response(
                {"error": f"Could not save AI suggestion: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PartiallyVerifiedPollingCenterAPIView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [AllowAny]

    queryset = PollingCenter.objects.all()
    serializer_class = PollingCenterSerializer

    def post(self, *args, **kwargs):
        data = self.request.data

        user = self.request.user

        pollingCenterDBId = data.get("pollingCenterDBId")

        if pollingCenterDBId is None:
            return Response(
                {"error": "Polling Center ID is required."},
                status=status.HTTP_200_OK,
            )

        if not user.is_authenticated:
            polling_center = (
                PollingCenterVerification.objects.filter(
                    polling_center__pk=pollingCenterDBId,
                )
                .select_related("polling_center", "verified_by")
                .last()
            )
        else:
            try:
                polling_center = PollingCenterVerification.objects.select_related(
                    "polling_center", "verified_by"
                ).get(
                    polling_center__pk=pollingCenterDBId,
                    verified_by=user,
                )
            except PollingCenterVerification.DoesNotExist:
                return Response(
                    {"error": "Polling Center Verification does not exist."},
                    status=status.HTTP_200_OK,
                )

        data = PartiallyVerifiedPollingCenterBoundarySerializer(polling_center).data

        return Response(
            {"data": data},
            status=status.HTTP_200_OK,
        )


class CommunityNotesPollingCenterDetailsAPIView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    queryset = PollingCenter.objects.all()
    serializer_class = CommunityNotesPollingCenterSerializer

    def get(self, *args, **kwargs):
        user = self.request.user
        if user.polling_center_id is None:
            return Response(
                {"error": "Polling Center does not exist."},
                status=status.HTTP_200_OK,
            )

        try:
            polling_center = PollingCenter.objects.select_related(
                "ward__constituency__county"
            ).get(pk=user.polling_center_id)
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling Center does not exist."},
                status=status.HTTP_200_OK,
            )

        stations_qs = PollingStation.objects.filter(
            polling_center=polling_center,
        )

        data = CommunityNotesPollingCenterSerializer(polling_center).data
        stations = PollingStationSerializer(stations_qs, many=True).data

        return Response(
            {
                "data": data,
                "stations": stations,
            },
            status=status.HTTP_200_OK,
        )


class PollingStationInfoAPIView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    queryset = PollingStation.objects.all()
    serializer_class = PollingStationSerializer

    def get(self, *args, **kwargs):
        polling_station_code = self.kwargs.get("polling_station_code")

        try:
            polling_station = PollingStation.objects.select_related(
                "polling_center__ward__constituency__county"
            ).get(code=polling_station_code)
        except PollingStation.DoesNotExist:
            return Response(
                {"error": "Polling Station does not exist."},
                status=status.HTTP_200_OK,
            )

        data = PollingStationInfoSerializer(polling_station).data
        data["location_check"] = phone_check(polling_station, self.request.user)

        return Response(
            data,
            status=status.HTTP_200_OK,
        )


class GeocodeAPIView(APIView):
    """Location search, biased to a ward. Provider-switchable: Google Places
    when ``GOOGLE_MAPS_API_KEY`` is set, Nominatim (free) otherwise."""

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        from django.conf import settings
        from django.core.cache import cache

        import requests

        query = (request.query_params.get("q") or "").strip()
        ward_number = request.query_params.get("ward_number")

        if len(query) < 3:
            return Response({"provider": None, "results": []})

        # Ward bbox for biasing: (lon_min, lat_min, lon_max, lat_max).
        bbox = None
        if ward_number:
            ward = Ward.objects.filter(number=ward_number).first()
            if ward and ward.boundary:
                bbox = ward.boundary.extent

        use_google = bool(settings.GOOGLE_MAPS_API_KEY)
        provider = "google" if use_google else "nominatim"

        cache_key = f"geocode:{provider}:{ward_number}:{query.lower()}"
        cached = cache.get(cache_key)
        if cached is not None:
            return Response({"provider": provider, "results": cached})

        results = []
        try:
            if use_google:
                params = {
                    "query": f"{query} Kenya",
                    "key": settings.GOOGLE_MAPS_API_KEY,
                }
                if bbox:
                    params["locationbias"] = (
                        f"rectangle:{bbox[1]},{bbox[0]}|{bbox[3]},{bbox[2]}"
                    )
                resp = requests.get(
                    "https://maps.googleapis.com/maps/api/place/textsearch/json",
                    params=params,
                    timeout=6,
                )
                for r in resp.json().get("results", [])[:6]:
                    loc = r.get("geometry", {}).get("location", {})
                    results.append(
                        {
                            "name": r.get("name"),
                            "lat": loc.get("lat"),
                            "lng": loc.get("lng"),
                            "type": (r.get("types") or ["place"])[0],
                        }
                    )
            else:
                params = {
                    "q": query,
                    "format": "json",
                    "limit": 6,
                    "countrycodes": "ke",
                }
                if bbox:
                    params["viewbox"] = f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}"
                    params["bounded"] = 1
                resp = requests.get(
                    "https://nominatim.openstreetmap.org/search",
                    params=params,
                    headers={"User-Agent": settings.NOMINATIM_USER_AGENT},
                    timeout=6,
                )
                for r in resp.json()[:6]:
                    results.append(
                        {
                            "name": r.get("display_name", "").split(",")[0],
                            "lat": float(r["lat"]),
                            "lng": float(r["lon"]),
                            "type": r.get("type", "place"),
                        }
                    )
        except (requests.RequestException, ValueError, KeyError):
            return Response(
                {"provider": provider, "results": [], "error": "Search unavailable."},
                status=status.HTTP_200_OK,
            )

        cache.set(cache_key, results, 60 * 60)
        return Response({"provider": provider, "results": results})
