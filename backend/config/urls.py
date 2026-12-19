from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.accounts.views import (
    ChangePasswordView,
    DelegationViewSet,
    LoginView,
    LogoutView,
    MeView,
    OtpRequestView,
    OtpVerifyView,
    RefreshView,
    RegistrationRequestViewSet,
    TelegramLinkView,
    TelegramLoginView,
    UserViewSet,
    VerifyView,
)
from apps.audit.views import AuditEntryViewSet
from apps.core.views import HealthView, PlatformSettingsView, RolesView
from apps.organization.views import DirectionViewSet, MahallaViewSet, TelegramGroupViewSet
from apps.tasks.views import DashboardView, ExtensionRequestViewSet, InboxDocumentViewSet, TaskViewSet

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("delegations", DelegationViewSet, basename="delegation")
router.register("registration-requests", RegistrationRequestViewSet, basename="registration-request")
router.register("directions", DirectionViewSet, basename="direction")
router.register("mahallas", MahallaViewSet, basename="mahalla")
router.register("groups", TelegramGroupViewSet, basename="group")
router.register("tasks", TaskViewSet, basename="task")
router.register("extension-requests", ExtensionRequestViewSet, basename="extension-request")
router.register("inbox", InboxDocumentViewSet, basename="inbox")
router.register("audit", AuditEntryViewSet, basename="audit")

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

api_v1 = [
    path("auth/", include(auth_patterns)),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("settings/", PlatformSettingsView.as_view(), name="settings"),
    path("roles/", RolesView.as_view(), name="roles"),
    path("health/", HealthView.as_view(), name="health"),
    path("", include(router.urls)),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
