import os
import random
import sys

from django.apps import apps
from django.db import transaction

from tqdm import tqdm

CURRENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
sys.path.append(PROJECT_ROOT)


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "CommunityTally.settings")
import django

if not apps.ready:
    django.setup()

from django.contrib.auth import get_user_model

from results.models import (
    Aspirant,
    Party,
    PollingStationGovernorResults,
    PollingStationMCAResults,
    PollingStationMpResults,
    PollingStationPresidentialResults,
    PollingStationSenatorResults,
    PollingStationWomenRepResults,
)
from stations.models import Constituency, County, PollingCenter, PollingStation, Ward

User = get_user_model()


def update_superuser_details():

    polling_center = PollingCenter.objects.get(
        name__icontains="TOI Market",
    )

    user = User.objects.get(id=1)

    user.polling_center = polling_center
    user.save()


def create_parties():
    party_data = [
        {"name": "Party A", "code": "PA", "party_color": "#FF5733"},
        {"name": "Party B", "code": "PB", "party_color": "#33FF57"},
        {"name": "Party C", "code": "PC", "party_color": "#3357FF"},
        {"name": "Party D", "code": "PD", "party_color": "#FF33A1"},
    ]

    for data in party_data:
        Party.objects.get_or_create(
            name=data["name"],
            short_name=data["code"],
            party_colour_hex=data["party_color"],
        )


def create_aspirants():
    data = [
        {
            "first_name": "Pres",
            "last_name": "1",
            "party": 1,
            "level": "president",
        },
        {
            "first_name": "Pres",
            "last_name": "2",
            "party": 2,
            "level": "president",
        },
        {
            "first_name": "Pres",
            "last_name": "3",
            "party": 3,
            "level": "president",
        },
        {
            "first_name": "Pres",
            "last_name": "4",
            "party": 4,
            "level": "president",
        },
        {
            "first_name": "Aspirant",
            "last_name": "2",
            "party": 1,
            "level": "governor",
        },
        {
            "first_name": "Aspirant",
            "last_name": "3",
            "party": 2,
            "level": "governor",
        },
        {
            "first_name": "Aspirant",
            "last_name": "4",
            "party": 3,
            "level": "governor",
        },
        {
            "first_name": "Aspirant",
            "last_name": "6",
            "party": 1,
            "level": "senator",
        },
        {
            "first_name": "Aspirant",
            "last_name": "8",
            "party": 3,
            "level": "senator",
        },
        {
            "first_name": "Aspirant",
            "last_name": "9",
            "party": 4,
            "level": "senator",
        },
        {
            "first_name": "Aspirant",
            "last_name": "10",
            "party": 1,
            "level": "women_rep",
        },
        {
            "first_name": "Aspirant",
            "last_name": "11",
            "party": 2,
            "level": "women_rep",
        },
        {
            "first_name": "Aspirant",
            "last_name": "11",
            "party": 1,
            "level": "mp",
        },
        {
            "first_name": "Aspirant",
            "last_name": "12",
            "party": 3,
            "level": "mp",
        },
        {
            "first_name": "Aspirant",
            "last_name": "13",
            "party": 4,
            "level": "mp",
        },
        {
            "first_name": "Aspirant",
            "last_name": "13",
            "party": 1,
            "level": "mca",
        },
        {
            "first_name": "Aspirant",
            "last_name": "14",
            "party": 2,
            "level": "mca",
        },
        {
            "first_name": "Aspirant",
            "last_name": "15",
            "party": 3,
            "level": "mca",
        },
        {
            "first_name": "Aspirant",
            "last_name": "16",
            "party": 4,
            "level": "mca",
        },
    ]

    user = User.objects.get(id=1)

    polling_center = user.polling_center
    ward = polling_center.ward
    constituency = polling_center.ward.constituency
    county = polling_center.ward.constituency.county

    for aspirant in data:
        party = Party.objects.get(id=aspirant["party"])

        try:
            aspirant_obj = Aspirant.objects.get(
                first_name=aspirant["first_name"],
                last_name=aspirant["last_name"],
                party=party,
                level=aspirant["level"],
            )
        except Aspirant.DoesNotExist:
            aspirant_obj = Aspirant(
                first_name=aspirant["first_name"],
                last_name=aspirant["last_name"],
                party=party,
                level=aspirant["level"],
            )
            if aspirant["level"] == "governor":
                aspirant_obj.county = county
            elif aspirant["level"] == "senator":
                aspirant_obj.county = county
            elif aspirant["level"] == "women_rep":
                aspirant_obj.county = county
            elif aspirant["level"] == "mp":
                aspirant_obj.constituency = constituency
            elif aspirant["level"] == "mca":
                aspirant_obj.ward = ward

            aspirant_obj.save()


BATCH_SIZE = 1000

RESULT_MODELS = {
    "president": (PollingStationPresidentialResults, "presidential_candidate"),
    "governor": (PollingStationGovernorResults, "governor_candidate"),
    "senator": (PollingStationSenatorResults, "senator_candidate"),
    "women_rep": (PollingStationWomenRepResults, "woman_rep_candidate"),
    "mp": (PollingStationMpResults, "mp_candidate"),
    "mca": (PollingStationMCAResults, "mca_candidate"),
}


def create_polling_station_results():
    aspirants = list(Aspirant.objects.only("id", "level"))

    user = User.objects.select_related("polling_center").get(id=1)
    polling_center = user.polling_center
    station_ids = list(
        PollingStation.objects.filter(polling_center=polling_center).values_list(
            "id", flat=True
        )
    )

    batches = {level: [] for level in RESULT_MODELS}
    for station_id in tqdm(
        station_ids, desc="Creating dummy polling station pres results"
    ):
        for aspirant in aspirants:
            target = RESULT_MODELS.get(aspirant.level)
            if target is None:
                continue
            model, candidate_field = target
            batches[aspirant.level].append(
                model(
                    polling_station_id=station_id,
                    **{f"{candidate_field}_id": aspirant.id},
                    votes=random.randint(0, 10000),
                )
            )

    with transaction.atomic():
        for level, (model, _candidate_field) in RESULT_MODELS.items():
            if batches[level]:
                model.objects.bulk_create(
                    batches[level], batch_size=BATCH_SIZE, ignore_conflicts=True
                )


if __name__ == "__main__":

    update_superuser_details()
    create_parties()
    create_aspirants()

    create_polling_station_results()
