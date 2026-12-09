"""A person's notifications and what they have switched off."""

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import WEB_AND_NATIVE_AUTHENTICATION
from results import notifications
from results.models import Notification, NotificationPreference

LEVEL_ORDER = {Notification.CONFIRMED: 0, Notification.SOFT: 1, "": 1}


class NotificationsView(APIView):
    """Newest first, confirmed alerts above soft ones. A soft alert that a
    reviewer withdrew is shown for a day."""

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = list(notifications.for_account(request.user)[:100])
        withdrawn = {
            row.key.rsplit(":", 1)[0]
            for row in rows
            if row.level == Notification.WITHDRAWN
        }
        shown = [
            {
                "id": row.pk,
                "kind": row.kind,
                "level": row.level,
                "text": row.text,
                "at": row.created_at,
                "station": row.polling_station.code if row.polling_station_id else None,
                "race": row.race,
                "withdrawn": row.key.rsplit(":", 1)[0] in withdrawn
                and row.level == Notification.SOFT,
            }
            for row in rows
            if row.level != Notification.WITHDRAWN
        ]
        shown.sort(key=lambda row: LEVEL_ORDER.get(row["level"], 1))
        return Response(shown)


class PreferencesView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]
    FIELDS = ("stations", "milestones", "alerts")

    def get(self, request):
        preference, _ = NotificationPreference.objects.get_or_create(
            account=request.user
        )
        return Response({field: getattr(preference, field) for field in self.FIELDS})

    def post(self, request):
        preference, _ = NotificationPreference.objects.get_or_create(
            account=request.user
        )
        for field in self.FIELDS:
            if isinstance(request.data.get(field), bool):
                setattr(preference, field, request.data[field])
        preference.save()
        return Response({field: getattr(preference, field) for field in self.FIELDS})
