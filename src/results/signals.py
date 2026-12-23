"""Keep each account's role in step with the approved-agent list."""

from django.contrib.auth import get_user_model
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from results.models import ApprovedAgent


@receiver([post_save, post_delete], sender=ApprovedAgent)
def sync_agent_role(sender, instance, **kwargs):
    """An account is a party agent exactly while it has an approval that is
    not revoked; losing it makes the account a voter again."""
    account = instance.account
    approved = ApprovedAgent.objects.filter(
        account=account, revoked_at__isnull=True
    ).exists()
    accounts = get_user_model().objects.filter(pk=account.pk)
    if approved:
        accounts.update(role="party_agent")
    else:
        accounts.filter(role="party_agent").update(role="voter")
    # A later save of this same object must not write the old role back.
    account.role = accounts.values_list("role", flat=True).first() or account.role
