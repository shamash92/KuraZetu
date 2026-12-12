"""Approved party agents: invited by their party's representative, approved
when they accept, and whose uploads are shown at once with a tag until a
second reading confirms them."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from phonenumber_field.phonenumber import to_python

from accounts.phone_verification import sms_gateway
from results.models import (
    AgentInvitation,
    ApprovedAgent,
    PartyRepresentative,
    RefusedAgentNumber,
    ResultUpload,
    ReviewerGrant,
)
from results.races import station_results_cache_key

User = get_user_model()

TAG = "Uploaded by a party agent. Not yet verified by someone else."


def representative_of(account):
    return PartyRepresentative.objects.filter(account=account, active=True).first()


def active_agent(account):
    return ApprovedAgent.objects.filter(
        account=account, revoked_at__isnull=True
    ).first()


INVITATION_DAYS = 14
RESEND_DAYS = 7
DECLINE_DAYS = 30
DAILY_INVITATIONS = 200


class InvitationError(Exception):
    """An invitation that cannot be answered, with the reason to show."""


def _refuse(representative, raw, reason, refused):
    RefusedAgentNumber.objects.create(
        party=representative.party,
        phone_number=raw,
        reason=reason,
        submitted_by=representative.account,
    )
    refused.append({"phone": raw, "reason": reason})


def _reason(representative, phone, sent_today):
    """Why this number cannot be invited now, or None."""
    if phone is None or not phone.is_valid():
        return "This is not a valid phone number."
    account = User.objects.filter(phone_number=phone, is_phone_verified=True).first()
    if account:
        existing = active_agent(account)
        if existing and existing.party_id == representative.party_id:
            return "This number is already an agent of this party."
        if existing:
            return "This number is an agent of another party."
        if ReviewerGrant.objects.filter(
            account=account, status=ReviewerGrant.APPROVED
        ).exists():
            return "This account is a reviewer and cannot also be an agent."
    now = timezone.now()
    earlier = AgentInvitation.objects.filter(
        party=representative.party, phone_number=str(phone)
    )
    if earlier.filter(created_at__gte=now - timedelta(days=RESEND_DAYS)).exists():
        return f"This number was invited in the last {RESEND_DAYS} days."
    if earlier.filter(
        status=AgentInvitation.DECLINED,
        answered_at__gte=now - timedelta(days=DECLINE_DAYS),
    ).exists():
        return f"This number declined an invitation in the last {DECLINE_DAYS} days."
    if sent_today >= DAILY_INVITATIONS:
        return (
            f"Over today's limit of {DAILY_INVITATIONS} invitations. "
            "Send it again tomorrow."
        )
    return None


@transaction.atomic
def invite(representative, numbers):
    """Send an invitation SMS to each number that can be invited.

    Returns ``(invited, refused)``; each refused number is recorded with its
    reason. Nobody becomes an agent until they accept.
    """
    invited, refused = [], []
    day_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    sent_today = AgentInvitation.objects.filter(
        invited_by=representative.account, created_at__gte=day_start
    ).count()
    for raw in numbers:
        raw = str(raw).strip()
        phone = to_python(raw, region="KE")
        reason = _reason(representative, phone, sent_today)
        if reason:
            _refuse(representative, raw, reason, refused)
            continue
        invitation = AgentInvitation.objects.create(
            party=representative.party,
            phone_number=str(phone),
            invited_by=representative.account,
        )
        sent_today += 1
        transaction.on_commit(lambda pk=invitation.pk: _queue_sms(pk))
        invited.append(raw)
    return invited, refused


def _queue_sms(invitation_id):
    from results.tasks import send_agent_invitation

    send_agent_invitation.delay(invitation_id)


def invitation_message(invitation):
    return (
        f"Kura Zetu: {invitation.party.name} invited you to be its agent. "
        f"Open the app to accept: {settings.AGENT_INVITATION_URL}"
    )


def send_invitation_sms(invitation_id):
    invitation = AgentInvitation.objects.select_related("party").get(pk=invitation_id)
    if invitation.sms_sent_at or invitation.status != AgentInvitation.OPEN:
        return
    sms_gateway().send(invitation.phone_number, invitation_message(invitation))
    invitation.sms_sent_at = timezone.now()
    invitation.save(update_fields=["sms_sent_at"])


def open_invitations(account):
    """Unanswered, unexpired invitations to this account's verified number."""
    if not account.is_phone_verified:
        return AgentInvitation.objects.none()
    return AgentInvitation.objects.filter(
        phone_number=str(account.phone_number),
        status=AgentInvitation.OPEN,
        created_at__gte=timezone.now() - timedelta(days=INVITATION_DAYS),
    ).select_related("party")


@transaction.atomic
def answer(account, invitation_id, accept):
    """Accept or decline one of the account's open invitations."""
    invitation = (
        open_invitations(account).select_for_update().filter(pk=invitation_id).first()
    )
    if invitation is None:
        raise InvitationError("This invitation is no longer open.")
    if accept:
        existing = active_agent(account)
        if existing and existing.party_id != invitation.party_id:
            raise InvitationError(
                "You are an agent of another party. That party must revoke you first."
            )
        if ReviewerGrant.objects.filter(
            account=account, status=ReviewerGrant.APPROVED
        ).exists():
            raise InvitationError("A reviewer cannot also be a party agent.")
        if not existing:
            ApprovedAgent.objects.create(
                account=account,
                party=invitation.party,
                registered_by=invitation.invited_by,
            )
    invitation.status = AgentInvitation.ACCEPTED if accept else AgentInvitation.DECLINED
    invitation.answered_at = timezone.now()
    invitation.account = account
    invitation.save(update_fields=["status", "answered_at", "account"])
    return invitation


def revoke(representative, agent_id):
    """Revoke one of the representative's own party's agents."""
    agent = ApprovedAgent.objects.get(
        pk=agent_id, party=representative.party, revoked_at__isnull=True
    )
    agent.revoked_at = timezone.now()
    agent.save(update_fields=["revoked_at"])
    # The agent's tagged uploads are no longer shown.
    cache.delete_many(
        [
            station_results_cache_key(race, code)
            for code, race in ResultUpload.objects.filter(
                added_by=agent.account
            ).values_list("polling_station__code", "race")
        ]
    )
    return agent


def tagged_uploads(station, race_key, confirmed):
    """Countable current uploads from approved agents whose tally is not
    confirmed, oldest first."""
    confirmed_keys = {
        (tuple(sorted(t["votes"].items())), t["rejected"], t["disputed"])
        for t in confirmed
    }
    agents = ApprovedAgent.objects.filter(revoked_at__isnull=True).values("account_id")
    uploads = ResultUpload.objects.filter(
        polling_station=station,
        race=race_key,
        is_current=True,
        agrees_with__isnull=True,
        added_by__in=agents,
    ).order_by("created_at", "pk")
    return [
        upload
        for upload in uploads
        if upload.countable
        and (
            tuple(sorted(upload.votes.items())),
            upload.rejected_votes,
            upload.disputed_votes,
        )
        not in confirmed_keys
    ]
