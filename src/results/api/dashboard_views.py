"""A custom dashboard's results, limited to its race and area."""

from django.http import Http404, HttpResponse

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import WEB_AND_NATIVE_AUTHENTICATION
from results import agents, review
from results.api.agreement_views import _without_metadata
from results.dashboard_access import active_dashboard, may_manage, may_onboard
from results.dashboard_results import (
    activity,
    area_shapes,
    dashboard_payload,
    evidence_upload,
    station_rows,
    station_uploads,
)
from results.models import ReviewerGrant


class DashboardView(APIView):
    authentication_classes = WEB_AND_NATIVE_AUTHENTICATION
    permission_classes = [IsAuthenticated]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class DashboardContextView(DashboardView):
    """Which results view the signed-in person gets."""

    def get(self, request):
        dashboard = active_dashboard(request.user)
        return Response(
            {
                "dashboard": (
                    {
                        "id": dashboard.pk,
                        "name": dashboard.title,
                        "kind": dashboard.kind,
                    }
                    if dashboard
                    else None
                ),
                "manage_url": (
                    f"/ui/dashboards/{dashboard.pk}/access/"
                    if dashboard and may_manage(request.user, dashboard)
                    else None
                ),
                "onboarding_url": (
                    "/ui/dashboards/onboarding/" if may_onboard(request.user) else None
                ),
                "reviews_url": (
                    "/ui/review/"
                    if request.user.is_staff or review.is_reviewer(request.user)
                    else None
                ),
                "agents_url": (
                    "/ui/agents/" if agents.representative_of(request.user) else None
                ),
                "reviewer_applications": (
                    ReviewerGrant.objects.filter(
                        status=ReviewerGrant.APPLIED,
                        account__active=True,
                        account__is_phone_verified=True,
                    ).count()
                    if request.user.is_staff
                    else None
                ),
            }
        )


class DashboardListView(DashboardView):
    """The dashboards this person can open."""

    def get(self, request):
        dashboard = active_dashboard(request.user)
        return Response(
            {
                "dashboards": (
                    [
                        {
                            "id": dashboard.pk,
                            "name": dashboard.title,
                            "kind": dashboard.kind,
                            "url": "/ui/dashboards/user/",
                        }
                    ]
                    if dashboard
                    else []
                )
            }
        )


class DashboardResultsView(DashboardView):
    build = staticmethod(dashboard_payload)

    def get(self, request):
        dashboard = active_dashboard(request.user)
        if dashboard is None:
            raise Http404
        try:
            pk = (
                int(request.query_params["id"])
                if "id" in request.query_params
                else None
            )
        except ValueError:
            raise Http404
        return Response(self.build(dashboard, request.query_params.get("area"), pk))


class DashboardStationsView(DashboardResultsView):
    """The polling stations inside one area of the dashboard."""

    build = staticmethod(station_rows)


class DashboardShapesView(DashboardResultsView):
    """The map outlines of the areas inside one area of the dashboard."""

    build = staticmethod(area_shapes)


class DashboardActivityView(DashboardView):
    """Contested stations and the latest uploads across the dashboard area."""

    def get(self, request):
        dashboard = active_dashboard(request.user)
        if dashboard is None:
            raise Http404
        try:
            limit = min(max(int(request.query_params.get("limit", 5)), 1), 50)
        except ValueError:
            raise Http404
        return Response(activity(dashboard, limit))


class DashboardUploadsView(DashboardView):
    """The uploads at one station of the dashboard, read only."""

    def get(self, request):
        dashboard = active_dashboard(request.user)
        if dashboard is None:
            raise Http404
        try:
            pk = int(request.query_params["id"])
        except (KeyError, ValueError):
            raise Http404
        return Response(station_uploads(dashboard, pk))


class DashboardUploadPhotoView(DashboardView):
    """An upload's form photo, copied without its metadata."""

    def get(self, request, upload_id):
        dashboard = active_dashboard(request.user)
        if dashboard is None:
            raise Http404
        upload = evidence_upload(dashboard, upload_id)
        return HttpResponse(_without_metadata(upload), content_type="image/jpeg")
