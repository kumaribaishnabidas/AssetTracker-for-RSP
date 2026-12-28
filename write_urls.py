from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .viewsets import (
    DepartmentViewSet,
    EmployeeProfileViewSet,
    AssetViewSet,
    AssetLogViewSet,
    TransferRequestViewSet,
    ConsumableViewSet,
    NotificationViewSet,
    LoginOTPViewSet
)

router = DefaultRouter()
router.register(r departments, DepartmentViewSet)
router.register(remployees, EmployeeProfileViewSet)
router.register(rassets, AssetViewSet)
router.register(rasset-logs, AssetLogViewSet)
router.register(rtransfer-requests, TransferRequestViewSet)
router.register(rconsumables, ConsumableViewSet)
router.register(rnotifications, NotificationViewSet)
router.register(rlogin-otps, LoginOTPViewSet)

urlpatterns = [
    path(, include(router.urls)),
 path(api/v1/, include((router.urls, api))),
]

