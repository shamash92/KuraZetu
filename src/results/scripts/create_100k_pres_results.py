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
from django.db.models import Q

from results.models import (
    Aspirant,
    PollingStationGovernorResults,
    PollingStationMCAResults,
    PollingStationMpResults,
    PollingStationPresidentialResults,
    PollingStationSenatorResults,
    PollingStationWomenRepResults,
)
from stations.models import PollingStation

User = get_user_model()

BATCH_SIZE = 1000

COUNTY_RESULT_MODELS = {
    "governor": (PollingStationGovernorResults, "governor_candidate"),
    "senator": (PollingStationSenatorResults, "senator_candidate"),
    "women_rep": (PollingStationWomenRepResults, "woman_rep_candidate"),
    "mp": (PollingStationMpResults, "mp_candidate"),
    "mca": (PollingStationMCAResults, "mca_candidate"),
}


def _bulk_upsert_results(model, candidate_field, rows):
    if not rows:
        return
    model.objects.bulk_create(
        rows,
        batch_size=BATCH_SIZE,
        update_conflicts=True,
        unique_fields=["polling_station", candidate_field],
        update_fields=["votes"],
    )


def create_dummy_100k_pres_results():
    station_ids = list(PollingStation.objects.values_list("id", flat=True))
    aspirants = list(Aspirant.objects.filter(level="president").order_by("id"))
    if not aspirants:
        return
    last_aspirant_id = aspirants[-1].id

    batch = []
    with transaction.atomic():
        for station_id in tqdm(
            station_ids,
            desc="Creating dummy presidential results in all polling stations",
        ):
            # Randomise gaps across polling stations so turnout percentages vary.
            if random.random() < 0.4:
                continue

            for aspirant in aspirants:
                if aspirant.id == 1:
                    votes = random.randint(100, 190)
                elif aspirant.id == 2:
                    votes = random.randint(100, 140)
                elif aspirant.id == last_aspirant_id:
                    votes = random.randint(1, 10)
                else:
                    votes = random.randint(1, 30)

                batch.append(
                    PollingStationPresidentialResults(
                        polling_station_id=station_id,
                        presidential_candidate_id=aspirant.id,
                        votes=votes,
                    )
                )
                if len(batch) >= BATCH_SIZE:
                    _bulk_upsert_results(
                        PollingStationPresidentialResults,
                        "presidential_candidate",
                        batch,
                    )
                    batch.clear()

        _bulk_upsert_results(
            PollingStationPresidentialResults,
            "presidential_candidate",
            batch,
        )


def create_dummy_county_results():
    user = User.objects.select_related(
        "polling_center__ward__constituency__county"
    ).get(pk=1)

    user_ward = user.polling_center.ward
    user_constituency = user_ward.constituency
    user_county = user_constituency.county

    station_ids = list(
        PollingStation.objects.filter(
            polling_center__ward__constituency__county=user_county,
        ).values_list("id", flat=True)
    )
    print(len(station_ids), "polling stations qs")

    aspirants = list(
        Aspirant.objects.filter(
            Q(county=user_county)
            | Q(constituency=user_constituency)
            | Q(ward=user_ward),
        ).only("id", "level")
    )

    batches = {level: [] for level in COUNTY_RESULT_MODELS}
    with transaction.atomic():
        for station_id in tqdm(
            station_ids,
            desc="Creating dummy county results",
        ):
            if random.random() < 0.4:
                continue

            for aspirant in aspirants:
                target = COUNTY_RESULT_MODELS.get(aspirant.level)
                if target is None:
                    continue
                model, candidate_field = target
                level_batch = batches[aspirant.level]
                level_batch.append(
                    model(
                        polling_station_id=station_id,
                        **{f"{candidate_field}_id": aspirant.id},
                        votes=random.randint(1, 1000),
                    )
                )
                if len(level_batch) >= BATCH_SIZE:
                    _bulk_upsert_results(model, candidate_field, level_batch)
                    level_batch.clear()

        for level, (model, candidate_field) in COUNTY_RESULT_MODELS.items():
            _bulk_upsert_results(model, candidate_field, batches[level])


if __name__ == "__main__":
    create_dummy_100k_pres_results()
    create_dummy_county_results()
