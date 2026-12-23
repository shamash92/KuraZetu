from django.db import migrations


def sync_agent_roles(apps, schema_editor):
    """Only accounts on the approved-agent list keep the party agent role;
    earlier sign-ups could pick it themselves."""
    User = apps.get_model("accounts", "User")
    ApprovedAgent = apps.get_model("results", "ApprovedAgent")
    approved = ApprovedAgent.objects.filter(revoked_at__isnull=True).values(
        "account_id"
    )
    User.objects.filter(role="party_agent").exclude(pk__in=approved).update(
        role="voter"
    )
    User.objects.filter(pk__in=approved).update(role="party_agent")


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0009_user_live_suspended_user_live_suspended_at_and_more"),
        ("results", "0032_contradicted_entries"),
    ]

    operations = [
        migrations.RunPython(sync_agent_roles, migrations.RunPython.noop),
    ]
