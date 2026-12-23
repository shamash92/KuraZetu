from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

import pytest
from hypothesis import given
from hypothesis import strategies as st
from rest_framework.test import APIClient

from results.models import (
    Aspirant,
    Party,
    PollingStationGovernorResults,
    PollingStationMCAResults,
    PollingStationMpResults,
    PollingStationPresidentialExtras,
    PollingStationPresidentialResults,
    PollingStationSenatorResults,
    PollingStationWomenRepResults,
    ResultState,
)
from stations.models import Constituency, County, PollingCenter, PollingStation, Ward

User = get_user_model()


pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(
        phone_number="+254700000000", password="testpassword"
    )


@pytest.fixture
def party():
    return Party.objects.create(
        name="Test Party",
        short_name="tp",
        party_colour_hex="#123456",
    )


@pytest.fixture
def aspirant(party):
    return Aspirant.objects.create(
        first_name="John",
        last_name="Doe",
        party=party,
        level="governor",
    )


@pytest.fixture
def county():
    return County.objects.create(
        name="Test County",
        number=1,
    )


@pytest.fixture
def constituency(county):
    return Constituency.objects.create(
        name="Test Constituency",
        county=county,
        number=1,
    )


@pytest.fixture
def ward(constituency):
    return Ward.objects.create(
        name="Test Ward",
        constituency=constituency,
        number=1,
    )


@pytest.fixture
def polling_center(ward):
    return PollingCenter.objects.create(
        name="Test Polling Center",
        code="099",
        ward=ward,
    )


@pytest.fixture
def polling_station(polling_center):
    return PollingStation.objects.create(
        polling_center=polling_center,
        code="989898901",
        registered_voters=1000,
    )


EXPECTED_AREA_FOR_LEVEL = {
    "president": None,
    "governor": "county",
    "senator": "county",
    "women_rep": "county",
    "mp": "constituency",
    "mca": "ward",
}


class TestAspirantValidation:
    @given(
        level=st.sampled_from(list(EXPECTED_AREA_FOR_LEVEL)),
        has_county=st.booleans(),
        has_constituency=st.booleans(),
        has_ward=st.booleans(),
    )
    def test_aspirant_clean_enforces_race_area_rules(
        self, level, has_county, has_constituency, has_ward
    ):
        county = County(id=1, name="Test County", number=1) if has_county else None
        constituency = (
            Constituency(id=1, name="Test Constituency", number=1)
            if has_constituency
            else None
        )
        ward = Ward(id=1, name="Test Ward", number=1) if has_ward else None
        aspirant = Aspirant(
            first_name="John",
            last_name="Doe",
            level=level,
            county=county,
            constituency=constituency,
            ward=ward,
        )
        required = EXPECTED_AREA_FOR_LEVEL[level]
        is_valid = (
            (has_county == (required == "county"))
            and (has_constituency == (required == "constituency"))
            and (has_ward == (required == "ward"))
        )

        if is_valid:
            aspirant.clean()
        else:
            with pytest.raises(ValidationError):
                aspirant.clean()

    def test_saving_an_aspirant_with_mismatched_area_raises(self, party, constituency):
        with pytest.raises(
            ValidationError,
            match="Governor must be associated with a county but not a constituency or ward.",
        ):
            Aspirant.objects.create(
                first_name="John",
                last_name="Doe",
                party=party,
                level="governor",
                constituency=constituency,
            )


class TestPollingStationLevelResultsAPI:

    def url(self, code, level):
        return f"/api/results/polling-station/{code}/results/{level}/"

    @pytest.fixture(autouse=True)
    def _clear_cache(self):
        # The view caches per (level, station); isolate each test.
        cache.clear()
        yield
        cache.clear()

    @pytest.fixture
    def client(self, user):
        api_client = APIClient()
        api_client.force_authenticate(user=user)
        return api_client

    def test_requires_authentication(self, polling_station):
        response = APIClient().get(self.url(polling_station.code, "governor"))
        assert response.status_code == 401

    def test_returns_normalised_governor_results(
        self, client, party, county, polling_station
    ):
        leader = Aspirant.objects.create(
            first_name="Ann",
            last_name="Leader",
            party=party,
            level="governor",
            county=county,
        )
        runner_up = Aspirant.objects.create(
            first_name="Bob",
            last_name="Runner",
            party=party,
            level="governor",
            county=county,
        )
        PollingStationGovernorResults.objects.create(
            polling_station=polling_station, governor_candidate=leader, votes=300
        )
        PollingStationGovernorResults.objects.create(
            polling_station=polling_station, governor_candidate=runner_up, votes=120
        )

        response = client.get(self.url(polling_station.code, "governor"))

        assert response.status_code == 200
        data = response.data["data"]
        assert len(data) == 2
        # Normalised to a common "candidate" key regardless of office.
        assert set(data[0].keys()) == {"candidate", "votes"}
        assert data[0]["candidate"]["first_name"] in {"Ann", "Bob"}
        # Non-presidential offices carry no extra_data.
        assert response.data["extra_data"] is None

    def test_president_includes_extra_data(self, client, party, polling_station):
        candidate = Aspirant.objects.create(
            first_name="Prez",
            last_name="Idential",
            party=party,
            level="president",
        )
        PollingStationPresidentialResults.objects.create(
            polling_station=polling_station,
            presidential_candidate=candidate,
            votes=200,
        )
        PollingStationPresidentialExtras.objects.create(
            polling_station=polling_station,
            rejected_votes=2,
            disputed_votes=1,
            valid_votes_cast=200,
        )

        response = client.get(self.url(polling_station.code, "president"))

        assert response.status_code == 200
        assert len(response.data["data"]) == 1
        assert response.data["extra_data"] is not None
        assert response.data["extra_data"]["rejected_votes"] == 2
        assert response.data["extra_data"]["valid_votes_cast"] == 200

    def test_woman_rep_alias_is_accepted(self, client, party, county, polling_station):
        candidate = Aspirant.objects.create(
            first_name="Wanjiku",
            last_name="Rep",
            party=party,
            level="women_rep",
            county=county,
        )
        PollingStationWomenRepResults.objects.create(
            polling_station=polling_station,
            woman_rep_candidate=candidate,
            votes=50,
        )

        # The native app sends "womanRep"; it should map to "women_rep".
        response = client.get(self.url(polling_station.code, "womanRep"))

        assert response.status_code == 200
        assert len(response.data["data"]) == 1
        assert response.data["data"][0]["candidate"]["first_name"] == "Wanjiku"

    def test_empty_results_return_empty_list(self, client, polling_station):
        response = client.get(self.url(polling_station.code, "senator"))
        assert response.status_code == 200
        assert response.data["data"] == []
        assert response.data["extra_data"] is None

    def test_invalid_level_returns_400(self, client, polling_station):
        response = client.get(self.url(polling_station.code, "president-for-life"))
        assert response.status_code == 400

    def test_unknown_station_returns_404(self, client):
        response = client.get(self.url("000000000", "governor"))
        assert response.status_code == 404

    def test_response_is_cached_per_level_and_station(
        self, client, party, county, polling_station
    ):
        candidate = Aspirant.objects.create(
            first_name="Cache",
            last_name="Me",
            party=party,
            level="governor",
            county=county,
        )
        PollingStationGovernorResults.objects.create(
            polling_station=polling_station,
            governor_candidate=candidate,
            votes=10,
        )

        cache_key = f"polling_station_results:governor:{polling_station.code}"
        assert cache.get(cache_key) is None

        first = client.get(self.url(polling_station.code, "governor"))
        assert first.status_code == 200
        assert cache.get(cache_key) is not None

        # A newly added result is not reflected until the cache expires.
        PollingStationGovernorResults.objects.create(
            polling_station=polling_station,
            governor_candidate=Aspirant.objects.create(
                first_name="Later",
                last_name="Comer",
                party=party,
                level="governor",
                county=county,
            ),
            votes=99,
        )
        second = client.get(self.url(polling_station.code, "governor"))
        assert len(second.data["data"]) == 1


class TestCountyTotalResultsAPIView:
    """
    The view groups in the database. It used to walk every aspirant at a level
    nationally, issuing a count, a sum and a party lookup for each, so its cost
    grew with the size of the ballot rather than with the results actually
    recorded. See #172.
    """

    def url(self, level):
        return reverse("county-presidential-results", kwargs={"level": level})

    @pytest.fixture
    def signed_in(self, user, polling_center):
        user.polling_center = polling_center
        user.save()
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def _governor(self, party, county, first_name):
        return Aspirant.objects.create(
            first_name=first_name,
            last_name="Candidate",
            party=party,
            level="governor",
            county=county,
        )

    def test_totals_are_summed_across_stations(
        self, signed_in, party, county, polling_center, polling_station
    ):
        cache.clear()
        candidate = self._governor(party, county, "Aggregated")
        second_station = PollingStation.objects.create(
            polling_center=polling_center,
            code="989898902",
            registered_voters=800,
        )
        PollingStationGovernorResults.objects.create(
            polling_station=polling_station, governor_candidate=candidate, votes=30
        )
        PollingStationGovernorResults.objects.create(
            polling_station=second_station, governor_candidate=candidate, votes=12
        )

        response = signed_in.get(self.url("governor"))

        assert response.status_code == 200
        assert party.short_name == "TP"
        assert len(response.data["results"]) == 1
        row = response.data["results"][0]
        assert row["fullName"] == "Aggregated Candidate"
        assert row["totalVotes"] == 42
        assert row["countedStreams"] == 2
        assert row["percentage"] == 100

    def test_candidates_without_results_are_absent(
        self, signed_in, party, county, polling_station
    ):
        cache.clear()
        counted = self._governor(party, county, "Counted")
        self._governor(party, county, "Uncounted")
        PollingStationGovernorResults.objects.create(
            polling_station=polling_station, governor_candidate=counted, votes=5
        )

        response = signed_in.get(self.url("governor"))

        names = [row["fullName"] for row in response.data["results"]]
        assert names == ["Counted Candidate"]

    def test_query_count_does_not_grow_with_the_ballot(
        self, django_assert_num_queries, signed_in, party, county, polling_station
    ):
        """
        Adding candidates who have no results must not cost anything. Under the
        per-aspirant loop this test failed: each extra candidate added its own
        count and sum before being discarded.
        """
        cache.clear()
        counted = self._governor(party, county, "Counted")
        PollingStationGovernorResults.objects.create(
            polling_station=polling_station, governor_candidate=counted, votes=5
        )

        # Counting the stations, grouping the votes, and loading the aspirants
        # that appear in that grouping with their parties.
        with django_assert_num_queries(3):
            signed_in.get(self.url("governor"))

        for index in range(20):
            self._governor(party, county, f"Extra{index}")

        cache.clear()
        with django_assert_num_queries(3):
            signed_in.get(self.url("governor"))

    def test_unknown_level_is_rejected(self, signed_in):
        cache.clear()
        response = signed_in.get(self.url("mayor"))
        assert response.status_code == 400


class TestTotalPresResultsAPIView:
    URL = "/api/results/total-votes/presidential/"

    def _president(self, party, first_name):
        return Aspirant.objects.create(
            first_name=first_name,
            last_name="Candidate",
            party=party,
            level="president",
        )

    def test_aggregates_votes_percentages_and_exclusions(
        self, party, polling_center, polling_station
    ):
        cache.clear()
        leader = self._president(party, "Leader")
        runner_up = self._president(party, "Runner")
        self._president(party, "Uncounted")
        second_station = PollingStation.objects.create(
            polling_center=polling_center,
            code="989898903",
            registered_voters=800,
        )
        PollingStationPresidentialResults.objects.create(
            polling_station=polling_station, presidential_candidate=leader, votes=60
        )
        PollingStationPresidentialResults.objects.create(
            polling_station=second_station, presidential_candidate=leader, votes=15
        )
        PollingStationPresidentialResults.objects.create(
            polling_station=polling_station, presidential_candidate=runner_up, votes=25
        )

        response = APIClient().get(self.URL)

        assert response.status_code == 200
        rows = response.data["results"]
        assert [row["name"] for row in rows] == [
            "Leader Candidate",
            "Runner Candidate",
        ]
        assert rows[0]["votes"] == 75
        assert rows[0]["total_polling_stations_with_results"] == 2
        assert rows[0]["nationwide_polling_stations_count"] == 2
        assert rows[0]["percentage"] == 75.0
        assert rows[1]["votes"] == 25
        assert rows[1]["percentage"] == 25.0

    def test_query_count_stays_constant_as_ballot_grows(
        self, django_assert_num_queries, party, polling_station
    ):
        cache.clear()
        counted = self._president(party, "Counted")
        PollingStationPresidentialResults.objects.create(
            polling_station=polling_station, presidential_candidate=counted, votes=10
        )

        with django_assert_num_queries(3):
            APIClient().get(self.URL)

        for index in range(10):
            other = self._president(party, f"Extra{index}")
            PollingStationPresidentialResults.objects.create(
                polling_station=polling_station,
                presidential_candidate=other,
                votes=index + 1,
            )
        for index in range(10):
            self._president(party, f"Uncounted{index}")

        cache.clear()
        with django_assert_num_queries(3):
            APIClient().get(self.URL)


class TestPollingStationCandidatesAPI:
    """The candidates a person types a tally for, per station and race."""

    def url(self, code, level):
        return f"/api/results/polling-station/aspirants/{code}/{level}/"

    @pytest.fixture
    def client(self, user):
        api_client = APIClient()
        api_client.force_authenticate(user=user)
        return api_client

    def test_woman_rep_lists_the_county_candidates(
        self, client, party, county, polling_station
    ):
        other_county = County.objects.create(name="Other County", number=2)
        here = Aspirant.objects.create(
            first_name="Amina",
            last_name="Here",
            party=party,
            level="women_rep",
            county=county,
        )
        Aspirant.objects.create(
            first_name="Beth",
            last_name="Elsewhere",
            party=party,
            level="women_rep",
            county=other_county,
        )

        response = client.get(self.url(polling_station.code, "womanRep"))

        assert response.status_code == 200
        assert [a["id"] for a in response.data["data"]] == [here.id]

    def test_each_candidate_has_all_three_names(
        self, client, party, county, polling_station
    ):
        Aspirant.objects.create(
            first_name="SAMUEL",
            last_name="KOMBE",
            surname="NZAI",
            party=party,
            level="women_rep",
            county=county,
        )

        response = client.get(self.url(polling_station.code, "womanRep"))

        assert response.data["data"][0]["full_name"] == "SAMUEL KOMBE NZAI"

    @pytest.mark.parametrize(
        "level, area",
        [
            ("president", None),
            ("governor", "county"),
            ("senator", "county"),
            ("mp", "constituency"),
            ("mca", "ward"),
        ],
    )
    def test_each_race_lists_only_the_station_area(
        self, client, party, county, constituency, ward, polling_station, level, area
    ):
        other_county = County.objects.create(name="Other County", number=2)
        other_constituency = Constituency.objects.create(
            name="Other Constituency", county=other_county, number=2
        )
        other_ward = Ward.objects.create(
            name="Other Ward", constituency=other_constituency, number=2
        )
        here = {"county": county, "constituency": constituency, "ward": ward}
        elsewhere = {
            "county": other_county,
            "constituency": other_constituency,
            "ward": other_ward,
        }
        standing = Aspirant.objects.create(
            first_name="Here",
            last_name="Candidate",
            party=party,
            level=level,
            **({area: here[area]} if area else {}),
        )
        if area:
            Aspirant.objects.create(
                first_name="Away",
                last_name="Candidate",
                party=party,
                level=level,
                **{area: elsewhere[area]},
            )
        # A candidate for another race at the same place is never listed.
        Aspirant.objects.create(
            first_name="Wrong",
            last_name="Race",
            party=party,
            level="governor" if level != "governor" else "senator",
            county=county,
        )

        response = client.get(self.url(polling_station.code, level))

        assert response.status_code == 200
        assert [a["id"] for a in response.data["data"]] == [standing.id]

    def test_unknown_race_is_rejected(self, client, polling_station):
        response = client.get(self.url(polling_station.code, "mayor"))
        assert response.status_code == 400


class TestWebResultsNeedTheirOwnArea:
    """The web results page shows a person's own areas; nobody else's centre,
    and nothing at all when signed out."""

    def centre_url(self, centre):
        return reverse(
            "governor-results",
            kwargs={
                "ward_number": centre.ward.number,
                "polling_center_code": centre.code,
            },
        )

    def test_signed_out_requests_are_refused(self, polling_center):
        client = APIClient()
        county = reverse("county-presidential-results", kwargs={"level": "governor"})
        assert client.get(county).status_code == 401
        assert client.get(self.centre_url(polling_center)).status_code == 401

    def test_a_person_sees_only_their_own_centre(self, user, ward, polling_center):
        neighbour = PollingCenter.objects.create(
            name="Neighbour Centre", code="098", ward=ward
        )
        user.polling_center = polling_center
        user.save()
        client = APIClient()
        client.force_authenticate(user=user)

        assert client.get(self.centre_url(polling_center)).status_code == 200
        assert client.get(self.centre_url(neighbour)).status_code == 403

    def test_area_totals_need_a_registered_centre(self, user):
        client = APIClient()
        client.force_authenticate(user=user)
        response = client.get(
            reverse("county-presidential-results", kwargs={"level": "governor"})
        )
        assert response.status_code == 403


class TestResultsEndpointQueryCounts:
    """Serialized result and candidate endpoints stay O(1) as the ballot grows."""

    def test_polling_center_results_stay_constant_queries(
        self,
        django_assert_num_queries,
        user,
        party,
        county,
        ward,
        polling_center,
        polling_station,
    ):
        user.polling_center = polling_center
        user.save()
        for index in range(10):
            candidate = Aspirant.objects.create(
                first_name=f"Gov{index}",
                last_name="Candidate",
                party=party,
                level="governor",
                county=county,
            )
            PollingStationGovernorResults.objects.create(
                polling_station=polling_station,
                governor_candidate=candidate,
                votes=index + 1,
            )

        fresh_user = User.objects.get(pk=user.pk)
        client = APIClient()
        client.force_authenticate(user=fresh_user)
        url = reverse(
            "governor-results",
            kwargs={
                "ward_number": ward.number,
                "polling_center_code": polling_center.code,
            },
        )
        with django_assert_num_queries(3):
            response = client.get(url)

        assert response.status_code == 200
        assert len(response.data["data"]) == 10

    def test_station_level_results_and_confirmed_tally_stay_constant_queries(
        self,
        django_assert_num_queries,
        user,
        party,
        county,
        polling_station,
    ):
        cache.clear()
        aspirants = [
            Aspirant.objects.create(
                first_name=f"Gov{index}",
                last_name="Candidate",
                party=party,
                level="governor",
                county=county,
            )
            for index in range(10)
        ]
        for index, candidate in enumerate(aspirants):
            PollingStationGovernorResults.objects.create(
                polling_station=polling_station,
                governor_candidate=candidate,
                votes=(index + 1) * 10,
            )
        ResultState.objects.create(
            polling_station=polling_station,
            race="governor",
            state=ResultState.CONFIRMED,
            tallies=[
                {
                    "votes": {
                        str(candidate.pk): (index + 1) * 10
                        for index, candidate in enumerate(aspirants)
                    },
                    "rejected": 1,
                    "disputed": 0,
                    "supports": [
                        {"kind": "person", "id": "1"},
                        {"kind": "person", "id": "2"},
                    ],
                    "count": 2,
                }
            ],
            published=0,
        )

        client = APIClient()
        client.force_authenticate(user=user)
        url = f"/api/results/polling-station/{polling_station.code}/results/governor/"
        with django_assert_num_queries(5):
            response = client.get(url)

        assert response.status_code == 200
        assert len(response.data["data"]) == 10
        assert len(response.data["tallies"][0]["data"]) == 10

    def test_station_candidates_stay_constant_queries(
        self,
        django_assert_num_queries,
        user,
        party,
        county,
        polling_station,
    ):
        for index in range(10):
            Aspirant.objects.create(
                first_name=f"Gov{index}",
                last_name="Candidate",
                party=party,
                level="governor",
                county=county,
            )

        client = APIClient()
        client.force_authenticate(user=user)
        url = f"/api/results/polling-station/aspirants/{polling_station.code}/governor/"
        with django_assert_num_queries(2):
            response = client.get(url)

        assert response.status_code == 200
        assert len(response.data["data"]) == 10


class TestTallyCachingAndInvalidation:
    """Area totals stay isolated per area, serve stale under rebuild, and bust on write."""

    def test_constituencies_in_same_county_do_not_share_mp_cache(
        self, user, party, county, constituency, ward, polling_center, polling_station
    ):
        cache.clear()
        other_constituency = Constituency.objects.create(
            name="Other Constituency", county=county, number=99
        )
        other_ward = Ward.objects.create(
            name="Other Ward", constituency=other_constituency, number=99
        )
        other_center = PollingCenter.objects.create(
            name="Other Centre", ward=other_ward, code="099"
        )
        other_station = PollingStation.objects.create(
            polling_center=other_center, code="09901", registered_voters=500
        )

        mp_one = Aspirant.objects.create(
            first_name="First",
            last_name="MP",
            party=party,
            level="mp",
            constituency=constituency,
        )
        mp_two = Aspirant.objects.create(
            first_name="Second",
            last_name="MP",
            party=party,
            level="mp",
            constituency=other_constituency,
        )
        PollingStationMpResults.objects.create(
            polling_station=polling_station, mp_candidate=mp_one, votes=120
        )
        PollingStationMpResults.objects.create(
            polling_station=other_station, mp_candidate=mp_two, votes=340
        )

        user.polling_center = polling_center
        user.save()
        other_user = User.objects.create_user(
            phone_number="+254700000099", password="testpassword"
        )
        other_user.polling_center = other_center
        other_user.save()

        url = reverse("county-presidential-results", kwargs={"level": "mp"})
        client_one = APIClient()
        client_one.force_authenticate(user=user)
        client_two = APIClient()
        client_two.force_authenticate(user=other_user)

        first_resp = client_one.get(url)
        second_resp = client_two.get(url)

        assert [r["fullName"] for r in first_resp.data["results"]] == ["First MP"]
        assert [r["fullName"] for r in second_resp.data["results"]] == ["Second MP"]

    def test_invalidation_clears_national_and_area_caches_after_write(
        self, user, party, polling_center, polling_station
    ):
        from results.tally import invalidate_station_caches

        cache.clear()
        candidate = Aspirant.objects.create(
            first_name="Pres",
            last_name="Candidate",
            party=party,
            level="president",
        )
        result = PollingStationPresidentialResults.objects.create(
            polling_station=polling_station,
            presidential_candidate=candidate,
            votes=100,
        )
        user.polling_center = polling_center
        user.save()
        client = APIClient()
        client.force_authenticate(user=user)

        national_url = "/api/results/total-votes/presidential/"
        area_url = reverse("county-presidential-results", kwargs={"level": "president"})

        assert client.get(national_url).data["results"][0]["votes"] == 100
        assert client.get(area_url).data["results"][0]["totalVotes"] == 100

        result.votes = 250
        result.save()
        invalidate_station_caches(polling_station, "president")

        assert client.get(national_url).data["results"][0]["votes"] == 250
        assert client.get(area_url).data["results"][0]["totalVotes"] == 250

    def test_concurrent_rebuild_serves_stale_without_querying_db(
        self, django_assert_num_queries, party, polling_station
    ):
        from results.races import NATIONAL_PRESIDENTIAL_CACHE_KEY

        cache.clear()
        candidate = Aspirant.objects.create(
            first_name="Pres",
            last_name="Candidate",
            party=party,
            level="president",
        )
        PollingStationPresidentialResults.objects.create(
            polling_station=polling_station,
            presidential_candidate=candidate,
            votes=50,
        )
        url = "/api/results/total-votes/presidential/"
        client = APIClient()

        # Warm the cache (writes both primary and stale keys).
        first = client.get(url)
        assert first.data["results"][0]["votes"] == 50

        # Simulate primary key expiry while another worker holds the rebuild lock.
        cache.delete(NATIONAL_PRESIDENTIAL_CACHE_KEY)
        cache.set(f"{NATIONAL_PRESIDENTIAL_CACHE_KEY}:lock", 1, timeout=10)

        with django_assert_num_queries(0):
            concurrent = client.get(url)

        assert concurrent.status_code == 200
        assert concurrent.data["results"][0]["votes"] == 50
