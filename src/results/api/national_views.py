from django.core.cache import cache

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from results.models import PollingStationPresidentialResults
from results.tally import aggregate_race_tally


class TotalPresResultsAPIView(APIView):

    def get(self, request):

        candidate_results = cache.get("presidential_candidate_results")

        if candidate_results is None:
            tallies, nationwide_polling_stations_count = aggregate_race_tally(
                PollingStationPresidentialResults,
                "presidential_candidate",
            )
            candidate_results = [
                {
                    "name": tally.name,
                    "party": tally.party,
                    "party_color": tally.party_color,
                    "votes": tally.votes,
                    "total_polling_stations_with_results": tally.counted_streams,
                    "nationwide_polling_stations_count": (
                        nationwide_polling_stations_count
                    ),
                    "percentage": tally.percentage,
                }
                for tally in tallies
            ]
            cache.set("presidential_candidate_results", candidate_results, timeout=3)

        return Response(
            {"results": candidate_results},
            status=status.HTTP_200_OK,
        )
