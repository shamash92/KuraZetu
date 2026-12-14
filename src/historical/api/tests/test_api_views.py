from django.core.cache import cache
from django.urls import reverse

import pytest
from rest_framework import status

from historical.models import (
    Aspirant2017,
    GovernorResults,
    MCAResults,
    MPResults,
    PresidentialResults,
    SenatorResults,
    WomenRepResults,
)
from results.models import Party
from stations.models import Constituency, County, Ward


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    from rest_framework.test import APIClient

    return APIClient()


@pytest.fixture
def test_data(db):
    party = Party.objects.create(name="Test Party", short_name="TP")
    county = County.objects.create(name="Test County", number=1)
    constituency = Constituency.objects.create(
        name="Test Constituency", number=1, county=county
    )
    ward = Ward.objects.create(name="Test Ward", number=1, constituency=constituency)

    aspirant = Aspirant2017.objects.create(
        first_name="John",
        last_name="Doe",
        surname="Smith",
        level="president",
        party=party,
        year=2017,
    )

    return {
        "party": party,
        "county": county,
        "constituency": constituency,
        "ward": ward,
        "aspirant": aspirant,
    }


@pytest.mark.parametrize(
    "model, area_key, extra_fields, url_name, area_param, votes",
    [
        (
            PresidentialResults,
            "county",
            {
                "registered_voters": 1000,
                "total_valid_votes": 800,
                "rejected_ballots": 50,
            },
            "presidential-results-by-county",
            "county_number",
            500,
        ),
        (
            GovernorResults,
            "county",
            {"running_mate_from_aspirant": True},
            "governor-results-by-county",
            "county_number",
            300,
        ),
        (
            SenatorResults,
            "county",
            {},
            "senator-results-by-county",
            "county_number",
            200,
        ),
        (
            WomenRepResults,
            "county",
            {},
            "women-rep-results-by-county",
            "county_number",
            150,
        ),
        (
            MPResults,
            "constituency",
            {},
            "mp-results-by-constituency",
            "constituency_number",
            100,
        ),
        (
            MCAResults,
            "ward",
            {},
            "mca-results-by-ward",
            "ward_number",
            50,
        ),
    ],
)
def test_historical_results_by_area_and_year(
    api_client, test_data, model, area_key, extra_fields, url_name, area_param, votes
):
    fields = dict(extra_fields)
    if fields.pop("running_mate_from_aspirant", False):
        fields["running_mate"] = test_data["aspirant"]

    model.objects.create(
        **{area_key: test_data[area_key]},
        aspirant=test_data["aspirant"],
        aspirant_votes=votes,
        **fields,
    )

    url = reverse(url_name, kwargs={"year": 2017, area_param: 1})
    response = api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data) == 1
    assert response.data[0][area_param] == 1
    assert response.data[0]["aspirant"] == "John Doe Smith"
    assert response.data[0]["aspirant_votes"] == votes


def test_presidential_results_empty(api_client, test_data):
    url = reverse(
        "presidential-results-by-county", kwargs={"year": 2017, "county_number": 999}
    )
    response = api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data) == 0


def test_different_year_filtering(api_client, test_data):
    PresidentialResults.objects.create(
        county=test_data["county"],
        aspirant=test_data["aspirant"],
        registered_voters=1000,
        aspirant_votes=500,
        total_valid_votes=800,
        rejected_ballots=50,
    )

    url = reverse(
        "presidential-results-by-county", kwargs={"year": 2022, "county_number": 1}
    )
    response = api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    assert len(response.data) == 0


def test_historical_endpoints_use_single_query_and_cache_with_etag(
    api_client, test_data, django_assert_num_queries
):
    aspirants = [
        Aspirant2017.objects.create(
            first_name=f"Cand{i}",
            last_name="Last",
            surname=f"Sur{i}",
            level="president",
            party=test_data["party"],
            year=2017,
        )
        for i in range(5)
    ]
    running_mate = test_data["aspirant"]
    for aspirant in aspirants:
        GovernorResults.objects.create(
            county=test_data["county"],
            aspirant=aspirant,
            running_mate=running_mate,
            aspirant_votes=100,
        )

    url = reverse(
        "governor-results-by-county", kwargs={"year": 2017, "county_number": 1}
    )

    with django_assert_num_queries(1):
        cold = api_client.get(url)

    assert cold.status_code == status.HTTP_200_OK
    assert len(cold.data) == 5
    assert cold["Cache-Control"] == "public, max-age=86400"
    assert cold["ETag"]

    with django_assert_num_queries(0):
        warm = api_client.get(url)

    assert warm.status_code == status.HTTP_200_OK
    assert warm.data == cold.data
    assert warm["ETag"] == cold["ETag"]

    with django_assert_num_queries(0):
        not_modified = api_client.get(url, HTTP_IF_NONE_MATCH=cold["ETag"])

    assert not_modified.status_code == status.HTTP_304_NOT_MODIFIED
    assert not_modified["ETag"] == cold["ETag"]
