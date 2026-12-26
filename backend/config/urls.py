from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.accounts.views import (
    AccessRoleViewSet,
    ChangePasswordView,
    DelegationViewSet,
    LoginView,
    LogoutView,
    MeView,
    OtpRequestView,
    OtpVerifyView,
    PermissionCatalogueView,
    RefreshView,
    RegistrationRequestViewSet,
    TelegramLinkView,
    TelegramLoginView,
    UserViewSet,
    VerifyView,
)
from apps.ai.views import AIReportViewSet, AISettingsView, AIUsageView
from apps.audit.views import AuditEntryViewSet
from apps.bot.views import (
    BotTaskCreateView,
    BotTaskOptionsView,
    BotUserView,
    GroupLinkView,
    GroupMemberSyncView,
    GroupOpenTasksView,
    GroupSubmitView,
    GroupSyncView,
    GroupTextView,
    GroupUploadView,
    NotificationViewSet,
)
from apps.core.views import HealthView, PlatformSettingsView, SystemInfoView
from apps.monitoring.views import (
    ConfirmQuantityView,
    GroupConfirmView,
    GroupIntakeView,
    GroupRatingView,
    MarkProtocolView,
    PortfolioView,
    ProtocolDecisionView,
    RatingView,
    RouteView,
    TaskMonitoringView,
)
from apps.organization.views import DirectionViewSet, MahallaViewSet, OrganizationViewSet, TelegramGroupViewSet
from apps.tasks.files import FileDownloadView
from apps.tasks.review_views import ArchiveViewSet, StatsView, SubmissionViewSet, TaskBatchViewSet
from apps.tasks.views import DashboardView, ExtensionRequestViewSet, InboxDocumentViewSet, TaskViewSet

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("roles", AccessRoleViewSet, basename="role")
router.register("delegations", DelegationViewSet, basename="delegation")
router.register("registration-requests", RegistrationRequestViewSet, basename="registration-request")
router.register("directions", DirectionViewSet, basename="direction")
router.register("mahallas", MahallaViewSet, basename="mahalla")
router.register("organizations", OrganizationViewSet, basename="organization")
router.register("batches", TaskBatchViewSet, basename="batch")
router.register("submissions", SubmissionViewSet, basename="submission")
router.register("archive", ArchiveViewSet, basename="archive")
router.register("reports", AIReportViewSet, basename="report")
router.register("groups", TelegramGroupViewSet, basename="group")
router.register("tasks", TaskViewSet, basename="task")
router.register("extension-requests", ExtensionRequestViewSet, basename="extension-request")
router.register("inbox", InboxDocumentViewSet, basename="inbox")
router.register("audit", AuditEntryViewSet, basename="audit")
router.register("notifications", NotificationViewSet, basename="notification")

auth_patterns = [
    path("otp/request/", OtpRequestView.as_view(), name="otp-request"),
    path("otp/verify/", OtpVerifyView.as_view(), name="otp-verify"),
    path("telegram/", TelegramLoginView.as_view(), name="telegram-login"),
    path("telegram/link/", TelegramLinkView.as_view(), name="telegram-link"),
    path("login/", LoginView.as_view(), name="login"),
    path("refresh/", RefreshView.as_view(), name="token-refresh"),
    path("verify/", VerifyView.as_view(), name="token-verify"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", MeView.as_view(), name="me"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
]

bot_patterns = [
    path("groups/sync/", GroupSyncView.as_view(), name="bot-group-sync"),
    path("groups/members/", GroupMemberSyncView.as_view(), name="bot-group-member"),
    path("groups/upload/", GroupUploadView.as_view(), name="bot-group-upload"),
    path("groups/text/", GroupTextView.as_view(), name="bot-group-text"),
    path("groups/open-tasks/", GroupOpenTasksView.as_view(), name="bot-group-open-tasks"),
    path("groups/link/", GroupLinkView.as_view(), name="bot-group-link"),
    path("groups/route/", RouteView.as_view(), name="bot-group-route"),
    path("groups/intake/", GroupIntakeView.as_view(), name="bot-group-intake"),
    path("groups/confirm/", GroupConfirmView.as_view(), name="bot-group-confirm"),
    path("groups/rating/", GroupRatingView.as_view(), name="bot-group-rating"),
    path("groups/submit/", GroupSubmitView.as_view(), name="bot-group-submit"),
    path("tasks/", BotTaskCreateView.as_view(), name="bot-task-create"),
    path("users/<str:telegram_id>/task-options/", BotTaskOptionsView.as_view(), name="bot-task-options"),
    path("users/<str:telegram_id>/", BotUserView.as_view(), name="bot-user"),
]

api_v1 = [
    path("auth/", include(auth_patterns)),
    path("bot/", include(bot_patterns)),
    path("tasks/<uuid:pk>/monitoring/", TaskMonitoringView.as_view(), name="task-monitoring"),
    path("tasks/<uuid:pk>/confirm-quantity/", ConfirmQuantityView.as_view(), name="task-confirm-quantity"),
    path("tasks/<uuid:pk>/protocol/", MarkProtocolView.as_view(), name="task-protocol"),
    path("tasks/<uuid:pk>/protocol-decision/", ProtocolDecisionView.as_view(), name="task-protocol-decision"),
    path("tasks/<uuid:pk>/portfolio/", PortfolioView.as_view(), name="task-portfolio"),
    path("rating/", RatingView.as_view(), name="rating"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("stats/", StatsView.as_view(), name="stats"),
    path("ai/settings/", AISettingsView.as_view(), name="ai-settings"),
    path("ai/usage/", AIUsageView.as_view(), name="ai-usage"),
    path("settings/", PlatformSettingsView.as_view(), name="settings"),
    path("permissions/", PermissionCatalogueView.as_view(), name="permissions"),
    path("system/info/", SystemInfoView.as_view(), name="system-info"),
    path("health/", HealthView.as_view(), name="health"),
    path("files/<str:token>/", FileDownloadView.as_view(), name="file-download"),
    path("", include(router.urls)),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
