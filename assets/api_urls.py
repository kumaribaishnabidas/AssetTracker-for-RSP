"""Versioned REST API routes (`/api/v1/`)."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .api_views import (
    AssetLogViewSet,
    AssetViewSet,
    BulkAssetImportView,
    ConsumableViewSet,
    CustomAuthToken,
    VerifyAuthTokenOTP,
    DashboardStatsView,
    MaintenanceOverviewView,
    ReportsOverviewView,
    ReactRegistrationView,
    CurrentProfileView,
    PasskeyRegistrationOptions,
    PasskeyRegistrationVerify,
    PasskeyLoginOptions,
    PasskeyLoginVerify,
    DepartmentViewSet,
    EmployeeProfileViewSet,
    NotificationViewSet,
    RealtimeEventsView,
    TransferRequestViewSet,
)

router = DefaultRouter()
router.register(r"assets", AssetViewSet, basename="api-asset")
router.register(r"asset-logs", AssetLogViewSet, basename="api-asset-log")
router.register(r"departments", DepartmentViewSet, basename="api-department")
router.register(r"employees", EmployeeProfileViewSet, basename="api-employee")
router.register(r"transfer-requests", TransferRequestViewSet, basename="api-transfer-request")
router.register(r"consumables", ConsumableViewSet, basename="api-consumable")
router.register(r"notifications", NotificationViewSet, basename="api-notification")

urlpatterns = [
    path("auth/register/", ReactRegistrationView.as_view(), name="api-register"),
    path("profile/me/", CurrentProfileView.as_view(), name="api-current-profile"),
    path("auth/passkey/register/options/", PasskeyRegistrationOptions.as_view(), name="api-passkey-register-options"),
    path("auth/passkey/register/verify/", PasskeyRegistrationVerify.as_view(), name="api-passkey-register-verify"),
    path("auth/passkey/login/options/", PasskeyLoginOptions.as_view(), name="api-passkey-login-options"),
    path("auth/passkey/login/verify/", PasskeyLoginVerify.as_view(), name="api-passkey-login-verify"),
    path("auth/token/", CustomAuthToken.as_view(), name="api-token-auth"),
    path("auth/token/verify/", VerifyAuthTokenOTP.as_view(), name="api-token-verify"),
    path("dashboard/stats/", DashboardStatsView.as_view(), name="api-dashboard-stats"),
    path("maintenance/overview/", MaintenanceOverviewView.as_view(), name="api-maintenance-overview"),
    path("assets/import/", BulkAssetImportView.as_view(), name="api-assets-import"),
    path("reports/overview/", ReportsOverviewView.as_view(), name="api-reports-overview"),
    path("realtime/events/", RealtimeEventsView.as_view(), name="api-realtime-events"),
    path("", include(router.urls)),
]
