import json
import random

from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext

from results.models import (
    Aspirant,
    Party,
    PollingStationGovernorResults,
    PollingStationPresidentialResults,
)
from results.scripts.create_100k_pres_results import create_dummy_100k_pres_results
from results.scripts.load_fake_results import create_polling_station_results
from stations.models import Constituency, County, PollingCenter, PollingStation, Ward
from stations.scripts.save_polling_stations import save_polling_stations_and_streams

User = get_user_model()


def test_save_polling_stations_and_streams_batches_and_computes_stream_numbers(
    db, tmp_path
):
    county = County.objects.create(name="Seed County", number=801)
    constituency = Constituency.objects.create(
        name="Seed Constituency", number=801, county=county
    )
    ward = Ward.objects.create(name="Seed Ward", number=8001, constituency=constituency)

    payload = [
        {
            "county_name": county.name,
            "constituencies": [
                {
                    "constituency_name": constituency.name,
                    "wards": [
                        {
                            "ward_code": str(ward.number),
                            "ward_name": ward.name,
                            "reg_centers": [
                                {
                                    "reg_centre_code": f"SC{c:03d}",
                                    "reg_centre_name": f"School {c}",
                                    "polling_station_streams": [
                                        {
                                            "stream_code": f"8001{c:03d}{s:02d}",
                                            "registered_voters": 500,
                                        }
                                        for s in range(1, 5)
                                    ],
                                }
                                for c in range(10)
                            ],
                        }
                    ],
                }
            ],
        }
    ]
    fixture_path = tmp_path / "stations.json"
    fixture_path.write_text(json.dumps(payload))

    with CaptureQueriesContext(connection) as ctx:
        save_polling_stations_and_streams(str(fixture_path))

    assert len(ctx) <= 10
    assert PollingCenter.objects.filter(ward=ward).count() == 10
    streams = list(PollingStation.objects.filter(polling_center__ward=ward))
    assert len(streams) == 40
    assert all(stream.stream_number == int(stream.code[-2:]) for stream in streams)

    # Re-running the same import is idempotent and inserts zero duplicates.
    save_polling_stations_and_streams(str(fixture_path))
    assert PollingCenter.objects.filter(ward=ward).count() == 10
    assert PollingStation.objects.filter(polling_center__ward=ward).count() == 40


def test_create_dummy_100k_pres_results_upserts_in_bulk(db):
    county = County.objects.create(name="Pres County", number=802)
    constituency = Constituency.objects.create(
        name="Pres Constituency", number=802, county=county
    )
    ward = Ward.objects.create(name="Pres Ward", number=8002, constituency=constituency)
    center = PollingCenter.objects.create(code="PC01", name="Center 1", ward=ward)
    PollingStation.objects.bulk_create(
        [
            PollingStation(
                code=f"800201{i:02d}",
                polling_center=center,
                registered_voters=500,
                stream_number=i,
            )
            for i in range(1, 21)
        ]
    )
    party = Party.objects.create(name="Seed Party", short_name="SP")
    for idx in range(4):
        Aspirant.objects.create(
            first_name=f"Cand{idx}",
            last_name="Pres",
            level="president",
            party=party,
        )

    random.seed(42)
    with CaptureQueriesContext(connection) as ctx:
        create_dummy_100k_pres_results()

    assert len(ctx) <= 10
    first_count = PollingStationPresidentialResults.objects.count()
    assert first_count > 0

    # Re-running updates votes in place without duplicating rows.
    random.seed(42)
    create_dummy_100k_pres_results()
    assert PollingStationPresidentialResults.objects.count() == first_count


def test_load_fake_results_inserts_missing_and_preserves_existing(db):
    county = County.objects.create(name="Fake County", number=803)
    constituency = Constituency.objects.create(
        name="Fake Constituency", number=803, county=county
    )
    ward = Ward.objects.create(name="Fake Ward", number=8003, constituency=constituency)
    center = PollingCenter.objects.create(code="FC01", name="Fake Center", ward=ward)
    stations = PollingStation.objects.bulk_create(
        [
            PollingStation(
                code=f"800301{i:02d}",
                polling_center=center,
                registered_voters=400,
                stream_number=i,
            )
            for i in range(1, 6)
        ]
    )
    User.objects.create(
        id=1,
        phone_number="+254700000803",
        polling_center=center,
    )
    party = Party.objects.create(name="Fake Party", short_name="FP")
    pres = Aspirant.objects.create(
        first_name="Pres", last_name="One", level="president", party=party
    )
    gov = Aspirant.objects.create(
        first_name="Gov", last_name="One", level="governor", party=party, county=county
    )
    existing = PollingStationPresidentialResults.objects.create(
        polling_station=stations[0], presidential_candidate=pres, votes=777
    )

    with CaptureQueriesContext(connection) as ctx:
        create_polling_station_results()

    assert len(ctx) <= 10
    assert PollingStationPresidentialResults.objects.count() == 5
    assert PollingStationGovernorResults.objects.count() == 5
    existing.refresh_from_db()
    assert existing.votes == 777
