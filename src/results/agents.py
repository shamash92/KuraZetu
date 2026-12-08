"""Approved party agents: registered by their party's representative, and
whose uploads are shown at once with a tag until a second reading confirms
them."""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from phonenumber_field.phonenumber import to_python

from results.models import (
    ApprovedAgent,
    PartyRepresentative,
    RefusedAgentNumber,
    ResultUpload,
    ReviewerGrant,
)
from results.races import station_results_cache_key

User = get_user_model()

TAG = "Uploaded by a party agent. Not yet confirmed by someone else."


def representative_of(account):
    return PartyRepresentative.objects.filter(account=account, active=True).first()


def active_agent(account):
    return ApprovedAgent.objects.filter(
        account=account, revoked_at__isnull=True
    ).first()


@transaction.atomic
def register(representative, numbers):
    """Approve each number with a verified account as the party's agent.

    Returns ``(approved, refused)``; each refused number is recorded with
    its reason. No account is created and no message is sent.
    """
    approved, refused = [], []
    for raw in numbers:
        reason = None
        phone = to_python(str(raw).strip(), region="KE")
        account = None
        if phone is None or not phone.is_valid():
            reason = "This is not a valid phone number."
        else:
            account = User.objects.filter(
                phone_number=phone, is_phone_verified=True
            ).first()
            existing = account and active_agent(account)
            if account is None:
                reason = "No account with this verified phone number exists."
            elif existing and existing.party_id != representative.party_id:
                reason = "This number is an agent of another party."
            elif ReviewerGrant.objects.filter(
                account=account, status=ReviewerGrant.APPROVED
            ).exists():
                reason = "This account is a reviewer and cannot also be an agent."
        if reason:
            RefusedAgentNumber.objects.create(
                party=representative.party,
                phone_number=str(raw).strip(),
                reason=reason,
                submitted_by=representative.account,
            )
            refused.append({"phone": str(raw).strip(), "reason": reason})
            continue
        if not active_agent(account):
            ApprovedAgent.objects.create(
                account=account,
                party=representative.party,
                registered_by=representative.account,
            )
        approved.append(str(phone))
    return approved, refused


def nominate_reviewer(representative, raw):
    """Nominate a party reviewer by phone; a staff member approves it.
    Returns the refusal reason, or None."""
    phone = to_python(str(raw).strip(), region="KE")
    account = (
        User.objects.filter(phone_number=phone, is_phone_verified=True).first()
        if phone is not None and phone.is_valid()
        else None
    )
    if account is None:
        return "No account with this verified phone number exists."
    if active_agent(account):
        return "This account is an agent and cannot also review."
    grant = ReviewerGrant.objects.filter(account=account).first()
    if grant is not None and grant.status in (
        ReviewerGrant.APPLIED,
        ReviewerGrant.APPROVED,
    ):
        return "This account already has a reviewer grant or application."
    ReviewerGrant.objects.update_or_create(
        account=account,
        defaults={
            "party": representative.party,
            "status": ReviewerGrant.APPLIED,
            "decided_at": None,
            "decided_by": None,
        },
    )
    return None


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
