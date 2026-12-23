import io
import json
import uuid

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point, Polygon
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile

import pytest
from PIL import Image
from rest_framework.test import APIClient

from results import uploads
from results.models import (
    Aspirant,
    MachineCheck,
    Party,
    ResultUpload,
    Review,
    ReviewItem,
)
from stations.models import Constituency, County, PollingCenter, PollingStation, Ward

User = get_user_model()

pytestmark = pytest.mark.django_db

URL = "/api/results/uploads/"


def jpeg(width=1200, height=1600, image_format="JPEG"):
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (240, 240, 240)).save(buffer, image_format)
    return buffer.getvalue()


# The smallest photo the server accepts: 1000 px on the short side.
JPEG = jpeg(1000, 1000)


@pytest.fixture(autouse=True)
def private_uploads(monkeypatch, tmp_path):
    # The fields resolve their storage once, when models load.
    storage = FileSystemStorage(location=str(tmp_path))
    for model, name in (
        (ResultUpload, "photo"),
        (ResultUpload, "preview"),
        (MachineCheck, "photo"),
        (MachineCheck, "model_copy"),
    ):
        field = model._meta.get_field(name)
        monkeypatch.setattr(field, "storage", storage)
    return tmp_path


@pytest.fixture
def ward():
    county = County.objects.create(name="County", number=1)
    constituency = Constituency.objects.create(
        name="Constituency", county=county, number=1
    )
    return Ward.objects.create(name="Ward", constituency=constituency, number=1)


@pytest.fixture
def station(ward):
    centre = PollingCenter.objects.create(name="Centre", code="001", ward=ward)
    return PollingStation.objects.create(
        polling_center=centre, code="000000101", registered_voters=500
    )


@pytest.fixture
def account(station):
    user = User.objects.create_user(phone_number="+254700000002", password="pw")
    user.is_phone_verified = True
    user.polling_center = station.polling_center
    user.save()
    return user


@pytest.fixture
def client(account):
    api_client = APIClient()
    api_client.force_authenticate(user=account)
    return api_client


@pytest.fixture
def mca_candidates(ward):
    party = Party.objects.create(name="Party", short_name="P")
    return [
        Aspirant.objects.create(
            first_name=name, last_name="X", party=party, level="mca", ward=ward
        )
        for name in ("Ann", "Ben")
    ]


def upload(client, at, candidates, **overrides):
    data = {
        "station": at.code,
        "race": "mca",
        "votes": {str(c.id): 10 + i for i, c in enumerate(candidates)},
        "rejected_votes": 2,
        "disputed_votes": 0,
        "quality_checked": True,
        "key": str(uuid.uuid4()),
        **overrides,
    }
    photo = data.pop("photo", JPEG)
    payload = {
        key: value if isinstance(value, str) else json.dumps(value)
        for key, value in data.items()
    }
    payload["photo"] = SimpleUploadedFile("form.jpg", photo, "image/jpeg")
    return client.post(URL, payload, format="multipart")


def test_an_upload_is_stored_with_its_tally_and_photo(
    client, account, station, mca_candidates, private_uploads
):
    ann, ben = mca_candidates

    response = upload(client, station, mca_candidates)

    assert response.status_code == 201
    stored = ResultUpload.objects.get()
    assert stored.added_by == account
    assert stored.polling_station == station
    assert stored.race == "mca"
    assert stored.votes == {str(ann.id): 10, str(ben.id): 11}
    assert (stored.rejected_votes, stored.disputed_votes) == (2, 0)
    assert stored.quality_checked is True
    assert stored.is_current is True
    assert stored.photo.read() == JPEG
    # The photo lives in private storage, not under the public media folder.
    assert list(private_uploads.rglob("*.jpg"))


def test_photos_are_filed_by_place_beside_their_preview(
    client, station, mca_candidates
):
    upload(client, station, mca_candidates, photo=jpeg(4032, 3024))

    stored = ResultUpload.objects.get()
    # County, constituency, ward, station, race.
    folder = "result-uploads/001/001/0001/000000101/mca"
    assert stored.photo.name == f"{folder}/{stored.id}.jpg"
    assert stored.preview.name == f"{folder}/{stored.id}-preview.jpg"


def test_the_same_request_sent_twice_stores_one_upload(client, station, mca_candidates):
    key = str(uuid.uuid4())

    first = upload(client, station, mca_candidates, key=key)
    again = upload(client, station, mca_candidates, key=key)

    assert first.status_code == 201
    assert again.status_code == 200
    assert again.data["id"] == first.data["id"]
    assert ResultUpload.objects.count() == 1


def test_a_second_upload_for_the_same_station_and_race_is_refused(
    client, station, mca_candidates, private_uploads
):
    first = upload(client, station, mca_candidates)
    second = upload(client, station, mca_candidates)

    assert second.status_code == 409
    assert second.data["code"] == "already_uploaded"
    assert [str(u.id) for u in ResultUpload.objects.all()] == [first.data["id"]]
    assert len(list(private_uploads.rglob("*.jpg"))) == 1


def test_a_key_used_by_another_account_is_refused(
    client, station, mca_candidates, account
):
    key = str(uuid.uuid4())
    upload(client, station, mca_candidates, key=key)
    other = User.objects.create_user(phone_number="+254700000003", password="pw")
    other.is_phone_verified = True
    other.polling_center = account.polling_center
    other.save()
    other_client = APIClient()
    other_client.force_authenticate(user=other)

    response = upload(other_client, station, mca_candidates, key=key)

    assert response.status_code == 409
    assert ResultUpload.objects.count() == 1


@pytest.mark.parametrize(
    "change, status, code",
    [
        ("missing_candidate", 400, "invalid_tally"),
        ("unknown_candidate", 400, "invalid_tally"),
        ("negative_count", 400, "invalid_tally"),
        ("text_count", 400, "invalid_tally"),
        ("negative_rejected", 400, "invalid_request"),
        ("not_jpeg", 400, "not_jpeg"),
        ("png", 400, "not_jpeg"),
        ("jpeg_start_only", 400, "not_jpeg"),
        ("cut_off_jpeg", 400, "not_jpeg"),
        ("too_small", 400, "photo_pixels"),
        ("unknown_race", 400, "unknown_race"),
        ("unknown_station", 404, "station_not_found"),
    ],
)
def test_a_refused_upload_stores_nothing(
    client, station, mca_candidates, private_uploads, change, status, code
):
    ann, ben = mca_candidates
    overrides = {
        "missing_candidate": {"votes": {str(ann.id): 10}},
        "unknown_candidate": {"votes": {str(ann.id): 10, str(ben.id): 11, "999999": 1}},
        "negative_count": {"votes": {str(ann.id): -1, str(ben.id): 11}},
        "text_count": {"votes": {str(ann.id): "ten", str(ben.id): 11}},
        "negative_rejected": {"rejected_votes": -1},
        "not_jpeg": {"photo": b"\x89PNG\r\n\x1a\n" + b"\x00" * 64},
        "png": {"photo": jpeg(image_format="PNG")},
        "jpeg_start_only": {"photo": b"\xff\xd8\xff\xe0" + b"\x00" * 5000},
        "cut_off_jpeg": {"photo": JPEG[: len(JPEG) // 2]},
        "too_small": {"photo": jpeg(999, 1600)},
        "unknown_race": {"race": "mayor"},
        "unknown_station": {"station": "999999999"},
    }[change]

    response = upload(client, station, mca_candidates, **overrides)

    assert response.status_code == status
    assert response.data["code"] == code
    assert not ResultUpload.objects.exists()
    assert not list(private_uploads.rglob("*"))


@pytest.mark.parametrize(
    "registered, ann_votes, status",
    [
        # A stream has at most 700 voters; 689 + 9 + 2 rejected is 700.
        (500, 689, 201),
        (500, 690, 400),
        # A station registered above 700 may count up to its register.
        (831, 820, 201),
        (831, 821, 400),
    ],
)
def test_a_tally_above_the_most_voters_a_station_can_have_is_refused(
    client, station, mca_candidates, registered, ann_votes, status
):
    station.registered_voters = registered
    station.save()
    ann, ben = mca_candidates

    response = upload(
        client,
        station,
        mca_candidates,
        votes={str(ann.id): ann_votes, str(ben.id): 9},
        rejected_votes=2,
        disputed_votes=0,
    )

    assert response.status_code == status
    if status == 400:
        assert response.data["code"] == "too_many_votes"
        assert not ResultUpload.objects.exists()


def test_a_photo_with_too_many_pixels_is_refused(
    client, station, mca_candidates, monkeypatch, private_uploads
):
    monkeypatch.setattr(uploads, "MAX_PIXELS", 1000 * 1000 - 1)

    response = upload(client, station, mca_candidates)

    assert response.status_code == 400
    assert response.data["code"] == "photo_pixels"
    assert not ResultUpload.objects.exists()


def test_a_photo_above_the_limit_is_refused(
    client, station, mca_candidates, settings, private_uploads
):
    settings.RESULT_UPLOAD_MAX_PHOTO_BYTES = len(JPEG) - 1

    response = upload(client, station, mca_candidates)

    assert response.status_code == 413
    assert "MB" in response.data["error"]
    assert not ResultUpload.objects.exists()
    assert not list(private_uploads.rglob("*"))


def test_an_account_without_a_verified_phone_cannot_upload(
    client, account, station, mca_candidates
):
    account.is_phone_verified = False
    account.save()

    response = upload(client, station, mca_candidates)

    assert response.status_code == 403
    assert not ResultUpload.objects.exists()


@pytest.mark.parametrize("role", ["voter", "party_agent"])
def test_voters_and_agents_upload_only_in_their_ward(
    client, account, station, mca_candidates, role
):
    other_ward = Ward.objects.create(
        name="Other", constituency=station.polling_center.ward.constituency, number=2
    )
    account.role = role
    account.polling_center = PollingCenter.objects.create(
        name="Home", code="002", ward=other_ward
    )
    account.save()

    response = upload(client, station, mca_candidates)

    assert response.status_code == 403
    assert not ResultUpload.objects.exists()


def test_signing_in_is_required(station, mca_candidates):
    response = upload(APIClient(), station, mca_candidates)
    assert response.status_code == 401


def mine(client, at, race="mca"):
    return client.get(URL, {"station": at.code, "race": race})


def photo(client, link):
    response = client.get(link)
    if response.status_code != 200:
        return response.status_code, b""
    if response.streaming:
        return 200, b"".join(response.streaming_content)
    return 200, response.content


def size_of(body):
    return Image.open(io.BytesIO(body)).size


def test_the_uploader_reads_their_current_upload_and_its_photo(
    client, station, mca_candidates
):
    ann, ben = mca_candidates
    full_photo = jpeg(4032, 3024)
    upload(
        client,
        station,
        mca_candidates,
        votes={str(ann.id): 210, str(ben.id): 145},
        photo=full_photo,
    )

    response = mine(client, station)

    assert response.status_code == 200
    tally = {
        row["candidate"]["first_name"]: row["votes"] for row in response.data["votes"]
    }
    assert tally == {"Ann": 210, "Ben": 145}
    assert (response.data["rejected_votes"], response.data["disputed_votes"]) == (2, 0)
    assert response.data["location_grade"] == "location_unknown"
    assert response.data["countable"] is False
    # A smaller copy loads first; the full photo follows for zooming.
    status, preview = photo(client, response.data["photo_preview"])
    assert (status, size_of(preview)) == (200, (2048, 1536))
    assert photo(client, response.data["photo_full"]) == (200, full_photo)


def test_a_photo_already_small_is_sent_once_as_taken(client, station, mca_candidates):
    upload(client, station, mca_candidates)

    data = mine(client, station).data

    assert data["photo_full"] == data["photo_preview"]
    assert photo(client, data["photo_preview"]) == (200, JPEG)


def test_nobody_else_reads_an_upload_or_its_photo(client, station, mca_candidates):
    upload(client, station, mca_candidates)
    links = mine(client, station).data
    other = User.objects.create_user(phone_number="+254700000003", password="pw")
    other_client = APIClient()
    other_client.force_authenticate(user=other)

    assert mine(other_client, station).status_code == 404
    assert mine(client, station, race="governor").status_code == 404
    for link in (links["photo_preview"], links["photo_full"]):
        assert photo(other_client, link)[0] == 404
        assert photo(APIClient(), link)[0] == 401


M_PER_DEG_LAT = 111_320
CENTRE = (36.5, 0.5)  # lng, lat


def north_of_centre(metres):
    return {"longitude": CENTRE[0], "latitude": CENTRE[1] + metres / M_PER_DEG_LAT}


@pytest.fixture
def located(station):
    """The station's ward has a boundary and its centre a verified pin."""
    ward = station.polling_center.ward
    ward.boundary = Polygon(((36, 0), (37, 0), (37, 1), (36, 1), (36, 0)))
    ward.save()
    centre = station.polling_center
    centre.pin_location = Point(*CENTRE)
    centre.is_verified = True
    centre.save()
    return station


@pytest.mark.parametrize(
    "fix, grade",
    [
        ({**north_of_centre(80), "accuracy": 10}, "centre_match"),
        ({**north_of_centre(500), "accuracy": 10}, "ward_fallback"),
        ({"longitude": 38.0, "latitude": 0.5, "accuracy": 10}, "location_mismatch"),
        ({**north_of_centre(10), "accuracy": 150}, "location_unknown"),
        ({}, "location_unknown"),
    ],
)
def test_the_server_grades_where_the_upload_was_made(
    client, located, mca_candidates, fix, grade
):
    response = upload(client, located, mca_candidates, **fix)

    assert response.status_code == 201
    assert response.data["location_grade"] == grade
    stored = ResultUpload.objects.get()
    assert stored.location_grade == grade
    assert response.data["countable"] is (grade in ("centre_match", "ward_fallback"))


def test_an_upload_that_cannot_count_says_why(client, located, mca_candidates):
    response = upload(
        client, located, mca_candidates, accuracy=150, **north_of_centre(5)
    )

    assert response.data["countable"] is False
    assert "location" in response.data["location_message"].lower()


def test_a_grade_sent_by_the_app_is_ignored(client, located, mca_candidates):
    response = upload(
        client,
        located,
        mca_candidates,
        location_grade="centre_match",
        **{"longitude": 38.0, "latitude": 0.5, "accuracy": 10},
    )

    assert response.data["location_grade"] == "location_mismatch"


@pytest.mark.parametrize("role", ["party_agent", "observer"])
@pytest.mark.parametrize("accuracy, metres", [(60, 140), (99, 195)])
def test_agents_and_observers_get_the_fix_accuracy_on_top_of_the_radius(
    client, account, located, mca_candidates, role, accuracy, metres
):
    account.role = role
    account.save()

    response = upload(
        client, located, mca_candidates, accuracy=accuracy, **north_of_centre(metres)
    )

    assert response.data["location_grade"] == "centre_match"


def test_a_voter_gets_no_allowance_for_accuracy(client, located, mca_candidates):
    response = upload(
        client, located, mca_candidates, accuracy=60, **north_of_centre(140)
    )

    assert response.data["location_grade"] == "ward_fallback"


def test_the_agent_allowance_stops_at_200_metres(
    client, account, located, mca_candidates
):
    account.role = "party_agent"
    account.save()

    response = upload(
        client, located, mca_candidates, accuracy=99, **north_of_centre(210)
    )

    assert response.data["location_grade"] == "ward_fallback"


@pytest.mark.parametrize("pin", ["unverified", "unlocated"])
def test_only_a_verified_real_pin_gives_a_centre_match(
    client, located, mca_candidates, pin
):
    centre = located.polling_center
    if pin == "unverified":
        centre.is_verified = False
    else:
        centre.pin_location = None
        centre.boundary = None
    centre.save()

    response = upload(
        client, located, mca_candidates, accuracy=10, **north_of_centre(20)
    )

    assert response.data["location_grade"] == "ward_fallback"


@pytest.mark.parametrize(
    "metres, grade", [(90, "centre_match"), (140, "location_mismatch")]
)
def test_an_outside_ward_centre_counts_only_within_100_metres_for_everyone(
    client, account, located, mca_candidates, metres, grade
):
    centre = located.polling_center
    centre.is_outside_ward_boundary = True
    centre.save()
    account.role = "observer"
    account.save()

    response = upload(
        client, located, mca_candidates, accuracy=50, **north_of_centre(metres)
    )

    assert response.data["location_grade"] == grade


@pytest.mark.parametrize(
    "metres, grade", [(30, "centre_match"), (80, "location_mismatch")]
)
def test_a_centre_inside_its_ward_counts_only_from_inside_the_ward(
    client, located, mca_candidates, metres, grade
):
    # The ward's northern edge runs 50 m north of the pin.
    edge = CENTRE[1] + 50 / M_PER_DEG_LAT
    ward = located.polling_center.ward
    ward.boundary = Polygon(((36, 0), (37, 0), (37, edge), (36, edge), (36, 0)))
    ward.save()

    response = upload(
        client, located, mca_candidates, accuracy=10, **north_of_centre(metres)
    )

    assert response.data["location_grade"] == grade


def test_an_outside_ward_centre_counts_near_its_pin_outside_the_ward(
    client, located, mca_candidates
):
    centre = located.polling_center
    centre.is_outside_ward_boundary = True
    centre.save()
    edge = CENTRE[1] - 1 / M_PER_DEG_LAT
    ward = centre.ward
    ward.boundary = Polygon(((36, 0), (37, 0), (37, edge), (36, edge), (36, 0)))
    ward.save()

    response = upload(
        client, located, mca_candidates, accuracy=10, **north_of_centre(20)
    )

    assert response.data["location_grade"] == "centre_match"


def test_a_ward_without_a_boundary_gives_no_ward_fallback(
    client, located, mca_candidates
):
    ward = located.polling_center.ward
    ward.boundary = None
    ward.save()

    response = upload(
        client, located, mca_candidates, accuracy=10, **north_of_centre(500)
    )

    assert response.data["location_grade"] == "location_mismatch"


def test_the_position_is_kept_apart_from_the_upload(client, located, mca_candidates):
    upload(client, located, mca_candidates, accuracy=12, **north_of_centre(80))

    stored = ResultUpload.objects.get()
    assert stored.fix_accuracy_m == 12
    assert round(stored.distance_to_centre_m) == 80
    assert stored.device_fix.point.y == pytest.approx(CENTRE[1] + 80 / M_PER_DEG_LAT)
    assert not hasattr(stored, "latitude")


@pytest.fixture
def viewer(account):
    """Another signed-in person looking at the station."""
    from django.core.cache import cache

    cache.clear()
    other = User.objects.create_user(phone_number="+254700000004", password="pw")
    viewer_client = APIClient()
    viewer_client.force_authenticate(user=other)
    return viewer_client


def test_no_response_says_where_the_uploader_stood(
    client, viewer, located, mca_candidates
):
    sent = upload(client, located, mca_candidates, accuracy=12, **north_of_centre(80))
    stored = ResultUpload.objects.get()
    point = stored.device_fix.point
    assert (point.x, point.y) == pytest.approx(tuple(north_of_centre(80).values()))

    station_uploads = f"/api/results/polling-station/{located.code}/uploads/mca/"
    replies = [
        sent,
        client.get(URL, {"station": located.code, "race": "mca"}),
        client.get(station_uploads),
        viewer.get(station_uploads),
        viewer.get(f"/api/results/polling-station/{located.code}/results/mca/"),
    ]
    for reply in replies:
        assert reply.status_code in (200, 201)
        body = reply.content.decode()
        assert str(point.y)[:6] not in body
        assert str(stored.distance_to_centre_m)[:5] not in body
        for name in ("latitude", "longitude", "point", "distance", "accuracy"):
            assert name not in body


def public_results(viewer_client, at):
    response = viewer_client.get(f"/api/results/polling-station/{at.code}/results/mca/")
    assert response.status_code == 200
    return response.data


def test_a_countable_upload_shows_as_waiting_with_nothing_else(
    client, viewer, located, mca_candidates
):
    upload(client, located, mca_candidates, accuracy=10, **north_of_centre(20))

    results = public_results(viewer, located)

    assert results["waiting"] is True
    # No numbers, no photo, no count of uploads.
    assert results["data"] == []
    assert results["extra_data"] is None


def test_an_upload_that_cannot_count_shows_no_result(
    client, viewer, located, mca_candidates
):
    upload(client, located, mca_candidates)

    assert public_results(viewer, located)["waiting"] is False


def test_a_station_without_uploads_is_not_waiting(viewer, station):
    assert public_results(viewer, station)["waiting"] is False


def test_a_new_countable_upload_shows_at_once_despite_the_cache(
    client, viewer, located, mca_candidates
):
    assert public_results(viewer, located)["waiting"] is False

    upload(client, located, mca_candidates, accuracy=10, **north_of_centre(20))

    assert public_results(viewer, located)["waiting"] is True


def test_only_a_requested_valid_retake_replaces_an_unreadable_photo(
    client, located, mca_candidates
):
    fix = {**north_of_centre(10), "accuracy": 10}
    upload(client, located, mca_candidates, **fix)
    original = ResultUpload.objects.get()
    item = ReviewItem.objects.create(upload=original, reason=ReviewItem.CHANGED_FIGURE)
    params = {"station": located.code, "race": "mca"}
    retry = {"retake_of": str(original.pk), "key": str(uuid.uuid4())}
    Review.objects.create(item=item, kind=Review.SKIPPED)
    assert client.get(URL, params).data["retake"] is None
    assert upload(client, located, mca_candidates, **fix, **retry).status_code == 400
    Review.objects.create(item=item, kind=Review.UNREADABLE, unreadable_part="totals")
    assert client.get(URL, params).data["retake"] == {
        "part": "totals",
        "blocked": False,
    }
    assert upload(client, located, mca_candidates, **retry).status_code == 400
    assert ResultUpload.objects.get(is_current=True) == original
    assert (
        upload(
            client, located, mca_candidates, **fix, **retry, rejected_votes=9
        ).status_code
        == 400
    )
    other = User.objects.create_user(phone_number="+254700000089", password="pw")
    other.is_phone_verified = True
    other.polling_center = located.polling_center
    other.save()
    stranger = APIClient()
    stranger.force_authenticate(other)
    assert upload(stranger, located, mca_candidates, **fix, **retry).status_code == 400
    saved = upload(
        client, located, mca_candidates, photo=jpeg(1100, 1100), **fix, **retry
    )
    assert saved.status_code == 201
    assert upload(client, located, mca_candidates, **fix, **retry).status_code == 200
    assert str(ResultUpload.objects.get(is_current=True).pk) == saved.data["id"]
    assert client.get(URL, params).data["retake"] is None
    item.refresh_from_db()
    assert item.closed_at and item.reviews.count() == 2
