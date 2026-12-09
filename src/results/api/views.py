from django.core.cache import cache
from django.db.models import Sum
from django.shortcuts import render

from rest_framework import status
from rest_framework.decorators import permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import WEB_AND_NATIVE_AUTHENTICATION
from results import agents, confirmation
from results.api.serializers import (
    AspirantSerializer,
    PollingStationGovernorResultsSerializer,
    PollingStationMCAResultsSerializer,
    PollingStationMpResultsSerializer,
    PollingStationPresidentialExtrasSerializer,
    PollingStationPresidentialResultsSerializer,
    PollingStationSenatorResultsSerializer,
    PollingStationWomenRepResultsSerializer,
)
from results.models import (
    Aspirant,
    PollingStationGovernorResults,
    PollingStationMCAResults,
    PollingStationMpResults,
    PollingStationPresidentialExtras,
    PollingStationPresidentialResults,
    PollingStationSenatorResults,
    PollingStationWomenRepResults,
    ResultState,
)
from results.races import candidates_for, race_from, station_results_cache_key
from stations.models import PollingCenter, PollingStation, Ward


class OwnPollingCenterView(APIView):
    """Results for one polling centre, open only to people registered there."""

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        home = request.user.polling_center
        if (
            home is None
            or home.code != kwargs["polling_center_code"]
            or home.ward.number != kwargs["ward_number"]
        ):
            raise PermissionDenied(
                "You can view results only for your own polling centre."
            )


class PollingCenterPresidentialResultsAPIView(OwnPollingCenterView):
    """
    API view to retrieve presidential results for a polling center.
    """

    def get(self, request, ward_number, polling_center_code):
        """
        Retrieve presidential results for a specific polling center.
        """

        try:
            ward = Ward.objects.get(number=ward_number)
        except Ward.DoesNotExist:
            return Response(
                {"error": "Ward not found."},
                status=status.HTTP_200_OK,
            )
        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )
        polling_stations_qs = PollingStation.objects.filter(
            polling_center=polling_center
        )

        results = PollingStationPresidentialResults.objects.filter(
            polling_station__polling_center=polling_center
        )

        serializer = PollingStationPresidentialResultsSerializer(results, many=True)
        return Response(
            {"data": serializer.data, "streams": polling_stations_qs.count()},
            status=status.HTTP_200_OK,
        )


class PollingCenterGovernorResultsAPIView(OwnPollingCenterView):

    def get(self, request, ward_number, polling_center_code):

        try:
            ward = Ward.objects.get(number=ward_number)
        except Ward.DoesNotExist:
            return Response(
                {"error": "Ward not found."},
                status=status.HTTP_200_OK,
            )
        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        polling_stations_qs = PollingStation.objects.filter(
            polling_center=polling_center
        )

        results = PollingStationGovernorResults.objects.filter(
            polling_station__polling_center=polling_center
        )

        serializer = PollingStationGovernorResultsSerializer(results, many=True)

        return Response(
            {"data": serializer.data, "streams": polling_stations_qs.count()},
            status=status.HTTP_200_OK,
        )


class PollingCenterSenatorResultsAPIView(OwnPollingCenterView):

    def get(self, request, ward_number, polling_center_code):

        try:
            ward = Ward.objects.get(number=ward_number)
        except Ward.DoesNotExist:
            return Response(
                {"error": "Ward not found."},
                status=status.HTTP_200_OK,
            )
        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        polling_stations_qs = PollingStation.objects.filter(
            polling_center=polling_center
        )

        results = PollingStationSenatorResults.objects.filter(
            polling_station__polling_center=polling_center
        )

        serializer = PollingStationSenatorResultsSerializer(results, many=True)

        return Response(
            {"data": serializer.data, "streams": polling_stations_qs.count()},
            status=status.HTTP_200_OK,
        )


class PollingCenterWomenRepResultsAPIView(OwnPollingCenterView):

    def get(self, request, ward_number, polling_center_code):

        try:
            ward = Ward.objects.get(number=ward_number)
        except Ward.DoesNotExist:
            return Response(
                {"error": "Ward not found."},
                status=status.HTTP_200_OK,
            )
        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        polling_stations_qs = PollingStation.objects.filter(
            polling_center=polling_center
        )

        results = PollingStationWomenRepResults.objects.filter(
            polling_station__polling_center=polling_center
        )

        serializer = PollingStationWomenRepResultsSerializer(results, many=True)

        return Response(
            {"data": serializer.data, "streams": polling_stations_qs.count()},
            status=status.HTTP_200_OK,
        )


class PollingCenterMpResultsAPIView(OwnPollingCenterView):

    def get(self, request, ward_number, polling_center_code):

        try:
            ward = Ward.objects.get(number=ward_number)
        except Ward.DoesNotExist:
            return Response(
                {"error": "Ward not found."},
                status=status.HTTP_200_OK,
            )
        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        polling_stations_qs = PollingStation.objects.filter(
            polling_center=polling_center
        )

        results = PollingStationMpResults.objects.filter(
            polling_station__polling_center=polling_center
        )

        serializer = PollingStationMpResultsSerializer(results, many=True)

        return Response(
            {"data": serializer.data, "streams": polling_stations_qs.count()},
            status=status.HTTP_200_OK,
        )


class PollingCenterMCAResultsAPIView(OwnPollingCenterView):

    def get(self, request, ward_number, polling_center_code):

        try:
            ward = Ward.objects.get(number=ward_number)
        except Ward.DoesNotExist:
            return Response(
                {"error": "Ward not found."},
                status=status.HTTP_200_OK,
            )
        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        try:
            polling_center = PollingCenter.objects.get(
                code=polling_center_code, ward=ward
            )
        except PollingCenter.DoesNotExist:
            return Response(
                {"error": "Polling center not found."},
                status=status.HTTP_200_OK,
            )

        polling_stations_qs = PollingStation.objects.filter(
            polling_center=polling_center
        )

        results = PollingStationMCAResults.objects.filter(
            polling_station__polling_center=polling_center
        )

        serializer = PollingStationMCAResultsSerializer(results, many=True)

        return Response(
            {"data": serializer.data, "streams": polling_stations_qs.count()},
            status=status.HTTP_200_OK,
        )


class TotalPresResultsAPIView(APIView):

    def get(self, request):

        candidate_results = cache.get("presidential_candidate_results")

        if candidate_results is None:
            polling_stations = PollingStation.objects.all()
            nationwide_polling_stations_count = polling_stations.count()

            aspirants = Aspirant.objects.filter(level="president")

            candidate_results = []
            for aspirant in aspirants:
                total_polling_stations_with_results = (
                    PollingStationPresidentialResults.objects.filter(
                        presidential_candidate=aspirant
                    )
                )
                total_polling_stations_count = (
                    total_polling_stations_with_results.count()
                )

                if total_polling_stations_count == 0:
                    continue

                total_votes = total_polling_stations_with_results.aggregate(
                    Sum("votes")
                ).get("votes__sum", 0)

                full_name = aspirant.first_name + " " + aspirant.last_name
                candidate_results.append(
                    {
                        "name": full_name,
                        "party": aspirant.party.name,
                        "party_color": aspirant.party.party_colour_hex,
                        "votes": total_votes,
                        "total_polling_stations_with_results": total_polling_stations_count,
                        "nationwide_polling_stations_count": nationwide_polling_stations_count,
                    }
                )

            for candidate in candidate_results:
                total_votes = sum(candidate["votes"] for candidate in candidate_results)
                if total_votes > 0:
                    candidate["percentage"] = round(
                        ((candidate["votes"] / total_votes) * 100), 2
                    )

                else:
                    candidate["percentage"] = 0
            candidate_results = sorted(
                candidate_results, key=lambda x: x["votes"], reverse=True
            )
            cache.set("presidential_candidate_results", candidate_results, timeout=3)

        return Response(
            {"results": candidate_results},
            status=status.HTTP_200_OK,
        )


class PollingStationLevelResultsAPIView(APIView):
    """
    Return the tally for a single elective office (level) at a polling station.

    The level is part of the URL path (``.../results/<level>/``) so each office
    gets its own cache key. Output is normalised to a common ``candidate``/``votes``
    shape regardless of office. Presidential additionally returns ``extra_data``
    (Form 34A, rejected/disputed/valid votes); other offices have none.
    """

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    SERIALIZERS = {
        "president": PollingStationPresidentialResultsSerializer,
        "governor": PollingStationGovernorResultsSerializer,
        "senator": PollingStationSenatorResultsSerializer,
        "women_rep": PollingStationWomenRepResultsSerializer,
        "mp": PollingStationMpResultsSerializer,
        "mca": PollingStationMCAResultsSerializer,
    }

    CACHE_TIMEOUT = 60 * 5

    def get(self, request, *args, **kwargs):
        race = race_from(kwargs.get("level"))
        if race is None:
            return Response(
                {"error": "Invalid level specified."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        polling_station_code = kwargs.get("polling_station_code")

        # Per-level, per-station cache key. The level is in the URL path, so each
        # office caches independently and can be invalidated on its own.
        cache_key = station_results_cache_key(race.key, polling_station_code)
        cached_payload = cache.get(cache_key)
        if cached_payload is not None:
            return Response(cached_payload)

        model, candidate_field = race.results_model, race.candidate_field
        serializer_class = self.SERIALIZERS[race.key]

        try:
            polling_station = PollingStation.objects.get(code=polling_station_code)
        except PollingStation.DoesNotExist:
            return Response(
                {"error": "Polling station not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        results_qs = model.objects.filter(polling_station=polling_station).order_by(
            "votes"
        )
        serializer = serializer_class(
            results_qs, many=True, context={"request": request}
        )

        data = [
            {"candidate": row[candidate_field], "votes": row["votes"]}
            for row in serializer.data
        ]

        extra_data = None
        if race.key == "president":
            try:
                polling_station_extras = PollingStationPresidentialExtras.objects.get(
                    polling_station=polling_station
                )
                extra_data = PollingStationPresidentialExtrasSerializer(
                    polling_station_extras, context={"request": request}
                ).data
            except PollingStationPresidentialExtras.DoesNotExist:
                extra_data = None

        latest = confirmation.current(polling_station, race.key)
        confirmed = confirmation.confirmed_tallies(latest)
        payload = {
            "data": data,
            "extra_data": extra_data,
            # Uploaded, waiting for confirmation. Only yes or no: no numbers,
            # no photo, no count of uploads.
            "waiting": latest is not None and latest.state == ResultState.WAITING,
            "state": latest.state if latest else ResultState.NO_RESULT,
            # Every confirmed tally, side by side when contested. None is
            # marked as the winner.
            "tallies": [
                self.tally(request, race, polling_station, tally) for tally in confirmed
            ],
            # An approved agent's upload is shown at once, tagged, until a
            # second reading confirms it. Named neither party nor agent.
            "tagged": [
                {
                    **self.tally(
                        request,
                        race,
                        polling_station,
                        {
                            "votes": upload.votes,
                            "rejected": upload.rejected_votes,
                            "disputed": upload.disputed_votes,
                            "supports": [
                                {"kind": confirmation.PERSON, "id": str(upload.pk)}
                            ],
                        },
                    ),
                    "supports": agents.TAG,
                }
                for upload in agents.tagged_uploads(
                    polling_station, race.key, confirmed
                )
            ],
            "status": status.HTTP_200_OK,
        }
        cache.set(cache_key, payload, timeout=self.CACHE_TIMEOUT)

        return Response(payload)

    def tally(self, request, race, station, tally):
        rows = [
            race.results_model(
                polling_station=station,
                votes=votes,
                **{race.candidate_field + "_id": int(candidate)},
            )
            for candidate, votes in tally["votes"].items()
            if Aspirant.objects.filter(pk=int(candidate), level=race.key).exists()
        ]
        rows.sort(key=lambda row: row.votes)
        serialized = self.SERIALIZERS[race.key](
            rows, many=True, context={"request": request}
        ).data
        return {
            "supports": confirmation.support_label(tally),
            "data": [
                {"candidate": row[race.candidate_field], "votes": row["votes"]}
                for row in serialized
            ],
            "rejected_votes": tally["rejected"],
            "disputed_votes": tally["disputed"],
        }


class PollingStationPresidentialResultsAPIView(APIView):

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        polling_station_code = kwargs.get("polling_station_code")

        try:
            polling_station = PollingStation.objects.get(code=polling_station_code)
        except PollingStation.DoesNotExist:
            return Response(
                {"error": "Polling station not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        pres_results_qs = PollingStationPresidentialResults.objects.filter(
            polling_station=polling_station
        ).order_by("votes")

        serializer = PollingStationPresidentialResultsSerializer(
            pres_results_qs, many=True
        )

        try:
            polling_station_extras = PollingStationPresidentialExtras.objects.get(
                polling_station=polling_station
            )
        except PollingStationPresidentialExtras.DoesNotExist:
            polling_station_extras = None

        extra_data = (
            PollingStationPresidentialExtrasSerializer(polling_station_extras).data
            if polling_station_extras
            else None
        )

        return Response(
            {
                "data": serializer.data,
                "extra_data": extra_data,
                "status": status.HTTP_200_OK,
            }
        )


class PollingStationCandidatesListAPIView(APIView):

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        polling_station_code = kwargs.get("polling_station_code")
        level = kwargs.get("level")

        try:
            polling_station = PollingStation.objects.get(code=polling_station_code)
        except PollingStation.DoesNotExist:
            return Response(
                {"error": "Polling station not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        race = race_from(level)
        if race is None:
            return Response(
                {"error": "Invalid level specified."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        aspirants = candidates_for(polling_station, race)

        aspirants = AspirantSerializer(aspirants, many=True)

        return Response(
            {
                "data": aspirants.data,
                "status": status.HTTP_200_OK,
            }
        )
