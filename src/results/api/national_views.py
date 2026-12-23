from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from results.models import PollingStationPresidentialResults
from results.races import NATIONAL_PRESIDENTIAL_CACHE_KEY
from results.tally import aggregate_race_tally, cached_tally


class TotalPresResultsAPIView(APIView):

    def get(self, request):
        def build_results():
            tallies, nationwide_polling_stations_count = aggregate_race_tally(
                PollingStationPresidentialResults,
                "presidential_candidate",
            )
            return [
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

        candidate_results = cached_tally(NATIONAL_PRESIDENTIAL_CACHE_KEY, build_results)

        return Response(
            {"results": candidate_results},
            status=status.HTTP_200_OK,
        )
