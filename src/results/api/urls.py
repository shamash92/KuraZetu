from django.urls import path

from results.api import agent_views, notification_views, review_views
from results.api.agreement_views import (
    AgreementView,
    SharedPhotoView,
    StationUploadsView,
)
from results.api.county_views import CountyTotalResultsAPIView
from results.api.dashboard_access_views import (
    DashboardCreateView,
    DashboardDetailView,
    DashboardMembersView,
    DashboardOptionsView,
    DashboardPermissionView,
)
from results.api.dashboard_views import (
    DashboardActivityView,
    DashboardContextView,
    DashboardListView,
    DashboardResultsView,
    DashboardShapesView,
    DashboardStationsView,
    DashboardUploadPhotoView,
    DashboardUploadsView,
)
from results.api.national_views import TotalPresResultsAPIView
from results.api.reading_views import (
    AgreeAfterReadingView,
    MarkedPhotoView,
    ReadPhotoView,
    ReadResultView,
)
from results.api.upload_views import ResultUploadPhotoView, ResultUploadView
from results.api.views import (
    PollingCenterGovernorResultsAPIView,
    PollingCenterMCAResultsAPIView,
    PollingCenterMpResultsAPIView,
    PollingCenterPresidentialResultsAPIView,
    PollingCenterSenatorResultsAPIView,
    PollingCenterWomenRepResultsAPIView,
    PollingStationCandidatesListAPIView,
    PollingStationLevelResultsAPIView,
    PollingStationPresidentialResultsAPIView,
)

urlpatterns = [
    path(
        "notifications/",
        notification_views.NotificationsView.as_view(),
        name="notifications",
    ),
    path(
        "notifications/settings/",
        notification_views.PreferencesView.as_view(),
        name="notification-settings",
    ),
    path("agents/", agent_views.AgentsView.as_view(), name="party-agents"),
    path(
        "agents/invitations/",
        agent_views.InvitationsView.as_view(),
        name="agent-invitations",
    ),
    path(
        "agents/invitations/<int:invitation_id>/<str:answer>/",
        agent_views.AnswerView.as_view(),
        name="agent-invitation-answer",
    ),
    path(
        "agents/<int:agent_id>/revoke/",
        agent_views.RevokeView.as_view(),
        name="party-agent-revoke",
    ),
    path("review/", review_views.HomeView.as_view(), name="review-home"),
    path("review/apply/", review_views.ApplyView.as_view(), name="review-apply"),
    path("review/next/", review_views.NextView.as_view(), name="review-next"),
    path("review/queue/", review_views.QueueView.as_view(), name="review-queue"),
    path("review/mine/", review_views.MineView.as_view(), name="review-mine"),
    path("review/stats/", review_views.StatsView.as_view(), name="review-stats"),
    path(
        "review/applications/",
        review_views.ApplicationsView.as_view(),
        name="review-applications",
    ),
    path(
        "review/applications/decide/",
        review_views.DecideView.as_view(),
        name="review-applications-decide",
    ),
    path(
        "review/items/<int:item_id>/",
        review_views.ItemView.as_view(),
        name="review-item",
    ),
    path(
        "review/items/<int:item_id>/photo/",
        review_views.ItemPhotoView.as_view(),
        name="review-item-photo",
    ),
    path(
        "review/items/<int:item_id>/earlier-photo/",
        review_views.EarlierPhotoView.as_view(),
        name="review-item-earlier-photo",
    ),
    path(
        "review/items/<int:item_id>/reading/",
        review_views.ReadingView.as_view(),
        name="review-item-reading",
    ),
    path(
        "review/items/<int:item_id>/skip/",
        review_views.SkipView.as_view(),
        name="review-item-skip",
    ),
    path(
        "review/items/<int:item_id>/history/",
        review_views.HistoryView.as_view(),
        name="review-item-history",
    ),
    path(
        "review/items/<int:item_id>/differences/",
        review_views.DifferencesView.as_view(),
        name="review-item-differences",
    ),
    path("dashboard/", DashboardContextView.as_view(), name="dashboard-context"),
    path("dashboard/list/", DashboardListView.as_view(), name="dashboard-list"),
    path(
        "dashboard/results/", DashboardResultsView.as_view(), name="dashboard-results"
    ),
    path(
        "dashboard/stations/",
        DashboardStationsView.as_view(),
        name="dashboard-stations",
    ),
    path(
        "dashboard/activity/",
        DashboardActivityView.as_view(),
        name="dashboard-activity",
    ),
    path("dashboard/shapes/", DashboardShapesView.as_view(), name="dashboard-shapes"),
    path(
        "dashboard/uploads/", DashboardUploadsView.as_view(), name="dashboard-uploads"
    ),
    path(
        "dashboard/uploads/<uuid:upload_id>/photo/",
        DashboardUploadPhotoView.as_view(),
        name="dashboard-upload-photo",
    ),
    path(
        "dashboard-access/permission/",
        DashboardPermissionView.as_view(),
        name="dashboard-access-permission",
    ),
    path(
        "dashboard-access/",
        DashboardCreateView.as_view(),
        name="dashboard-access-create",
    ),
    path(
        "dashboard-access/options/",
        DashboardOptionsView.as_view(),
        name="dashboard-access-options",
    ),
    path(
        "dashboard-access/<int:pk>/",
        DashboardDetailView.as_view(),
        name="dashboard-access-detail",
    ),
    path(
        "dashboard-access/<int:pk>/members/",
        DashboardMembersView.as_view(),
        name="dashboard-access-members",
    ),
    path(
        "dashboard-access/<int:pk>/members/<int:member_id>/",
        DashboardMembersView.as_view(),
        name="dashboard-access-member",
    ),
    path(
        "polling-center/<int:ward_number>/<str:polling_center_code>/presidential/",
        PollingCenterPresidentialResultsAPIView.as_view(),
        name="presidential-results",
    ),
    path(
        "polling-center/<int:ward_number>/<str:polling_center_code>/governor/",
        PollingCenterGovernorResultsAPIView.as_view(),
        name="governor-results",
    ),
    path(
        "polling-center/<int:ward_number>/<str:polling_center_code>/senator/",
        PollingCenterSenatorResultsAPIView.as_view(),
        name="senator-results",
    ),
    path(
        "polling-center/<int:ward_number>/<str:polling_center_code>/women-rep/",
        PollingCenterWomenRepResultsAPIView.as_view(),
        name="women-rep-results",
    ),
    path(
        "polling-center/<int:ward_number>/<str:polling_center_code>/mp/",
        PollingCenterMpResultsAPIView.as_view(),
        name="mp-results",
    ),
    path(
        "polling-center/<int:ward_number>/<str:polling_center_code>/mca/",
        PollingCenterMCAResultsAPIView.as_view(),
        name="mca-results",
    ),
    path(
        "total-votes/presidential/",
        TotalPresResultsAPIView.as_view(),
        name="total-votes",
    ),
    path(
        "county/<str:level>/",
        CountyTotalResultsAPIView.as_view(),
        name="county-presidential-results",
    ),
    path(
        "polling-station/<str:polling_station_code>/presidential/",
        PollingStationPresidentialResultsAPIView.as_view(),
        name="polling-station-presidential-results",
    ),
    path(
        "polling-station/<str:polling_station_code>/results/<str:level>/",
        PollingStationLevelResultsAPIView.as_view(),
        name="polling-station-level-results",
    ),
    path(
        "polling-station/aspirants/<str:polling_station_code>/<str:level>/",
        PollingStationCandidatesListAPIView.as_view(),
        name="polling-station-candidates-list",
    ),
    path("uploads/", ResultUploadView.as_view(), name="result-uploads"),
    path(
        "read/",
        ReadPhotoView.as_view(),
        name="result-photo-reading",
    ),
    path(
        "read/<uuid:check_id>/",
        ReadResultView.as_view(),
        name="result-photo-reading-result",
    ),
    path(
        "read/<uuid:check_id>/agree/",
        AgreeAfterReadingView.as_view(),
        name="result-photo-agree",
    ),
    path(
        "read/<uuid:check_id>/marked-photo/",
        MarkedPhotoView.as_view(),
        name="result-photo-marked",
    ),
    path(
        "uploads/<uuid:upload_id>/photo/",
        ResultUploadPhotoView.as_view(),
        name="result-upload-photo",
    ),
    path(
        "uploads/<uuid:upload_id>/photo/full/",
        ResultUploadPhotoView.as_view(full=True),
        name="result-upload-photo-full",
    ),
    path(
        "polling-station/<str:polling_station_code>/uploads/<str:level>/",
        StationUploadsView.as_view(),
        name="polling-station-uploads",
    ),
    path(
        "uploads/<uuid:upload_id>/shared-photo/",
        SharedPhotoView.as_view(),
        name="result-upload-shared-photo",
    ),
    path("agreements/", AgreementView.as_view(), name="result-agreements"),
]
