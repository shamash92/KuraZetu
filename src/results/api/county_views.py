from django.core.cache import cache

from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import WEB_AND_NATIVE_AUTHENTICATION
from results.races import race_from
from results.tally import aggregate_race_tally
from stations.models import Constituency, PollingCenter, Ward


class CountyTotalResultsAPIView(APIView):
    """
    Totals for one race, counted across the signed-in user's county,
    constituency or ward depending on the level.
    """

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def get(self, request, level):
        level = self.kwargs.get("level")

        race = race_from(level)
        if race is None:
            return Response(
                {"error": "Unknown level"}, status=status.HTTP_400_BAD_REQUEST
            )

        results_model, candidate_field = race.results_model, race.candidate_field
        # A national race is counted across the user's county here.
        scope = "county" if race.scope == "national" else race.scope

        user = request.user
        if user.polling_center_id is None:
            raise PermissionDenied("Register a polling centre to see area results.")
        center = None
        if (
            user._meta.get_field("polling_center").is_cached(user)
            and user.polling_center is not None
            and PollingCenter.ward.is_cached(user.polling_center)
            and Ward.constituency.is_cached(user.polling_center.ward)
            and Constituency.county.is_cached(user.polling_center.ward.constituency)
        ):
            center = user.polling_center
        else:
            center = (
                PollingCenter.objects.select_related("ward__constituency__county")
                .filter(pk=user.polling_center_id)
                .first()
            )
        if center is None:
            raise PermissionDenied("Register a polling centre to see area results.")
        user_ward = center.ward
        user_constituency = user_ward.constituency
        user_county = user_constituency.county

        county_code = user_county.number

        cache_key = f"county_{county_code}_{race.key}_candidate_results"

        candidate_results = cache.get(cache_key)

        if candidate_results is None:
            if scope == "ward":
                station_filter = {"polling_center__ward": user_ward}
                results_filter = {"polling_station__polling_center__ward": user_ward}
            elif scope == "constituency":
                station_filter = {
                    "polling_center__ward__constituency": user_constituency
                }
                results_filter = {
                    "polling_station__polling_center__ward__constituency": (
                        user_constituency
                    )
                }
            else:
                station_filter = {
                    "polling_center__ward__constituency__county": user_county
                }
                results_filter = {
                    "polling_station__polling_center__ward__constituency__county": (
                        user_county
                    )
                }

            tallies, county_polling_stations_count = aggregate_race_tally(
                results_model,
                candidate_field,
                station_filter=station_filter,
                results_filter=results_filter,
            )
            candidate_results = [
                {
                    "fullName": tally.name,
                    "party": tally.party,
                    "party_color": tally.party_color,
                    "totalVotes": tally.votes,
                    "countedStreams": tally.counted_streams,
                    "county_polling_stations_count": county_polling_stations_count,
                    "percentage": tally.percentage,
                }
                for tally in tallies
            ]

            cache.set(
                cache_key,
                candidate_results,
                timeout=3,
            )

        return Response(
            {
                "results": candidate_results,
            },
            status=status.HTTP_200_OK,
        )
