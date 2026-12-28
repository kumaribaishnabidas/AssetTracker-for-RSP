from rest_framework import viewsets
from .serializers import (
    DepartmentSerializer,
    EmployeeProfileSerializer,
    AssetSerializer,
    AssetLogSerializer,
    TransferRequestSerializer,
    ConsumableSerializer,
    NotificationSerializer,
    LoginOTPSerializer,
)

from .models import (
    Asset, AssetLog, Department, EmployeeProfile, TransferRequest, Consumable, Notification, LoginOTP
)

# Base viewset with common configuration
class BaseModelViewSet(viewsets.ModelViewSet):
    authentication_classes = [SessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

# Role-based permission mixin
class RoleBasedPermissionMixin:
    permission_classes = []

class DepartmentViewSet(BaseModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer

class EmployeeProfileViewSet(BaseModelViewSet):
    queryset = EmployeeProfile.objects.all()
    serializer_class = EmployeeProfileSerializer

class AssetViewSet(BaseModelViewSet):
    queryset = Asset.objects.all()
    serializer_class = AssetSerializer

class AssetLogViewSet(BaseModelViewSet):
    queryset = AssetLog.objects.all()
    serializer_class = AssetLogSerializer

class TransferRequestViewSet(BaseModelViewSet):
    queryset = TransferRequest.objects.all()
    serializer_class = TransferRequestSerializer

class ConsumableViewSet(BaseModelViewSet):
    queryset = Consumable.objects.all()
    serializer_class = ConsumableSerializer

class NotificationViewSet(BaseModelViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer

class LoginOTPViewSet(BaseModelViewSet):
    queryset = LoginOTP.objects.all()
    serializer_class = LoginOTPSerializer
