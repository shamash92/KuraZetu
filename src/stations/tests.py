from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point, Polygon
from django.urls import reverse

import pytest
from rest_framework.test import APIClient

from stations.models import (
    Constituency,
    County,
    PollingCenter,
    PollingCenterVerification,
    PollingStation,
    Ward,
)

User = get_user_model()


@pytest.mark.django_db
def test_county_slug_is_derived_from_name():
    county = County.objects.create(name="Test County", number=1)

    assert county.slug == "test-county"


def _polling_center():
    county = County.objects.create(
        name="Test County",
        number=1,
        boundary=Polygon(((0, 0), (1, 1), (1, 0), (0, 0))),
    )
    constituency = Constituency.objects.create(
        name="Test Constituency",
        county=county,
        boundary=Polygon(((0, 0), (1, 1), (1, 0), (0, 0))),
        number=101,
    )
    ward = Ward.objects.create(
        name="Test Ward",
        constituency=constituency,
        boundary=Polygon(((0, 0), (1, 1), (1, 0), (0, 0))),
        number=1001,
    )
    return PollingCenter.objects.create(
        code="PC001",
        name="Test Polling Center",
        ward=ward,
        pin_location=Point(0.5, 0.5),
    )


@pytest.mark.django_db
def test_polling_center_update_does_not_refetch(django_assert_num_queries):
    """save() diffs against the values captured at load time, not a fresh row."""

    polling_center = _polling_center()
    polling_center = PollingCenter.objects.get(pk=polling_center.pk)
    polling_center.name = "Renamed Polling Center"

    with django_assert_num_queries(1):
        polling_center.save()

    polling_center.refresh_from_db()
    assert polling_center.name == "Renamed Polling Center"


@pytest.mark.django_db
def test_polling_center_pin_change_regenerates_boundary():
    polling_center = _polling_center()
    polling_center = PollingCenter.objects.get(pk=polling_center.pk)
    old_boundary = polling_center.boundary

    polling_center.pin_location = Point(5, 5)
    polling_center.save()

    polling_center.refresh_from_db()
    assert polling_center.boundary != old_boundary
    assert polling_center.boundary.centroid.equals_exact(Point(5, 5), tolerance=0.001)


@pytest.mark.django_db
def test_polling_center_boundary_change_updates_pin():
    polling_center = _polling_center()
    polling_center = PollingCenter.objects.get(pk=polling_center.pk)

    boundary = Polygon(((4, 4), (4, 6), (6, 6), (6, 4), (4, 4)))
    polling_center.boundary = boundary
    polling_center.save()

    polling_center.refresh_from_db()
    assert polling_center.boundary.equals(boundary)
    assert polling_center.pin_location.equals(boundary.centroid)


@pytest.mark.django_db
def test_polling_center_unchanged_save_keeps_boundary():
    polling_center = _polling_center()
    polling_center = PollingCenter.objects.get(pk=polling_center.pk)
    boundary = polling_center.boundary

    polling_center.save()

    polling_center.refresh_from_db()
    assert polling_center.boundary.equals(boundary)


def _ward():
    county = County.objects.create(name="Test County", number=1)
    constituency = Constituency.objects.create(
        name="Test Constituency", county=county, number=101
    )
    return Ward.objects.create(
        name="Test Ward",
        constituency=constituency,
        number=1001,
        boundary=Polygon(((36, 0), (37, 0), (37, 1), (36, 1), (36, 0))),
    )


def _client_for(polling_center):
    user = User.objects.create_user(phone_number="+254700000001", password="pw")
    user.polling_center = polling_center
    user.save()
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.mark.django_db
def test_level_list_orders_own_then_pinned_then_unlocated_then_verified():
    ward = _ward()
    verified = PollingCenter.objects.create(
        name="Verified", code="001", ward=ward, is_verified=True
    )
    unpinned = PollingCenter.objects.create(name="Unpinned", code="002", ward=ward)
    pinned = PollingCenter.objects.create(
        name="Pinned", code="005", ward=ward, pin_location=Point(36.5, 0.5)
    )
    own = PollingCenter.objects.create(name="Own", code="006", ward=ward)
    PollingCenterVerification.objects.create(
        polling_center=unpinned, pin_location=Point(36.5, 0.5), ai_suggestion=True
    )

    response = _client_for(own).get(reverse("level_polling_centers_api", args=["ward"]))

    assert response.status_code == 200
    results = response.data["results"]
    assert [c["id"] for c in results] == [
        own.id,
        pinned.id,
        unpinned.id,
        verified.id,
    ]
    assert results[2]["suggestion_count"] == 1
    assert response.data["total_stations_count"] == 4


@pytest.mark.django_db
def test_level_list_needs_the_users_polling_center():
    response = _client_for(None).get(
        reverse("level_polling_centers_api", args=["ward"])
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_round_shows_ai_suggestions_for_a_center_without_a_pin():
    center = PollingCenter.objects.create(name="Takaungu", code="012", ward=_ward())
    PollingCenterVerification.objects.create(
        polling_center=center,
        pin_location=Point(36.5, 0.5),
        ai_suggestion=True,
        ai_model="test-model",
    )

    response = _client_for(center).get(
        reverse("polling_center_round_api", args=[center.id])
    )

    assert response.status_code == 200
    assert response.data["data"]["properties"]["is_unlocated"] is True
    suggestions = response.data["partially_verified"]["features"]
    assert len(suggestions) == 1
    assert suggestions[0]["properties"]["ai_model"] == "test-model"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url_name, args",
    [("level_polling_centers_api", ["ward"]), ("polling_center_round_api", [1])],
)
def test_level_play_needs_login(url_name, args):
    response = APIClient().get(reverse(url_name, args=args))

    assert response.status_code in (401, 403)


@pytest.mark.django_db
def test_round_already_verified_still_shows_other_suggestions():
    center = PollingCenter.objects.create(name="Takaungu", code="012", ward=_ward())
    client = _client_for(center)
    user = User.objects.get(polling_center=center)
    PollingCenterVerification.objects.create(
        polling_center=center, pin_location=Point(36.5, 0.5), verified_by=user
    )
    other = PollingCenterVerification.objects.create(
        polling_center=center, pin_location=Point(36.5002, 0.5), ai_suggestion=True
    )

    response = client.get(reverse("polling_center_round_api", args=[center.id]))

    assert response.data["error"] == "You have already verified this polling center"
    suggestions = response.data["partially_verified"]["features"]
    assert [s["id"] for s in suggestions] == [other.id]


def _upvote(client, center):
    return client.post(
        reverse("polling_centers_verification_api"),
        {
            "latitude": center.pin_location.y,
            "longitude": center.pin_location.x,
            "pollingCenterDBId": center.id,
            "isUpvote": True,
        },
        format="json",
    )


@pytest.mark.django_db
def test_confirming_a_pin_outside_its_ward_is_marked_outside_the_ward():
    center = PollingCenter.objects.create(
        name="Mtwapa", code="022", ward=_ward(), pin_location=Point(37.5, 0.5)
    )

    response = _upvote(_client_for(center), center)

    assert response.status_code == 200
    vote = PollingCenterVerification.objects.get(polling_center=center)
    assert vote.is_upvote is True
    assert vote.is_outside_ward_boundary is True
    assert vote.is_outlier is False


@pytest.mark.django_db
def test_confirming_a_pin_inside_its_ward_is_not_an_outlier():
    center = PollingCenter.objects.create(
        name="Takaungu", code="012", ward=_ward(), pin_location=Point(36.5, 0.5)
    )

    _upvote(_client_for(center), center)

    vote = PollingCenterVerification.objects.get(polling_center=center)
    assert vote.is_outlier is False
    assert vote.is_outside_ward_boundary is False


@pytest.mark.django_db
def test_confirming_a_pin_outside_its_ward_needs_sign_in():
    center = PollingCenter.objects.create(
        name="Mtwapa", code="022", ward=_ward(), pin_location=Point(37.5, 0.5)
    )

    response = _upvote(APIClient(), center)

    assert response.status_code == 403
    center.refresh_from_db()
    assert center.location_upvotes == 0


@pytest.mark.django_db
def test_station_info_names_the_ward_constituency_and_county():
    center = PollingCenter.objects.create(name="Takaungu", code="012", ward=_ward())
    PollingStation.objects.create(
        polling_center=center, stream_number=1, code="01201", registered_voters=630
    )

    response = _client_for(center).get(
        reverse("polling_station_info_api", args=["01201"])
    )

    assert response.status_code == 200
    assert response.data["polling_center"] == "Takaungu"
    assert response.data["ward"] == "Test Ward"
    assert response.data["constituency"] == "Test Constituency"
    assert response.data["county"] == "Test County"


@pytest.mark.django_db
def test_a_far_off_pin_inside_the_ward_is_an_outlier_not_outside_the_ward():
    center = PollingCenter.objects.create(
        name="Far Pin School", code="031", ward=_ward()
    )
    for lng in (36.5, 36.5001):
        PollingCenterVerification.objects.create(
            polling_center=center, pin_location=Point(lng, 0.5)
        )

    response = _client_for(center).post(
        reverse("polling_centers_verification_api"),
        # About 11 km from the other two, still inside the ward.
        {"latitude": 0.6, "longitude": 36.5, "pollingCenterDBId": center.id},
        format="json",
    )

    assert response.status_code == 200
    far = PollingCenterVerification.objects.get(
        polling_center=center, verified_by__isnull=False
    )
    assert far.is_outlier is True
    assert far.is_outside_ward_boundary is False
    assert response.data["consensus"]["agree"] == 2


@pytest.mark.django_db
def test_the_stations_tab_says_whether_the_centre_is_outside_its_ward():
    center = PollingCenter.objects.create(
        name="Outside Ward School",
        code="041",
        ward=_ward(),
        is_outside_ward_boundary=True,
    )

    response = _client_for(center).get(
        reverse("community_notes_polling_center_details_api")
    )

    assert response.status_code == 200
    assert response.data["data"]["is_outside_ward_boundary"] is True


@pytest.mark.django_db
def test_a_station_says_whether_its_centre_is_outside_its_ward():
    center = PollingCenter.objects.create(
        name="Outside Ward School",
        code="041",
        ward=_ward(),
        is_outside_ward_boundary=True,
    )
    station = PollingStation.objects.create(
        polling_center=center, code="000000411", registered_voters=400
    )

    response = _client_for(center).get(
        reverse("polling_station_info_api", args=[station.code])
    )

    assert response.status_code == 200
    assert response.data["is_outside_ward_boundary"] is True


def _station_check(center, role="voter"):
    station = PollingStation.objects.create(
        polling_center=center, code="000000511", registered_voters=400
    )
    user = User.objects.create_user(phone_number="+254700000001", password="pw")
    user.role = role
    user.save()
    client = APIClient()
    client.force_authenticate(user)
    response = client.get(reverse("polling_station_info_api", args=[station.code]))
    assert response.status_code == 200
    return response.data["location_check"]


WARD_SQUARE = {
    "type": "Polygon",
    "coordinates": [[[36, 0], [37, 0], [37, 1], [36, 1], [36, 0]]],
}


@pytest.mark.django_db
def test_station_info_gives_the_phone_its_location_check():
    center = PollingCenter.objects.create(
        name="School",
        code="051",
        ward=_ward(),
        pin_location=Point(36.5, 0.5),
        is_verified=True,
    )

    check = _station_check(center)

    assert check == {
        "centre": [36.5, 0.5],
        "radius_m": 100,
        "accuracy_allowance": False,
        "ward_boundary": WARD_SQUARE,
    }


@pytest.mark.django_db
@pytest.mark.parametrize("pin, verified", [(Point(36.5, 0.5), False), (None, True)])
def test_the_phone_gets_no_centre_without_a_verified_real_pin(pin, verified):
    center = PollingCenter.objects.create(
        name="School", code="051", ward=_ward(), pin_location=pin, is_verified=verified
    )

    check = _station_check(center)

    assert check["centre"] is None
    assert check["ward_boundary"] == WARD_SQUARE


@pytest.mark.django_db
def test_agents_get_the_accuracy_allowance_on_the_phone_too():
    center = PollingCenter.objects.create(
        name="School",
        code="051",
        ward=_ward(),
        pin_location=Point(36.5, 0.5),
        is_verified=True,
    )

    assert _station_check(center, role="party_agent")["accuracy_allowance"] is True


@pytest.mark.django_db
def test_an_outside_ward_centre_sends_no_ward_and_no_allowance():
    center = PollingCenter.objects.create(
        name="School",
        code="051",
        ward=_ward(),
        pin_location=Point(36.5, 0.5),
        is_verified=True,
        is_outside_ward_boundary=True,
    )

    check = _station_check(center, role="observer")

    assert check["ward_boundary"] is None
    assert check["accuracy_allowance"] is False


@pytest.mark.django_db
def test_nearby_search_reads_the_distance_in_metres():
    ward = _ward()
    # 0.009 degrees of latitude is about 1 km, 0.45 degrees about 50 km.
    PollingCenter.objects.create(
        code="NEAR", name="Near Centre", ward=ward, pin_location=Point(36.5, 0.509)
    )
    PollingCenter.objects.create(
        code="FAR", name="Far Centre", ward=ward, pin_location=Point(36.5, 0.95)
    )

    response = APIClient().post(
        reverse("polling_centers_from_user_location_pins_api", args=[5000]),
        {"latitude": 0.5, "longitude": 36.5},
        format="json",
    )

    assert response.status_code == 200
    assert [center["properties"]["name"] for center in response.json()["features"]] == [
        "Near Centre"
    ]


@pytest.mark.django_db
def test_round_and_station_views_stay_constant_queries(django_assert_num_queries):
    ward = _ward()
    county = ward.constituency.county
    for i in range(5):
        Constituency.objects.create(
            name=f"Extra Const {i}", county=county, number=900 + i
        )
    center = PollingCenter.objects.create(
        name="Query Centre",
        code="Q01",
        ward=ward,
        pin_location=Point(36.5, 0.5),
    )
    station = PollingStation.objects.create(
        polling_center=center, code="Q0101", registered_voters=400
    )
    user = User.objects.create_user(phone_number="+254700000901", password="pw")
    user.polling_center = center
    user.save()
    PollingCenterVerification.objects.create(
        polling_center=center,
        pin_location=Point(36.5, 0.5),
        verified_by=user,
        is_upvote=True,
    )
    for i in range(6):
        other = User.objects.create_user(
            phone_number=f"+2547000091{i:02d}", password="pw"
        )
        PollingCenterVerification.objects.create(
            polling_center=center,
            pin_location=Point(36.5 + i * 0.001, 0.5),
            verified_by=other,
            is_upvote=False,
        )

    from django.core.cache import cache

    cache.clear()
    client = APIClient()
    with django_assert_num_queries(1):
        resp = client.get(
            reverse("constituencies_boundaries_api", args=[county.number])
        )
    assert resp.status_code == 200

    fresh_user = User.objects.get(pk=user.pk)
    client.force_authenticate(user=fresh_user)
    with django_assert_num_queries(3):
        resp = client.get(reverse("polling_center_round_api", args=[center.pk]))
    assert resp.status_code == 200
    assert len(resp.json()["partially_verified"]["features"]) == 6

    fresh_user = User.objects.get(pk=user.pk)
    client.force_authenticate(user=fresh_user)
    with django_assert_num_queries(2):
        resp = client.get(reverse("community_notes_polling_center_details_api"))
    assert resp.status_code == 200

    fresh_user = User.objects.get(pk=user.pk)
    client.force_authenticate(user=fresh_user)
    with django_assert_num_queries(1):
        resp = client.get(reverse("polling_station_info_api", args=[station.code]))
    assert resp.status_code == 200


@pytest.mark.django_db
def test_nearby_search_clamps_distance_orders_nearest_and_rejects_bad_coords():
    ward = _ward()
    PollingCenter.objects.create(
        code="CLOSER", name="Closer Centre", ward=ward, pin_location=Point(36.5, 0.505)
    )
    PollingCenter.objects.create(
        code="FURTHER",
        name="Further Centre",
        ward=ward,
        pin_location=Point(36.5, 0.55),
    )
    # ~50 km away — must stay excluded even when caller requests 500 km.
    PollingCenter.objects.create(
        code="WAYFAR", name="Way Far Centre", ward=ward, pin_location=Point(36.5, 0.95)
    )

    client = APIClient()
    response = client.post(
        reverse("polling_centers_from_user_location_pins_api", args=[500_000]),
        {"latitude": 0.5, "longitude": 36.5},
        format="json",
    )
    assert response.status_code == 200
    assert [c["properties"]["name"] for c in response.json()["features"]] == [
        "Closer Centre",
        "Further Centre",
    ]

    bad_coord = client.post(
        reverse("polling_centers_from_user_location_pins_api", args=[5000]),
        {"latitude": 95.0, "longitude": 36.5},
        format="json",
    )
    assert bad_coord.status_code == 400

    zero_dist = client.post(
        reverse("polling_centers_from_user_location_pins_api", args=[0]),
        {"latitude": 0.5, "longitude": 36.5},
        format="json",
    )
    assert zero_dist.status_code == 400


@pytest.mark.django_db
def test_random_unverified_center_avoids_order_by_random(django_assert_num_queries):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    ward = _ward()
    center = PollingCenter.objects.create(
        code="RND1",
        name="Random Unverified",
        ward=ward,
        pin_location=Point(36.5, 0.5),
        is_verified=False,
    )
    PollingCenter.objects.create(
        code="VER1",
        name="Already Verified",
        ward=ward,
        pin_location=Point(36.6, 0.5),
        is_verified=True,
    )

    client = APIClient()
    with CaptureQueriesContext(connection) as queries:
        response = client.get(
            reverse("random_unverified_polling_centers_api", args=["all"])
        )

    assert response.status_code == 200
    assert response.json()["data"]["properties"]["name"] == "Random Unverified"
    assert all("RANDOM()" not in q["sql"].upper() for q in queries)

    user = User.objects.create_user(phone_number="+254700000950", password="pw")
    user.polling_center = center
    user.save()
    client.force_authenticate(user=user)
    with CaptureQueriesContext(connection) as authed_queries:
        authed_resp = client.get(
            reverse("random_unverified_polling_centers_api", args=["ward"])
        )
    assert authed_resp.status_code == 200
    assert authed_resp.json()["data"]["properties"]["name"] == "Random Unverified"
    assert all("RANDOM()" not in q["sql"].upper() for q in authed_queries)


@pytest.mark.django_db
def test_boundary_geojson_caches_sets_etag_and_returns_304(django_assert_num_queries):
    from django.core.cache import cache

    cache.clear()
    ward = _ward()
    county = ward.constituency.county
    url = reverse("constituencies_boundaries_api", args=[county.number])
    client = APIClient()

    with django_assert_num_queries(1):
        first = client.get(url)
    assert first.status_code == 200
    payload = first.json()
    assert payload["type"] == "FeatureCollection"
    # County is an ID, not a duplicated nested GeoJSON polygon.
    assert payload["features"][0]["properties"]["county"] == county.id
    etag = first["ETag"]
    assert etag
    assert "max-age=86400" in first["Cache-Control"]

    with django_assert_num_queries(0):
        second = client.get(url)
    assert second.status_code == 200
    assert second["ETag"] == etag

    with django_assert_num_queries(0):
        not_modified = client.get(url, HTTP_IF_NONE_MATCH=etag)
    assert not_modified.status_code == 304
    assert not_modified.content == b""


@pytest.mark.django_db
def test_polling_center_info_requires_auth_and_handles_missing_center():
    url = reverse("community_notes_polling_center_details_api")
    anon_client = APIClient()
    assert anon_client.get(url).status_code == 401

    user = User.objects.create_user(phone_number="+254700000951", password="pw")
    authed_client = APIClient()
    authed_client.force_authenticate(user=user)
    response = authed_client.get(url)
    assert response.status_code == 200
    assert response.json() == {"error": "Polling Center does not exist."}

    random_response = authed_client.get(
        reverse("random_unverified_polling_centers_api", args=["ward"])
    )
    assert random_response.status_code == 200
    assert random_response.json()["data"] is None
