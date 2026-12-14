from django.core.cache import cache

from rest_framework import status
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
    PollingStationPresidentialExtras,
    PollingStationPresidentialResults,
    ResultState,
)
from results.races import candidates_for, race_from, station_results_cache_key
from stations.models import PollingCenter, PollingStation


class OwnPollingCenterView(APIView):
    """Results for one polling centre, open only to people registered there."""

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]
    race_key = None
    serializer_class = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        user = request.user
        if user.polling_center_id is None:
            raise PermissionDenied(
                "You can view results only for your own polling centre."
            )
        home = (
            user.polling_center
            if user._meta.get_field("polling_center").is_cached(user)
            and user.polling_center is not None
            and PollingCenter.ward.is_cached(user.polling_center)
            else PollingCenter.objects.select_related("ward")
            .filter(pk=user.polling_center_id)
            .first()
        )
        if (
            home is None
            or home.code != kwargs["polling_center_code"]
            or home.ward.number != kwargs["ward_number"]
        ):
            raise PermissionDenied(
                "You can view results only for your own polling centre."
            )
        self.polling_center = home

    def get(self, request, ward_number, polling_center_code):
        race = race_from(self.race_key)
        polling_center = self.polling_center
        streams = PollingStation.objects.filter(polling_center=polling_center).count()
        results = race.results_model.objects.filter(
            polling_station__polling_center=polling_center
        ).select_related("polling_station", f"{race.candidate_field}__party")
        serializer = self.serializer_class(results, many=True)
        return Response(
            {"data": serializer.data, "streams": streams},
            status=status.HTTP_200_OK,
        )


class PollingCenterPresidentialResultsAPIView(OwnPollingCenterView):
    """API view to retrieve presidential results for a polling center."""

    race_key = "president"
    serializer_class = PollingStationPresidentialResultsSerializer


class PollingCenterGovernorResultsAPIView(OwnPollingCenterView):
    race_key = "governor"
    serializer_class = PollingStationGovernorResultsSerializer


class PollingCenterSenatorResultsAPIView(OwnPollingCenterView):
    race_key = "senator"
    serializer_class = PollingStationSenatorResultsSerializer


class PollingCenterWomenRepResultsAPIView(OwnPollingCenterView):
    race_key = "women_rep"
    serializer_class = PollingStationWomenRepResultsSerializer


class PollingCenterMpResultsAPIView(OwnPollingCenterView):
    race_key = "mp"
    serializer_class = PollingStationMpResultsSerializer


class PollingCenterMCAResultsAPIView(OwnPollingCenterView):
    race_key = "mca"
    serializer_class = PollingStationMCAResultsSerializer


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
            polling_station = PollingStation.objects.select_related(
                "polling_center__ward__constituency__county"
            ).get(code=polling_station_code)
        except PollingStation.DoesNotExist:
            return Response(
                {"error": "Polling station not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        results_qs = (
            model.objects.filter(polling_station=polling_station)
            .select_related("polling_station", f"{candidate_field}__party")
            .order_by("votes")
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
                polling_station_extras = (
                    PollingStationPresidentialExtras.objects.select_related(
                        "polling_station"
                    ).get(polling_station=polling_station)
                )
                extra_data = PollingStationPresidentialExtrasSerializer(
                    polling_station_extras, context={"request": request}
                ).data
            except PollingStationPresidentialExtras.DoesNotExist:
                extra_data = None

        latest = confirmation.current(polling_station, race.key)
        confirmed = confirmation.confirmed_tallies(latest)
        tagged_uploads = list(
            agents.tagged_uploads(polling_station, race.key, confirmed)
        )
        candidate_ids = {
            int(candidate_id) for tally in confirmed for candidate_id in tally["votes"]
        }
        candidate_ids.update(
            int(candidate_id)
            for upload in tagged_uploads
            for candidate_id in upload.votes
        )
        aspirants_by_id = (
            Aspirant.objects.filter(pk__in=candidate_ids, level=race.key)
            .select_related("party")
            .in_bulk()
            if candidate_ids
            else {}
        )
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
                self.tally(request, race, polling_station, tally, aspirants_by_id)
                for tally in confirmed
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
                        aspirants_by_id,
                    ),
                    "supports": agents.TAG,
                }
                for upload in tagged_uploads
            ],
            "status": status.HTTP_200_OK,
        }
        cache.set(cache_key, payload, timeout=self.CACHE_TIMEOUT)

        return Response(payload)

    def tally(self, request, race, station, tally, aspirants_by_id):
        rows = []
        for candidate, votes in tally["votes"].items():
            aspirant = aspirants_by_id.get(int(candidate))
            if aspirant is None:
                continue
            rows.append(
                race.results_model(
                    polling_station=station,
                    votes=votes,
                    **{race.candidate_field: aspirant},
                )
            )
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
            polling_station = PollingStation.objects.select_related(
                "polling_center__ward__constituency__county"
            ).get(code=polling_station_code)
        except PollingStation.DoesNotExist:
            return Response(
                {"error": "Polling station not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        pres_results_qs = (
            PollingStationPresidentialResults.objects.filter(
                polling_station=polling_station
            )
            .select_related("polling_station", "presidential_candidate__party")
            .order_by("votes")
        )

        serializer = PollingStationPresidentialResultsSerializer(
            pres_results_qs, many=True
        )

        try:
            polling_station_extras = (
                PollingStationPresidentialExtras.objects.select_related(
                    "polling_station"
                ).get(polling_station=polling_station)
            )
        except PollingStationPresidentialExtras.DoesNotExist:
            polling_station_extras = None

        extra_data = (
            PollingStationPresidentialExtrasSerializer(
                polling_station_extras, context={"request": request}
            ).data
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
            polling_station = PollingStation.objects.select_related(
                "polling_center__ward__constituency__county"
            ).get(code=polling_station_code)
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
