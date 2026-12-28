"""DRF API views for AssetTrack (mounted at `/api/v1/`)."""
import json
import time

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.serializers import AuthTokenSerializer
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import (
    Asset,
    AssetLog,
    Consumable,
    Department,
    EmployeeProfile,
    Notification,
    TransferRequest,
)
from .serializers import (
    AssetLogSerializer,
    AssetSerializer,
    ConsumableSerializer,
    DepartmentSerializer,
    EmployeeProfileSerializer,
    NotificationSerializer,
    TransferRequestSerializer,
)


def user_role(user):
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser:
        return "ADMIN"
    try:
        return user.profile.role
    except EmployeeProfile.DoesNotExist:
        return None


def is_admin(user):
    return user_role(user) == "ADMIN"


def is_staff_or_admin(user):
    return user_role(user) in {"ADMIN", "STAFF"}


class IsAdminOrStaff(BasePermission):
    """Authenticated users can read; ADMIN/STAFF can write; ADMIN can delete."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        if request.method == "DELETE":
            return is_admin(request.user)
        return is_staff_or_admin(request.user)

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)


class IsAdminRole(BasePermission):
    """Any authenticated user can read; only ADMIN can write."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return is_admin(request.user)


class BaseModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, IsAdminOrStaff]


# ── Assets ──────────────────────────────────────────────────────────────────
class AssetViewSet(BaseModelViewSet):
    serializer_class = AssetSerializer
    lookup_field = "asset_id"

    def get_queryset(self):
        qs = Asset.objects.select_related("department").order_by("-created_at")
        params = self.request.query_params
        if params.get("department"):
            qs = qs.filter(department_id=params["department"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("category"):
            qs = qs.filter(category=params["category"])
        q = (params.get("search") or "").strip()
        if q:
            qs = qs.filter(
                Q(name__icontains=q) | Q(asset_id__icontains=q) | Q(location__icontains=q)
            )
        return qs

    def perform_create(self, serializer):
        with transaction.atomic():
            asset = serializer.save()
            AssetLog.objects.create(
                asset=asset,
                action="CREATED",
                remarks="Registered via REST API",
                performed_by=self.request.user,
            )

    def perform_update(self, serializer):
        with transaction.atomic():
            old = self.get_object()
            old_status, old_location = old.status, old.location
            old_dept = old.department_id
            asset = serializer.save()
            logs = []
            if old_status != asset.status:
                logs.append(AssetLog(
                    asset=asset, action="STATUS_CHANGE",
                    remarks=f"{old_status} -> {asset.status}",
                    performed_by=self.request.user,
                ))
            if old_location != asset.location:
                logs.append(AssetLog(
                    asset=asset, action="LOCATION_CHANGE",
                    remarks=f"{old_location or '-'} -> {asset.location or '-'}",
                    performed_by=self.request.user,
                ))
            if old_dept != asset.department_id:
                logs.append(AssetLog(
                    asset=asset, action="DEPARTMENT_TRANSFER",
                    remarks=f"Department changed to {asset.department}",
                    performed_by=self.request.user,
                ))
            if asset.next_maintenance_date and asset.next_maintenance_date != old.next_maintenance_date:
                logs.append(AssetLog(
                    asset=asset, action="MAINTENANCE_SCHEDULED",
                    remarks=f"Next maintenance {asset.next_maintenance_date}",
                    performed_by=self.request.user,
                ))
            AssetLog.objects.bulk_create(logs)

    def perform_destroy(self, instance):
        if not is_admin(self.request.user):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only ADMIN users can delete assets.")
        with transaction.atomic():
            instance.soft_delete(user=self.request.user)
            AssetLog.objects.create(
                asset=instance, action="STATUS_CHANGE",
                remarks="Moved to Recycle Bin via REST API",
                performed_by=self.request.user,
            )


class AssetLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AssetLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = AssetLog.objects.select_related("asset", "performed_by")
        asset_id = self.request.query_params.get("asset")
        if asset_id:
            qs = qs.filter(asset_id=asset_id)
        return qs


# ── Departments ─────────────────────────────────────────────────────────────
class DepartmentViewSet(BaseModelViewSet):
    serializer_class = DepartmentSerializer
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get_queryset(self):
        return Department.objects.annotate(
            asset_count=Count("assets", filter=Q(assets__is_deleted=False))
        )


# ── Employees (read-only) ───────────────────────────────────────────────────
class EmployeeProfileViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EmployeeProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = EmployeeProfile.objects.select_related("user", "department")
        if not is_staff_or_admin(self.request.user):
            qs = qs.filter(user=self.request.user)
        return qs


# ── Transfers ───────────────────────────────────────────────────────────────
class TransferRequestViewSet(BaseModelViewSet):
    serializer_class = TransferRequestSerializer

    def get_queryset(self):
        qs = TransferRequest.objects.select_related(
            "asset", "from_department", "to_department",
            "requested_by", "resolved_by",
        )
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter.upper())
        return qs

    @transaction.atomic
    def perform_create(self, serializer):
        asset = serializer.validated_data["asset"]
        tr = serializer.save(
            requested_by=self.request.user,
            from_department=asset.department,
        )
        Notification.objects.create(
            category="SYSTEM",
            title="New transfer request",
            message=f"{self.request.user.username} requested to move {asset.name} ({asset.asset_id}) to {tr.to_department}.",
            asset=asset,
            dedupe_key=f"transfer-{tr.pk}",
        )

    def _resolve(self, request, pk, approve):
        if not is_admin(request.user):
            return Response(
                {"detail": "Only ADMIN users can resolve transfer requests."},
                status=status.HTTP_403_FORBIDDEN,
            )
        with transaction.atomic():
            tr = TransferRequest.objects.select_for_update().select_related("asset").filter(pk=pk).first()
            if not tr:
                return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
            if tr.status != "PENDING":
                return Response(
                    {"detail": f"Transfer request is already {tr.status}."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if approve:
                asset = tr.asset
                old_dept = asset.department
                asset.department = tr.to_department
                asset.save(update_fields=["department", "updated_at"])
                tr.status = "APPROVED"
                AssetLog.objects.create(
                    asset=asset, action="DEPARTMENT_TRANSFER",
                    remarks=f"{old_dept} -> {tr.to_department} (request #{tr.pk})",
                    performed_by=request.user,
                )
                Notification.objects.create(
                    category="SYSTEM",
                    title="Transfer approved",
                    message=f"{asset.name} ({asset.asset_id}) moved to {tr.to_department}.",
                    asset=asset,
                    dedupe_key=f"transfer-approved-{tr.pk}",
                )
            else:
                tr.status = "REJECTED"
                tr.rejection_reason = request.data.get("rejection_reason", "") or "Rejected via API"
            tr.resolved_by = request.user
            tr.resolved_at = timezone.now()
            tr.save()
        return Response(TransferRequestSerializer(tr).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._resolve(request, pk, approve=True)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._resolve(request, pk, approve=False)


# ── Consumables ─────────────────────────────────────────────────────────────
class ConsumableViewSet(BaseModelViewSet):
    serializer_class = ConsumableSerializer

    def get_queryset(self):
        qs = Consumable.objects.select_related("department").order_by("name")
        if self.request.query_params.get("low_stock"):
            qs = [c for c in qs if c.is_low_stock]
        return qs

    @action(detail=True, methods=["post"])
    def adjust(self, request, pk=None):
        if not is_staff_or_admin(request.user):
            return Response({"detail": "Not permitted."}, status=status.HTTP_403_FORBIDDEN)
        try:
            delta = float(request.data.get("delta", 0))
        except (TypeError, ValueError):
            return Response({"detail": "delta must be a number."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            item = Consumable.objects.select_for_update().filter(pk=pk).first()
            if not item:
                return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
            new_qty = float(item.quantity_on_hand) + delta
            if new_qty < 0:
                return Response(
                    {"detail": "Adjustment would make quantity negative."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            item.quantity_on_hand = new_qty
            item.save(update_fields=["quantity_on_hand", "updated_at"])
        return Response(ConsumableSerializer(item).data)


# ── Notifications ───────────────────────────────────────────────────────────
class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(
            Q(recipient__isnull=True) | Q(recipient=self.request.user)
        ).select_related("asset", "consumable")

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        notification = self.get_object()
        notification.is_read = True
        notification.save(update_fields=["is_read"])
        return Response(NotificationSerializer(notification).data)


# ── Auth Token ──────────────────────────────────────────────────────────────
class CustomAuthToken(APIView):
    """Exchange employee credentials for a DRF auth token."""

    permission_classes = [BasePermission]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = AuthTokenSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        token, _ = Token.objects.get_or_create(user=user)
        profile = getattr(user, "profile", None)
        return Response({
            "token": token.key,
            "user_id": user.pk,
            "username": user.username,
            "email": user.email,
            "employee_id": profile.employee_id if profile else None,
            "role": user_role(user),
        })


# ── Dashboard stats ─────────────────────────────────────────────────────────
class DashboardStatsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        today = timezone.now().date()
        assets = Asset.objects.all()
        agg = assets.aggregate(
            total=Count("id"),
            in_use=Count("id", filter=Q(status="IN_USE")),
            maintenance=Count("id", filter=Q(status="MAINTENANCE")),
            retired=Count("id", filter=Q(status="RETIRED")),
            transferred=Count("id", filter=Q(status="TRANSFERRED")),
            total_value=Sum("purchase_cost"),
        )
        overdue = assets.filter(next_maintenance_date__lt=today).exclude(status="RETIRED").count()
        warranty = assets.filter(
            warranty_expiry_date__gte=today,
            warranty_expiry_date__lte=today + timezone.timedelta(days=30),
        ).count()
        low_stock = sum(1 for c in Consumable.objects.all() if c.is_low_stock)
        unread = Notification.objects.filter(
            Q(recipient__isnull=True) | Q(recipient=request.user), is_read=False
        ).count()
        return Response({
            "total_assets": agg["total"] or 0,
            "by_status": {
                "IN_USE": agg["in_use"] or 0,
                "MAINTENANCE": agg["maintenance"] or 0,
                "RETIRED": agg["retired"] or 0,
                "TRANSFERRED": agg["transferred"] or 0,
            },
            "total_purchase_value": float(agg["total_value"] or 0),
            "maintenance_overdue": overdue,
            "warranty_expiring_soon": warranty,
            "low_stock_consumables": low_stock,
            "unread_notifications": unread,
            "generated_at": timezone.now().isoformat(),
        })


# ── Realtime events (Server-Sent Events) ────────────────────────────────────
def _realtime_snapshot(user):
    today = timezone.now().date()
    assets = Asset.objects.all()
    recent_logs = list(
        AssetLog.objects.select_related("asset").order_by("-timestamp")[:10].values(
            "id", "asset__asset_id", "asset__name", "action", "remarks", "timestamp"
        )
    )
    for log in recent_logs:
        log["timestamp"] = log["timestamp"].isoformat() if log["timestamp"] else None
    latest_notifications = list(
        Notification.objects.filter(
            Q(recipient__isnull=True) | Q(recipient=user), is_read=False
        ).order_by("-created_at")[:10].values("id", "category", "title", "message", "created_at")
    )
    for n in latest_notifications:
        n["created_at"] = n["created_at"].isoformat() if n["created_at"] else None
    return {
        "type": "snapshot",
        "timestamp": timezone.now().isoformat(),
        "total_assets": assets.count(),
        "assets_in_maintenance": assets.filter(status="MAINTENANCE").count(),
        "maintenance_overdue": assets.filter(next_maintenance_date__lt=today).exclude(status="RETIRED").count(),
        "low_stock_consumables": sum(1 for c in Consumable.objects.all() if c.is_low_stock),
        "pending_transfers": TransferRequest.objects.filter(status="PENDING").count(),
        "unread_notifications": Notification.objects.filter(
            Q(recipient__isnull=True) | Q(recipient=user), is_read=False
        ).count(),
        "recent_activity": recent_logs,
        "latest_notifications": latest_notifications,
    }


class RealtimeEventsView(APIView):
    """Server-Sent Events stream with live dashboard counts and activity.

    Use `?once=1` for a single JSON snapshot (useful for polling clients/tests).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.query_params.get("once") in {"1", "true", "yes"}:
            return Response(_realtime_snapshot(request.user))

        def event_stream():
            last_payload = None
            for _ in range(60):  # ~5 minutes, then client reconnects automatically
                try:
                    payload = json.dumps(_realtime_snapshot(request.user), default=str)
                except Exception:
                    payload = json.dumps({"type": "error"})
                if payload != last_payload:
                    last_payload = payload
                    yield f"event: snapshot\ndata: {payload}\n\n"
                else:
                    yield ": heartbeat\n\n"
                time.sleep(5)

        response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response
