from django.conf import settings

from celery import shared_task

from results import agents, machine_checks, notifications
from results.models import Notification


@shared_task(rate_limit=settings.MACHINE_READING_RATE)
def read_check(check_id):
    machine_checks.read_stored(check_id)


@shared_task(rate_limit=settings.MACHINE_READING_RATE)
def compare_check(check_id):
    machine_checks.compare_stored(check_id)


@shared_task
def send_agent_invitation(invitation_id):
    agents.send_invitation_sms(invitation_id)


@shared_task
def send_notification(notification_id):
    notification = Notification.objects.filter(pk=notification_id).first()
    if notification is not None:
        notifications.push(notification)
