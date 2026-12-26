import json
import runpy

from django.contrib.gis.geos import Point, Polygon

import pytest

from stations.models import Constituency, County, PollingCenter, PollingStation, Ward
from stations.scripts.save_polling_center_pin_locations import (
    save_polling_center_pin_locations,
    save_polling_stations_pin_locations,
)
from stations.scripts.save_polling_stations import save_polling_stations_and_streams


@pytest.mark.django_db
@pytest.mark.parametrize("source", ["boundaries", "schools"])
def test_import_leaves_unknown_locations_empty_and_reports_missing_pins(
    tmp_path, source
):
    county = County.objects.create(name="County", number=1)
    constituency = Constituency.objects.create(
        name="Constituency", number=1, county=county
    )
    ward = Ward.objects.create(
        name="Ward",
        number=1,
        constituency=constituency,
        boundary=Polygon(((33, -2), (36, -2), (36, 2), (33, 2), (33, -2))),
    )
    coordinates = [[0, 0], [35, 0], [35, 1]]
    centres = []
    features = []
    for index, location in enumerate(coordinates):
        name = f"CENTRE {index}"
        centres.append(
            PollingCenter.objects.create(code=str(index), name=name, ward=ward)
        )
        properties = (
            {
                "county": county.name,
                "constituency": constituency.name,
                "ward": ward.name,
                "name": name,
            }
            if source == "boundaries"
            else {
                "County": county.name,
                "Ward": ward.name,
                "SCHOOL_NAME": name,
                "LEVEL": "",
            }
        )
        features.append(
            {
                "type": "Feature",
                "properties": properties,
                "geometry": {"type": "Point", "coordinates": location},
            }
        )
    verified_centre = PollingCenter.objects.create(
        code="99",
        name="VERIFIED CENTRE",
        ward=ward,
        pin_location=Point(34.5, 0.5),
        is_verified=True,
    )
    verified_properties = (
        {
            "county": county.name,
            "constituency": constituency.name,
            "ward": ward.name,
            "name": verified_centre.name,
        }
        if source == "boundaries"
        else {
            "County": county.name,
            "Ward": ward.name,
            "SCHOOL_NAME": verified_centre.name,
            "LEVEL": "",
        }
    )
    features.append(
        {
            "type": "Feature",
            "properties": verified_properties,
            "geometry": {"type": "Point", "coordinates": [35.5, 1.5]},
        }
    )
    geojson = tmp_path / "locations.geojson"
    geojson.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    load = (
        save_polling_center_pin_locations
        if source == "boundaries"
        else save_polling_stations_pin_locations
    )

    load(geojson)
    # Repeating an import must leave unknown centres empty and existing pins intact.
    load(geojson)

    for centre, location in zip(centres, coordinates):
        centre.refresh_from_db()
        assert not centre.is_verified
        if location == [0, 0]:
            assert centre.pin_location is None
            assert centre.boundary is None
        else:
            assert centre.pin_location == Point(location, srid=4326)
            assert centre.boundary is not None

    verified_centre.refresh_from_db()
    assert verified_centre.is_verified
    assert verified_centre.pin_location == Point(34.5, 0.5, srid=4326)

    runpy.run_module("stations.scripts.polling_center_pin_errors_parse")

    for centre in centres:
        centre.refresh_from_db()
    verified_centre.refresh_from_db()
    assert centres[0].pin_location_error == "Pin location not registered in database"
    assert centres[0].pin_location is None
    assert centres[0].boundary is None
    assert not centres[0].is_verified
    assert all(centre.pin_location_error is None for centre in centres[1:])
    assert verified_centre.is_verified
    assert verified_centre.pin_location_error is None


@pytest.mark.django_db
def test_stream_import_reports_duplicate_stream_codes(tmp_path, capsys):
    county = County.objects.create(name="Dup County", number=91)
    constituency = Constituency.objects.create(
        name="Dup Constituency", number=91, county=county
    )
    ward = Ward.objects.create(name="Dup Ward", number=910, constituency=constituency)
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
                                    "reg_centre_code": "001",
                                    "reg_centre_name": "DUP CENTRE",
                                    "polling_station_streams": [
                                        {
                                            "stream_code": "91000101",
                                            "registered_voters": 400,
                                        },
                                        {
                                            "stream_code": "91000101",
                                            "registered_voters": 400,
                                        },
                                        {
                                            "stream_code": "91000102",
                                            "registered_voters": 350,
                                        },
                                    ],
                                }
                            ],
                        }
                    ],
                }
            ],
        }
    ]
    data_path = tmp_path / "stations.json"
    data_path.write_text(json.dumps(payload))

    save_polling_stations_and_streams(str(data_path))

    output = capsys.readouterr().out
    assert "91000101" in output
    assert "Skipped 1 duplicate stream code(s): 91000101" in output
    assert list(
        PollingStation.objects.filter(polling_center__ward=ward)
        .order_by("code")
        .values_list("code", flat=True)
    ) == ["91000101", "91000102"]
