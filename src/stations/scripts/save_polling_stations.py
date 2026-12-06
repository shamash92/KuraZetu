import json
import os
import sys

from django.contrib.gis.geos import Point

from tqdm import tqdm

CURRENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
sys.path.append(PROJECT_ROOT)


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "CommunityTally.settings")
import django

django.setup()

from stations.models import PollingCenter, PollingStation, Ward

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

        for county in data:

            for constituency in tqdm(
                county["constituencies"], desc=f"Processing for {county['county_name']}"
            ):

                for ward in constituency["wards"]:

                    ward_code = ward["ward_code"]
                    ward_name = ward["ward_name"]

                    ward_code_int = int(ward_code)

                    try:
                        ward_obj = Ward.objects.get(
                            number=ward_code_int,
                        )
                    except Exception as e:
                        print(
                            f"        Ward with code {ward_code_int}-{ward_name}-{constituency['constituency_name']}-{county['county_name']} not found. Error: {e}"
                        )
                        continue

                    for reg_center in ward["reg_centers"]:
                        reg_center_code = reg_center["reg_centre_code"]
                        reg_center_name = reg_center["reg_centre_name"]

                        try:
                            reg_center_obj = PollingCenter.objects.get(
                                code=reg_center_code,
                                ward=ward_obj,
                            )
                        except Exception as e:
                            reg_center_obj = PollingCenter.objects.create(
                                code=reg_center_code,
                                name=reg_center_name,
                                ward=ward_obj,
                            )

                        for polling_station in reg_center["polling_station_streams"]:
                            stream_code = polling_station["stream_code"]
                            registered_voters = polling_station["registered_voters"]

                            # TODO: We have a bug where we can have duplicate stream codes from data (data entry error)
                            try:
                                polling_station_obj = PollingStation.objects.get(
                                    code=stream_code, polling_center=reg_center_obj
                                )

                            except Exception as e:
                                polling_station_qs = PollingStation.objects.filter(
                                    code=stream_code, polling_center=reg_center_obj
                                )

                                if (
                                    polling_station_qs.exists()
                                    and polling_station_qs.count() > 1
                                ):
                                    print(
                                        f"\033[91mDuplicate polling station found for code {stream_code} in center {reg_center_obj.name}. Skipping.\033[0m"
                                    )
                                    continue

                                else:
                                    PollingStation.objects.create(
                                        code=stream_code,
                                        polling_center=reg_center_obj,
                                        registered_voters=registered_voters,
                                    )

                            continue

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
