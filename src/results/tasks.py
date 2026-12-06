from celery import shared_task

from results import machine_checks


@shared_task
def read_check(check_id):
    machine_checks.read_stored(check_id)


@shared_task
def compare_check(check_id):
    machine_checks.compare_stored(check_id)
