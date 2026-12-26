import json
import os
import sys

from django.apps import apps
from django.contrib.gis.geos import Point
from django.db import transaction

from tqdm import tqdm

CURRENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
sys.path.append(PROJECT_ROOT)


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "CommunityTally.settings")
import django

if not apps.ready:
    django.setup()

from stations.models import PollingCenter, PollingStation, Ward

BATCH_SIZE = 1000

"""
# Polling stations
import os
from stations.scripts.save_polling_stations import save_polling_stations_and_streams

src_dir = os.getcwd()
geojson_file = os.path.join(
    src_dir, "stations/scripts", "cleaned_polling_station_data.json"
)
save_polling_stations_and_streams(geojson_file)
"""


def save_polling_stations_and_streams(geojson_file_path):
    with open(geojson_file_path, "r") as f:
        data = json.load(f)

    wards_by_number = {ward.number: ward for ward in Ward.objects.only("id", "number")}
    centers_by_key = {
        (center.ward_id, center.code): center
        for center in PollingCenter.objects.only("id", "ward_id", "code")
    }
    existing_station_codes = set(PollingStation.objects.values_list("code", flat=True))

    new_centers = []
    pending_center_keys = set()
    stream_entries = []

    for county in data:
        for constituency in tqdm(
            county["constituencies"], desc=f"Processing for {county['county_name']}"
        ):
            for ward in constituency["wards"]:
                ward_code_int = int(ward["ward_code"])
                ward_obj = wards_by_number.get(ward_code_int)
                if ward_obj is None:
                    print(
                        f"        Ward with code {ward_code_int}-{ward['ward_name']}-"
                        f"{constituency['constituency_name']}-{county['county_name']} "
                        "not found."
                    )
                    continue

                for reg_center in ward["reg_centers"]:
                    reg_center_code = reg_center["reg_centre_code"]
                    reg_center_name = reg_center["reg_centre_name"]
                    center_key = (ward_obj.id, reg_center_code)

                    if (
                        center_key not in centers_by_key
                        and center_key not in pending_center_keys
                    ):
                        # Imported centres have no pin_location yet, so boundary stays None.
                        new_centers.append(
                            PollingCenter(
                                code=reg_center_code,
                                name=reg_center_name,
                                ward=ward_obj,
                            )
                        )
                        pending_center_keys.add(center_key)

                    for polling_station in reg_center["polling_station_streams"]:
                        stream_entries.append(
                            (
                                center_key,
                                polling_station["stream_code"],
                                polling_station["registered_voters"],
                            )
                        )

    with transaction.atomic():
        if new_centers:
            created_centers = PollingCenter.objects.bulk_create(
                new_centers, batch_size=BATCH_SIZE
            )
            for center in created_centers:
                centers_by_key[(center.ward_id, center.code)] = center

        new_stations = []
        file_seen_codes = set()
        duplicate_stream_codes = []
        for center_key, stream_code, registered_voters in stream_entries:
            if stream_code in file_seen_codes:
                duplicate_stream_codes.append(stream_code)
                print(f"Duplicate stream code skipped: {stream_code}")
                continue
            file_seen_codes.add(stream_code)
            if stream_code in existing_station_codes:
                continue
            # Compute stream_number explicitly because bulk_create skips save().
            new_stations.append(
                PollingStation(
                    code=stream_code,
                    polling_center=centers_by_key[center_key],
                    registered_voters=registered_voters,
                    stream_number=int(stream_code[-2:]),
                )
            )

        if new_stations:
            PollingStation.objects.bulk_create(new_stations, batch_size=BATCH_SIZE)

    if duplicate_stream_codes:
        unique_duplicates = ", ".join(sorted(set(duplicate_stream_codes)))
        print(
            f"Skipped {len(duplicate_stream_codes)} duplicate stream code(s): "
            f"{unique_duplicates}"
        )

    return 0


def save_polling_stations_pin_locations(geojson_file_path):
    with open(geojson_file_path, "r") as f:
        data = f.read()
        data = json.loads(data)
        for feature in data["features"]:
            try:
                ward_name = feature["properties"]["Ward"].strip()

            except:
                ward_name = None

            school_name = feature["properties"]["SCHOOL_NAME"].strip()

            try:
                school_level = feature["properties"]["LEVEL"].lower().strip()
            except:
                school_level = None

            try:
                school_status = feature["properties"]["Status"].lower().strip()
            except:
                school_status = None

            print(f"======={school_name}=======")

            try:
                ward = Ward.objects.get(name__iexact=ward_name)
                constituency = ward.constituency
            except Exception as e:
                print(
                    feature["properties"]["Ward"],
                    "ward not  found",
                    school_name,
                    e,
                )
                continue

            try:
                school_obj = School.objects.get(name__iexact=school_name)
            except Exception as e:

                school_obj = School.objects.create(
                    name=school_name,
                    constituency=constituency,
                    level=school_level,
                    status=school_status,
                )

            point_coordinates = feature["geometry"]["coordinates"]
            if (
                point_coordinates[0] == 0.0
                or point_coordinates[1] == 0.0
                or constituency == None
            ):
                is_verified = False
            else:
                is_verified = True

            point = Point(point_coordinates)

            try:
                school_obj.pin_location = point
                school_obj.is_verified = is_verified
                school_obj.level = school_level
                school_obj.status = school_status

                school_obj.save()
            except Exception as e:
                print(e)

        return 0


if __name__ == "__main__":
    file_path = os.path.dirname(__file__)

    geojson_file_path = os.path.join(file_path, "cleaned_polling_station_data.json")
    save_polling_stations_and_streams(geojson_file_path)
