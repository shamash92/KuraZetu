import io
import json
import uuid
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point, Polygon
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

import pytest
from PIL import Image
from rest_framework.test import APIClient

from results import confirmation, machine_checks
from results import reading as reading_module
from results.location import CENTRE_MATCH
from results.models import (
    Aspirant,
    MachineCheck,
    Party,
    ResultUpload,
    ReviewerGrant,
)
from results.qr import UNREAD
from results.review import CHECKLIST
from stations.models import Constituency, County, PollingCenter, PollingStation, Ward

User = get_user_model()

UPLOADS_URL = "/api/results/uploads/"
READING_URL = reverse("result-photo-reading")

M_PER_DEG_LAT = 111_320
CENTRE = (36.5, 0.5)  # lng, lat


def jpeg(width=1200, height=1600, image_format="JPEG"):
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (240, 240, 240)).save(buffer, image_format)
    return buffer.getvalue()


# The smallest photo the server accepts: 1000 px on the short side.
JPEG = jpeg(1000, 1000)

# The earlier photo differs from the one each agreement test sends.
EARLIER_PHOTO = jpeg(3024, 4032)


def review_jpeg():
    buffer = io.BytesIO()
    Image.new("RGB", (40, 60), "white").save(buffer, "JPEG")
    return ContentFile(buffer.getvalue(), "form.jpg")


def photo_with_exif(width=1200, height=1600):
    image = Image.new("RGB", (width, height), (240, 240, 240))
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"  # Make
    exif[0x0110] = "PhoneModel"  # Model
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", exif=exif.tobytes())
    return buffer.getvalue()


def north_of_centre(metres):
    return {"longitude": CENTRE[0], "latitude": CENTRE[1] + metres / M_PER_DEG_LAT}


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


@pytest.fixture
def viewer(account):
    """Another signed-in person looking at the station."""
    cache.clear()
    other = User.objects.create_user(phone_number="+254700000004", password="pw")
    viewer_client = APIClient()
    viewer_client.force_authenticate(user=other)
    return viewer_client


def upload(api_client, at, candidates, **overrides):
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
    return api_client.post(UPLOADS_URL, payload, format="multipart")


def public_results(viewer_client, at):
    response = viewer_client.get(f"/api/results/polling-station/{at.code}/results/mca/")
    assert response.status_code == 200
    return response.data


def send_upload_with_check(api_client, at, candidates, **fields):
    data = {
        "station": at.code,
        "race": "mca",
        "votes": json.dumps({str(c.id): 10 + i for i, c in enumerate(candidates)}),
        "rejected_votes": "2",
        "disputed_votes": "0",
        "quality_checked": "true",
        "key": str(uuid.uuid4()),
        **fields,
    }
    return api_client.post(UPLOADS_URL, data, format="multipart")


phones = iter(f"+2547001{n:05d}" for n in range(100000))


def reading(at, candidates, counts, grade=CENTRE_MATCH):
    """A countable upload from a new account, and the state after it."""
    person = User.objects.create_user(phone_number=next(phones), password="pw")
    ResultUpload.objects.create(
        key=uuid.uuid4(),
        added_by=person,
        polling_station=at,
        race="mca",
        votes={str(c.id): n for c, n in zip(candidates, counts)},
        rejected_votes=2,
        disputed_votes=0,
        quality_checked=True,
        location_grade=grade,
        server_qr_result=UNREAD,
        photo="photo.jpg",
    )
    return confirmation.refresh(at, "mca")


def public(at):
    viewer = APIClient()
    viewer.force_authenticate(
        User.objects.create_user(phone_number=next(phones), password="pw")
    )
    cache.clear()
    response = viewer.get(f"/api/results/polling-station/{at.code}/results/mca/")
    assert response.status_code == 200
    return response.data


def figure(value, legibility="clear", blank=False):
    return {
        "as_written": "" if value is None else str(value),
        "value": value,
        "blank": blank,
        "legibility": legibility,
        "possible_values": [],
    }


def text(as_printed, legibility="clear"):
    return {"as_printed": as_printed, "legibility": legibility}


def reply(votes=(10, 11), **changes):
    """A reply for a Form 36A of station 000000101 with two candidates."""
    seen = "present"
    body = {
        "screening": {
            "is_results_form": True,
            "reason": "results_form",
            "flagged": False,
            "flag_reason": "none",
        },
        "capture": {
            "whole_page_visible": True,
            "photo_of_screen": "absent",
            "sheet_kind": "printed_form_in_pen",
            "readability": "good",
            "quality_problems": [],
            "notes": "",
        },
        "identity": {
            "form_number": text("FORM 36A"),
            "county": text("COUNTY"),
            "constituency": text("CONSTITUENCY"),
            "ward": text("WARD"),
            "polling_centre": text("CENTRE"),
            "station_code": text("000000101", "ambiguous"),
            "stream": text("1 of 1"),
            "serial_number": text("123"),
        },
        "candidates": [
            {"ballot_number": n, "name_as_printed": "NAME", "votes": v}
            for n, v in enumerate(
                (figure(v) if not isinstance(v, dict) else v for v in votes), 1
            )
        ],
        "extra_rows": [],
        "totals": {
            "valid_votes_under_table": figure(21),
            "valid_votes_in_counts": figure(21),
            "registered_voters": figure(500),
            "rejected": figure(2),
            "rejection_objected": figure(0),
            "disputed": figure(0),
        },
        "marks": {
            "presiding_officer_signature": seen,
            "deputy_presiding_officer_signature": seen,
            "stamp": seen,
            "stamp_count": 1,
            "agent_rows_filled": 2,
            "agent_rows_signed": 2,
            "refusal_reasons_written": "absent",
            "comments_written": "absent",
        },
        "alterations": [],
    }
    for path, value in changes.items():
        if "__" in path:
            part, key = path.split("__")
            body[part][key] = value
        else:
            body[path] = value
    return body


def message(body=None, stop_reason="end_turn", model=reading_module.MODEL):
    return SimpleNamespace(
        stop_reason=stop_reason,
        model=model,
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=json.dumps(body or reply())),
        ],
        usage=SimpleNamespace(input_tokens=5000, output_tokens=2000),
        _request_id="req_1",
    )


class FakeProvider:
    """Answers each model in turn with the given message or error code."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.models = []

    def with_options(self, **options):
        return self

    @property
    def messages(self):
        return self

    def stream(self, **body):
        self.models.append(body["model"])
        return FakeStream(self.answers.pop(0))


class FakeStream:
    """A streamed reply: the events, then the whole message."""

    request_id = "req_test"

    def __init__(self, message, events=()):
        self.message = message
        self.events = events

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        return iter(self.events)

    def get_final_message(self):
        return self.message


def result_url(check_id):
    return reverse("result-photo-reading-result", args=[check_id])


def start_reading(api_client, at, photo=None):
    return api_client.post(
        READING_URL,
        {
            "station": at.code,
            "race": "mca",
            "photo": SimpleUploadedFile(
                "form.jpg", photo or jpeg(4032, 3024), "image/jpeg"
            ),
        },
        format="multipart",
    )


def send_reading(api_client, at, photo=None):
    started = start_reading(api_client, at, photo)
    if started.status_code != 202:
        return started
    return api_client.get(result_url(started.json()["check_id"]))


@pytest.fixture
def failing(monkeypatch):
    """Make the provider's calls fail with each error code, in turn."""

    def use(*codes):
        codes = list(codes)

        def call(client, body, timeout, clock):
            raise reading_module._Failed(codes.pop(0))

        monkeypatch.setattr(reading_module, "_call", call)

    return use


@pytest.fixture
def agent(account):
    """Readings are open to approved party agents and staff; the tests read
    as an agent."""
    from results.models import ApprovedAgent

    account.role = "party_agent"
    account.save()
    party = Party.objects.create(name="Agent party", short_name="AGP")
    ApprovedAgent.objects.create(account=account, party=party)
    return account


@pytest.fixture
def read_at_once(monkeypatch):
    """Read in the request instead of the worker, so tests see the result."""
    monkeypatch.setattr(machine_checks, "_queue", machine_checks.read_stored)
    monkeypatch.setattr(
        machine_checks.transaction, "on_commit", lambda callback: callback()
    )


@pytest.fixture
def provider(monkeypatch, settings):
    settings.ANTHROPIC_API_KEY = "test"

    def answer(*answers):
        fake = FakeProvider(*answers)
        monkeypatch.setattr(machine_checks, "_client", lambda: fake)
        return fake

    return answer


def comparison(sheet="same_sheet", differences=(), both_usable=True, not_compared=()):
    return {
        "both_usable": both_usable,
        "unusable_reason": "",
        "sheet": sheet,
        "sheet_evidence": [
            {"mark": "stamp_position", "agrees": True, "description": "Same place."}
        ],
        "differences": list(differences),
        "not_compared": list(not_compared),
    }


def difference(
    part="candidate_votes",
    affects_figure=True,
    kind="digit_added",
    point={"x": 1600, "y": 800},
):
    return {
        "part": part,
        "candidate_name_as_printed": "ANN X" if part == "candidate_votes" else None,
        "kind": kind,
        "in_a": "70",
        "in_b": "170",
        "affects_figure": affects_figure,
        "point_in_b": point,
    }


@pytest.fixture
def compare_at_once(monkeypatch):
    """Compare in the request instead of the worker, after the reading."""
    monkeypatch.setattr(
        machine_checks, "_queue_comparison", machine_checks.compare_stored
    )


@pytest.fixture
def earlier(station, mca_candidates):
    """Another person's countable upload: Ann 10, Ben 11, 2 rejected."""
    ann, ben = mca_candidates
    other = User.objects.create_user(phone_number="+254700000009", password="pw")
    stored = ResultUpload(
        key=uuid.uuid4(),
        added_by=other,
        polling_station=station,
        race="mca",
        votes={str(ann.id): 10, str(ben.id): 11},
        rejected_votes=2,
        disputed_votes=0,
        quality_checked=True,
        location_grade=CENTRE_MATCH,
        server_qr_result=UNREAD,
    )
    stored.photo.save("photo.jpg", ContentFile(EARLIER_PHOTO), save=False)
    stored.save()
    return stored


def agree(api_client, at, reference, photo=None):
    return api_client.post(
        READING_URL,
        {
            "station": at.code,
            "race": "mca",
            "reference": str(reference),
            "photo": SimpleUploadedFile(
                "form.jpg", photo or jpeg(4032, 3024), "image/jpeg"
            ),
        },
        format="multipart",
    )


def read_only(api_client, at):
    """Read a photo with no earlier upload to agree with, as Disagree does.
    It is compared with the earliest upload at the same time."""
    started = api_client.post(
        READING_URL,
        {
            "station": at.code,
            "race": "mca",
            "photo": SimpleUploadedFile("form.jpg", jpeg(4032, 3024), "image/jpeg"),
        },
        format="multipart",
    )
    assert started.status_code == 202, started.json()
    return api_client.get(result_url(started.json()["check_id"])).json()


def other_client(phone="+254700000010", role="voter"):
    person = User.objects.create_user(phone_number=phone, password="pw")
    person.role = role
    person.is_phone_verified = True
    person.polling_center = PollingStation.objects.get().polling_center
    person.save()
    if role == "party_agent":
        from results.models import ApprovedAgent

        ApprovedAgent.objects.create(
            account=person, party=Party.objects.get(short_name="AGP")
        )
    api_client = APIClient()
    api_client.force_authenticate(user=person)
    return api_client


ANSWERS = {
    "valid_total": 21,
    "registered_voters": "filled",
    "blank_count": "no",
    "figure_changed": "no",
    "presiding_signature": "present",
    "deputy_signature": "present",
    "stamp": "present",
    "agent_signatures": "at_least_one",
}
assert set(ANSWERS) == set(CHECKLIST)


def review_person(phone):
    account = User.objects.create_user(phone_number=phone, password="pw")
    account.is_phone_verified = True
    account.save()
    api_client = APIClient()
    api_client.force_authenticate(account)
    return account, api_client


@pytest.fixture
def other_centre(ward):
    other = Ward.objects.create(name="Other", number=2, constituency=ward.constituency)
    return PollingCenter.objects.create(name="Other", code="002", ward=other)


@pytest.fixture
def reviewer(other_centre):
    account, api_client = review_person("+254700900001")
    account.polling_center = other_centre
    account.save()
    assert api_client.post("/api/results/review/apply/").status_code == 201
    ReviewerGrant.objects.filter(account=account).update(status=ReviewerGrant.APPROVED)
    api_client.account = account
    return api_client


def review_read(api_client, item, candidates, counts, **overrides):
    return api_client.post(
        f"/api/results/review/items/{item['id']}/reading/",
        {
            "held_until": item["held_until"],
            "votes": {str(c.id): n for c, n in zip(candidates, counts)},
            "rejected_votes": 2,
            "disputed_votes": 0,
            "checklist": ANSWERS,
            **overrides,
        },
        format="json",
    )
