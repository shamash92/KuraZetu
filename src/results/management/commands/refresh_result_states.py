from django.core.management.base import BaseCommand

from results import confirmation
from results.models import ResultUpload
from stations.models import PollingStation


class Command(BaseCommand):
    help = (
        "Recalculate the public state of every station and race with an "
        "upload, and refill the public result tables from it."
    )

    def handle(self, *args, **options):
        pairs = (
            ResultUpload.objects.values_list("polling_station_id", "race")
            .distinct()
            .order_by()
        )
        stations = PollingStation.objects.in_bulk({pk for pk, _ in pairs})
        for pk, race in pairs:
            record = confirmation.refresh(stations[pk], race)
            state = record.state if record else "no_result"
            self.stdout.write(f"{stations[pk].code} {race}: {state}")
