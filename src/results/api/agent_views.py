"""A party representative's page: invite, find and revoke the party's
agents; and the invited person's accept or decline. The page shows no agent
of another party, no upload and no device fix."""

from datetime import timedelta

from django.utils import timezone

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import WEB_AND_NATIVE_AUTHENTICATION
from accounts.models import mask_phone_number
from results import agents
from results.models import AgentInvitation, ApprovedAgent, RefusedAgentNumber


class RepresentativeView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.representative = agents.representative_of(request.user)


def _area(account):
    centre = account.polling_center
    ward = centre.ward if centre else None
    constituency = ward.constituency if ward else None
    county = constituency.county if constituency else None
    return {
        "county": {"id": county.pk, "name": county.name} if county else None,
        "constituency": (
            {"id": constituency.pk, "name": constituency.name} if constituency else None
        ),
        "ward": {"id": ward.pk, "name": ward.name} if ward else None,
    }


def _status(invitation):
    expired = invitation.created_at < timezone.now() - timedelta(
        days=agents.INVITATION_DAYS
    )
    if invitation.status == AgentInvitation.OPEN and expired:
        return "expired"
    return invitation.status


class RegisterSerializer(serializers.Serializer):
    phones = serializers.ListField(
        child=serializers.CharField(max_length=32), min_length=1, max_length=500
    )


class AgentsView(RepresentativeView):
    def get(self, request):
        if self.representative is None:
            return Response({"representative": False})
        found = (
            ApprovedAgent.objects.filter(
                party=self.representative.party, revoked_at__isnull=True
            )
            .select_related("account__polling_center__ward__constituency__county")
            .order_by("-registered_at")
        )
        q = request.query_params.get("q", "").strip()
        if q:
            found = found.filter(account__phone_number__contains=q)
        for level, path in (
            ("county", "account__polling_center__ward__constituency__county_id"),
            ("constituency", "account__polling_center__ward__constituency_id"),
            ("ward", "account__polling_center__ward_id"),
        ):
            if request.query_params.get(level):
                found = found.filter(**{path: request.query_params[level]})
        invitations = (
            AgentInvitation.objects.filter(party=self.representative.party)
            .exclude(status=AgentInvitation.ACCEPTED)
            .order_by("-created_at")[:100]
        )
        refused = RefusedAgentNumber.objects.filter(
            party=self.representative.party
        ).order_by("-submitted_at")[:100]
        return Response(
            {
                "representative": True,
                "party": self.representative.party.name,
                "agents": [
                    {
                        "id": agent.pk,
                        "phone": str(agent.account.phone_number),
                        "registered_at": agent.registered_at,
                        **_area(agent.account),
                    }
                    for agent in found[:500]
                ],
                "invitations": [
                    {
                        "phone": mask_phone_number(i.phone_number),
                        "status": _status(i),
                        "at": i.answered_at or i.created_at,
                    }
                    for i in invitations
                ],
                "refused": [
                    {
                        "phone": mask_phone_number(r.phone_number),
                        "reason": r.reason,
                        "at": r.submitted_at,
                    }
                    for r in refused
                ],
            }
        )

    def post(self, request):
        if self.representative is None:
            return Response(status=status.HTTP_403_FORBIDDEN)
        data = RegisterSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invited, refused = agents.invite(
            self.representative, data.validated_data["phones"]
        )
        # These numbers belong to people who are not yet this party's agents.
        for row in refused:
            row["phone"] = mask_phone_number(row["phone"])
        return Response(
            {"invited": [mask_phone_number(p) for p in invited], "refused": refused}
        )


class RevokeView(RepresentativeView):
    def post(self, request, agent_id):
        if self.representative is None:
            return Response(status=status.HTTP_403_FORBIDDEN)
        try:
            agents.revoke(self.representative, agent_id)
        except ApprovedAgent.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)


class InvitationsView(APIView):
    """The open agent invitations to the signed-in account's verified number."""

    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {
                "invitations": [
                    {"id": i.pk, "party": i.party.name}
                    for i in agents.open_invitations(request.user)
                ]
            }
        )


class AnswerView(InvitationsView):
    def post(self, request, invitation_id, answer):
        if answer not in ("accept", "decline"):
            return Response(status=status.HTTP_404_NOT_FOUND)
        try:
            agents.answer(request.user, invitation_id, accept=answer == "accept")
        except agents.InvitationError as problem:
            return Response(
                {"code": "invitation_closed", "error": str(problem)},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
