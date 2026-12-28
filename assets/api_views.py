"""DRF API views for AssetTrack (mounted at `/api/v1/`)."""
import base64
import csv
import secrets
from decimal import Decimal, InvalidOperation
from datetime import timedelta
import json

from django.conf import settings
from django.core.validators import validate_email
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, AllowAny, BasePermission, IsAuthenticated
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from webauthn import (
    base64url_to_bytes,
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.structs import PublicKeyCredentialDescriptor

from .models import (
    Asset,
    AssetLog,
    Consumable,
    Department,
    EmployeeProfile,
    Notification,
    ScanLog,
    TransferRequest,
)
from .utils import budget_by_department_quarter, utilization_by_location, parse_bulk_upload, build_assets_from_rows, send_login_otp, verify_login_otp
from .serializers import (
    AssetLogSerializer,
    AssetSerializer,
    ConsumableSerializer,
    DepartmentSerializer,
    EmployeeProfileSerializer,
    NotificationSerializer,
    TransferRequestSerializer,
)

VALID_ASSET_STATUSES = {code for code, _ in Asset.STATUS_CHOICES}


def _csv_safe(value):
    """Neutralize spreadsheet formula injection for exported CSV cells."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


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
        dept = (params.get("department") or "").strip()
        if dept:
            if dept.isdigit():
                qs = qs.filter(department_id=int(dept))
            else:
                return qs.none()
        status_filter = (params.get("status") or "").strip().upper()
        if status_filter:
            qs = qs.filter(status=status_filter)
        category_filter = (params.get("category") or "").strip().upper()
        if category_filter:
            qs = qs.filter(category=category_filter)
        if params.get("overdue") in {"1", "true", "yes"}:
            today = timezone.now().date()
            qs = qs.filter(next_maintenance_date__lt=today).exclude(status="RETIRED")
        if params.get("warranty_expiring") in {"1", "true", "yes"}:
            today = timezone.now().date()
            qs = qs.filter(
                warranty_expiry_date__gte=today,
                warranty_expiry_date__lte=today + timezone.timedelta(days=30),
            )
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
            old = serializer.instance
            old_status = old.status
            old_location = old.location
            old_dept = old.department_id
            old_next_maint = old.next_maintenance_date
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
            if asset.next_maintenance_date and asset.next_maintenance_date != old_next_maint:
                logs.append(AssetLog(
                    asset=asset, action="MAINTENANCE_SCHEDULED",
                    remarks=f"Next maintenance {asset.next_maintenance_date}",
                    performed_by=self.request.user,
                ))
            if logs:
                AssetLog.objects.bulk_create(logs)

    def perform_destroy(self, instance):
        if not is_admin(self.request.user):
            raise PermissionDenied("Only ADMIN users can delete assets.")
        with transaction.atomic():
            instance.soft_delete(user=self.request.user)
            AssetLog.objects.create(
                asset=instance, action="STATUS_CHANGE",
                remarks="Moved to Recycle Bin via REST API",
                performed_by=self.request.user,
            )

    @action(detail=True, methods=["get"])
    def logs(self, request, asset_id=None):
        """Return activity history for a single asset."""
        asset = self.get_object()
        qs = asset.logs.select_related("asset", "performed_by").order_by("-timestamp")[:50]
        return Response(AssetLogSerializer(qs, many=True).data)

    @action(detail=False, methods=["post"], url_path="scan")
    def scan(self, request):
        asset_id = str(request.data.get("asset_id") or "").strip()
        if not asset_id:
            return Response({"detail": "asset_id is required."}, status=status.HTTP_400_BAD_REQUEST)
        asset = Asset.objects.filter(asset_id__iexact=asset_id).first()
        if not asset:
            return Response({"detail": "Asset not found."}, status=status.HTTP_404_NOT_FOUND)
        ScanLog.objects.create(asset=asset, scanned_by=request.user, method="MANUAL")
        return Response({"asset_id": asset.asset_id, "detail": "Asset scan recorded."})


    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        """Download the currently filtered asset register as a safe CSV file."""
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="assettrack-assets.csv"'
        writer = csv.writer(response)
        writer.writerow([
            "Asset ID", "Name", "Category", "Department", "Status",
            "Location", "Purchase Date", "Purchase Cost", "Depreciated Value",
            "Next Maintenance", "Warranty Expiry",
        ])
        for asset in self.get_queryset().iterator(chunk_size=500):
            writer.writerow([
                _csv_safe(asset.asset_id),
                _csv_safe(asset.name),
                _csv_safe(asset.get_category_display()),
                _csv_safe(asset.department.name if asset.department else ""),
                _csv_safe(asset.get_status_display()),
                _csv_safe(asset.location),
                _csv_safe(asset.purchase_date.isoformat() if asset.purchase_date else ""),
                _csv_safe(asset.purchase_cost if asset.purchase_cost is not None else ""),
                _csv_safe(asset.depreciated_value if asset.depreciated_value is not None else ""),
                _csv_safe(asset.next_maintenance_date.isoformat() if asset.next_maintenance_date else ""),
                _csv_safe(asset.warranty_expiry_date.isoformat() if asset.warranty_expiry_date else ""),
            ])
        return response

    @action(detail=False, methods=["post"], url_path="bulk-status")
    def bulk_status(self, request):
        """Update status for multiple selected assets in a single atomic transaction."""
        if not is_staff_or_admin(request.user):
            return Response({"detail": "Not permitted."}, status=status.HTTP_403_FORBIDDEN)
        asset_ids = request.data.get("asset_ids")
        new_status = str(request.data.get("status") or "").strip().upper()
        if not isinstance(asset_ids, list) or not asset_ids:
            return Response({"detail": "asset_ids must be a non-empty list."}, status=status.HTTP_400_BAD_REQUEST)
        if new_status not in VALID_ASSET_STATUSES:
            return Response(
                {"detail": f"Invalid status. Must be one of {sorted(VALID_ASSET_STATUSES)}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        clean_ids = [str(aid).strip() for aid in asset_ids if str(aid).strip()]
        with transaction.atomic():
            targets = list(Asset.objects.select_for_update().filter(asset_id__in=clean_ids))
            logs = []
            updated = 0
            for asset in targets:
                if asset.status == new_status:
                    continue
                old_status = asset.status
                asset.status = new_status
                asset.save(update_fields=["status", "updated_at"])
                logs.append(AssetLog(
                    asset=asset,
                    action="STATUS_CHANGE",
                    remarks=f"{old_status} -> {new_status} (bulk update)",
                    performed_by=request.user,
                ))
                updated += 1
            if logs:
                AssetLog.objects.bulk_create(logs)
        return Response({"updated": updated, "status": new_status})

    @action(detail=False, methods=["get"], url_path="recycle-bin")
    def recycle_bin(self, request):
        """List soft-deleted assets (ADMIN only)."""
        if not is_admin(request.user):
            return Response({"detail": "Only ADMIN users can view the Recycle Bin."}, status=status.HTTP_403_FORBIDDEN)
        qs = Asset.all_objects.filter(is_deleted=True).select_related("department").order_by("-deleted_at")
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, asset_id=None):
        """Restore a soft-deleted asset from the Recycle Bin (ADMIN only)."""
        if not is_admin(request.user):
            return Response({"detail": "Only ADMIN users can restore assets."}, status=status.HTTP_403_FORBIDDEN)
        with transaction.atomic():
            asset = Asset.all_objects.filter(asset_id=asset_id, is_deleted=True).first()
            if not asset:
                return Response({"detail": "Deleted asset not found."}, status=status.HTTP_404_NOT_FOUND)
            asset.restore()
            AssetLog.objects.create(
                asset=asset,
                action="STATUS_CHANGE",
                remarks="Restored from Recycle Bin via REST API",
                performed_by=request.user,
            )
        return Response(AssetSerializer(asset).data)


class AssetLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AssetLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        params = self.request.query_params
        qs = AssetLog.objects.select_related("asset", "performed_by").order_by("-timestamp")
        asset_id = params.get("asset")
        action = params.get("action")
        search = params.get("search")
        date_from = params.get("date_from")
        date_to = params.get("date_to")
        if asset_id:
            qs = qs.filter(asset__asset_id=asset_id)
        if action:
            qs = qs.filter(action=action)
        if search:
            qs = qs.filter(
                Q(asset__asset_id__icontains=search)
                | Q(asset__name__icontains=search)
                | Q(remarks__icontains=search)
                | Q(performed_by__username__icontains=search)
            )
        if date_from:
            qs = qs.filter(timestamp__date__gte=date_from)
        if date_to:
            qs = qs.filter(timestamp__date__lte=date_to)
        return qs

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="assettrack-activity.csv"'
        writer = csv.writer(response)
        writer.writerow(["Timestamp", "Asset ID", "Asset Name", "Action", "Remarks", "Performed By"])
        for log in self.get_queryset().iterator(chunk_size=500):
            writer.writerow([
                log.timestamp.isoformat(),
                _csv_safe(log.asset.asset_id),
                _csv_safe(log.asset.name),
                _csv_safe(log.get_action_display()),
                _csv_safe(log.remarks),
                _csv_safe(log.performed_by.get_full_name() if log.performed_by else "System"),
            ])
        return response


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
        if self.request.query_params.get("low_stock") in {"1", "true", "yes"}:
            qs = qs.filter(quantity_on_hand__lte=F("reorder_threshold"))
        return qs

    @action(detail=True, methods=["post"])
    def adjust(self, request, pk=None):
        if not is_staff_or_admin(request.user):
            return Response({"detail": "Not permitted."}, status=status.HTTP_403_FORBIDDEN)
        raw_delta = request.data.get("delta", 0)
        try:
            delta = Decimal(str(raw_delta))
        except (InvalidOperation, TypeError, ValueError):
            return Response({"detail": "delta must be a valid number."}, status=status.HTTP_400_BAD_REQUEST)
        if not delta.is_finite():
            return Response({"detail": "delta must be a finite number."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            item = Consumable.objects.select_for_update().filter(pk=pk).first()
            if not item:
                return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
            new_qty = item.quantity_on_hand + delta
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

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request):
        updated = self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({"updated": updated})


# ── Auth Token ──────────────────────────────────────────────────────────────
class ReactRegistrationView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        email = str(request.data.get("email") or "").strip().lower()
        first_name = str(request.data.get("first_name") or "").strip()
        last_name = str(request.data.get("last_name") or "").strip()
        password = request.data.get("password")
        confirmation = request.data.get("password_confirm")
        try:
            validate_email(email)
        except DjangoValidationError:
            return Response({"email": "Enter a valid email address."}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(password, str) or not isinstance(confirmation, str) or password != confirmation:
            return Response({"password_confirm": "Passwords must match."}, status=status.HTTP_400_BAD_REQUEST)
        if User.objects.filter(Q(username__iexact=email) | Q(email__iexact=email)).exists():
            return Response({"email": "An account with this email already exists."},
                            status=status.HTTP_400_BAD_REQUEST)
        candidate = User(username=email, email=email, first_name=first_name, last_name=last_name)
        try:
            validate_password(password, user=candidate)
        except DjangoValidationError as exc:
            return Response({"password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            candidate.set_password(password)
            candidate.save()
            profile = EmployeeProfile.objects.create(
                user=candidate,
                employee_id=f"EMP-{candidate.pk:04d}",
                role="VIEWER",
            )
        return Response({
            "detail": "Account created. Sign in with your email and password, then complete email verification.",
            "employee_id": profile.employee_id,
        }, status=status.HTTP_201_CREATED)


class CurrentProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = EmployeeProfile.objects.filter(user=request.user).select_related("department").first()
        if not profile:
            return Response({"detail": "Employee profile not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            "employee_id": profile.employee_id,
            "role": profile.role,
            "department": profile.department_id,
            "department_name": profile.department.name if profile.department else None,
            "phone": profile.phone,
            "first_name": request.user.first_name,
            "last_name": request.user.last_name,
            "email": request.user.email,
            "username": request.user.username,
            "has_passkey": profile.has_passkey,
        })

    def patch(self, request):
        profile = EmployeeProfile.objects.filter(user=request.user).first()
        if not profile:
            return Response({"detail": "Employee profile not found."}, status=status.HTTP_404_NOT_FOUND)
        allowed = {"phone", "department", "first_name", "last_name"}
        unexpected = set(request.data.keys()) - allowed
        if unexpected:
            return Response({"detail": "Only contact and profile fields can be updated."},
                            status=status.HTTP_400_BAD_REQUEST)
        phone = request.data.get("phone", profile.phone)
        first_name = request.data.get("first_name", request.user.first_name)
        last_name = request.data.get("last_name", request.user.last_name)
        if not isinstance(phone, str) or len(phone) > 15:
            return Response({"phone": "Phone must be 15 characters or fewer."},
                            status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(first_name, str) or len(first_name) > 150:
            return Response({"first_name": "First name is too long."}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(last_name, str) or len(last_name) > 150:
            return Response({"last_name": "Last name is too long."}, status=status.HTTP_400_BAD_REQUEST)
        if "department" in request.data:
            department_id = request.data.get("department")
            if department_id in (None, ""):
                profile.department = None
            else:
                try:
                    profile.department = Department.objects.get(pk=int(department_id))
                except (Department.DoesNotExist, TypeError, ValueError):
                    return Response({"department": "Select a valid department."},
                                    status=status.HTTP_400_BAD_REQUEST)
        profile.phone = phone
        request.user.first_name = first_name
        request.user.last_name = last_name
        with transaction.atomic():
            profile.save(update_fields=["phone", "department"])
            request.user.save(update_fields=["first_name", "last_name"])
        return self.get(request)


class PasskeyRegistrationOptions(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = EmployeeProfile.objects.filter(user=request.user).first()
        if not profile:
            return Response({"detail": "Employee profile not found."}, status=status.HTTP_404_NOT_FOUND)
        challenge = secrets.token_bytes(32)
        options = generate_registration_options(
            rp_id=settings.WEBAUTHN_RP_ID,
            rp_name="AssetTrack",
            user_id=request.user.pk.to_bytes(8, "big"),
            user_name=request.user.username,
            user_display_name=request.user.get_full_name() or request.user.username,
            challenge=challenge,
        )
        payload = json.loads(options_to_json(options))
        payload["challenge_token"] = signing.dumps({
            "user_id": request.user.pk,
            "challenge": base64.urlsafe_b64encode(challenge).decode().rstrip("="),
        }, salt="assets.api_passkey_registration")
        return Response(payload)


class PasskeyRegistrationVerify(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = request.data.get("challenge_token")
        credential = request.data.get("credential")
        try:
            payload = signing.loads(token, salt="assets.api_passkey_registration", max_age=300)
            if payload.get("user_id") != request.user.pk or not isinstance(credential, dict):
                raise ValueError("Invalid registration challenge.")
            profile = EmployeeProfile.objects.get(user=request.user)
            verification = verify_registration_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(payload["challenge"]),
                expected_rp_id=settings.WEBAUTHN_RP_ID,
                expected_origin=settings.WEBAUTHN_ORIGIN,
            )
            profile.webauthn_credential_id = base64.urlsafe_b64encode(
                verification.credential_id
            ).decode().rstrip("=")
            profile.webauthn_public_key = base64.urlsafe_b64encode(
                verification.credential_public_key
            ).decode().rstrip("=")
            profile.webauthn_sign_count = verification.sign_count
            profile.save(update_fields=[
                "webauthn_credential_id", "webauthn_public_key", "webauthn_sign_count"
            ])
        except Exception:
            return Response(
                {"detail": "Passkey registration could not be verified. Please try again."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"ok": True})


class PasskeyLoginOptions(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def get(self, request):
        employee_id = str(request.query_params.get("employee_id") or "").strip()
        profile = EmployeeProfile.objects.select_related("user").filter(
            employee_id__iexact=employee_id,
            user__is_active=True,
        ).exclude(webauthn_credential_id__isnull=True).exclude(webauthn_credential_id="").first()
        if not profile:
            return Response({"detail": "Passkey sign-in is unavailable for this account."},
                            status=status.HTTP_404_NOT_FOUND)
        challenge = secrets.token_bytes(32)
        options = generate_authentication_options(
            rp_id=settings.WEBAUTHN_RP_ID,
            challenge=challenge,
            allow_credentials=[
                PublicKeyCredentialDescriptor(id=base64url_to_bytes(profile.webauthn_credential_id))
            ],
        )
        payload = json.loads(options_to_json(options))
        payload["challenge_token"] = signing.dumps({
            "user_id": profile.user_id,
            "profile_id": profile.pk,
            "challenge": base64.urlsafe_b64encode(challenge).decode().rstrip("="),
        }, salt="assets.api_passkey_login")
        return Response(payload)


class PasskeyLoginVerify(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        token = request.data.get("challenge_token")
        credential = request.data.get("credential")
        try:
            payload = signing.loads(token, salt="assets.api_passkey_login", max_age=300)
            if not isinstance(credential, dict):
                raise ValueError("Invalid credential.")
            profile = EmployeeProfile.objects.select_related("user").get(
                pk=payload["profile_id"],
                user_id=payload["user_id"],
                user__is_active=True,
            )
            if not profile.webauthn_public_key or not profile.webauthn_credential_id:
                raise ValueError("No passkey registered.")
            verification = verify_authentication_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(payload["challenge"]),
                expected_rp_id=settings.WEBAUTHN_RP_ID,
                expected_origin=settings.WEBAUTHN_ORIGIN,
                credential_public_key=base64url_to_bytes(profile.webauthn_public_key),
                credential_current_sign_count=profile.webauthn_sign_count,
            )
            credential_id = base64.urlsafe_b64encode(verification.credential_id).decode().rstrip("=")
            if credential_id != profile.webauthn_credential_id:
                raise ValueError("Credential mismatch.")
            profile.webauthn_sign_count = verification.new_sign_count
            profile.save(update_fields=["webauthn_sign_count"])
        except Exception:
            return Response({"detail": "Passkey could not be verified. Try password sign-in instead."},
                            status=status.HTTP_401_UNAUTHORIZED)

        try:
            send_login_otp(profile.user)
        except Exception:
            return Response({"detail": "We couldn't send the required email verification code."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        otp_challenge = signing.dumps({"user_id": profile.user_id}, salt="assets.api_login_otp")
        return Response({
            "otp_required": True,
            "challenge": otp_challenge,
            "detail": "Passkey verified. A sign-in code has been sent to your registered email address.",
        })


class CustomAuthToken(APIView):
    """Validate the password and start the mandatory email-OTP step."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        from rest_framework.authtoken.serializers import AuthTokenSerializer

        serializer = AuthTokenSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        if not user.is_active or not user.email:
            return Response(
                {"detail": "An active account with an email address is required for sign-in."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            send_login_otp(user)
        except Exception as exc:
            message = str(exc)
            response_status = (
                status.HTTP_429_TOO_MANY_REQUESTS
                if "Too many OTP requests" in message
                else status.HTTP_503_SERVICE_UNAVAILABLE
            )
            return Response(
                {"detail": "We couldn't send a sign-in code. Please try again later."},
                status=response_status,
            )

        challenge = signing.dumps({"user_id": user.pk}, salt="assets.api_login_otp")
        return Response({
            "otp_required": True,
            "challenge": challenge,
            "detail": "A sign-in code has been sent to your registered email address.",
        })


class VerifyAuthTokenOTP(APIView):
    """Issue an API token only after the password-stage challenge and email OTP are verified."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        challenge = request.data.get("challenge", "")
        code = request.data.get("code", "")
        if not isinstance(challenge, str) or not isinstance(code, str) or not code.isdigit() or len(code) != 6:
            return Response({"detail": "A valid sign-in challenge and 6-digit code are required."},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            payload = signing.loads(challenge, salt="assets.api_login_otp", max_age=300)
            user = User.objects.get(pk=payload["user_id"], is_active=True)
        except (signing.BadSignature, signing.SignatureExpired, KeyError, TypeError, ValueError, User.DoesNotExist):
            return Response({"detail": "This sign-in request has expired. Please sign in again."},
                            status=status.HTTP_400_BAD_REQUEST)

        verified, error = verify_login_otp(user, code)
        if not verified:
            return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)

        # Rotate any previous API token only after the second factor succeeds.
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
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
        low_stock = Consumable.objects.filter(quantity_on_hand__lte=F("reorder_threshold")).count()
        unread = Notification.objects.filter(
            Q(recipient__isnull=True) | Q(recipient=request.user), is_read=False
        ).count()
        by_department = list(
            Department.objects.annotate(
                asset_count=Count("assets", filter=Q(assets__is_deleted=False))
            )
            .filter(asset_count__gt=0)
            .order_by("-asset_count")[:8]
            .values("id", "name", "asset_count")
        )
        category_labels = dict(Asset.CATEGORY_CHOICES)
        by_category = [
            {
                "category": row["category"],
                "label": category_labels.get(row["category"], row["category"]),
                "count": row["count"],
            }
            for row in assets.values("category").annotate(count=Count("id")).order_by("-count")
        ]
        return Response({
            "total_assets": agg["total"] or 0,
            "by_status": {
                "IN_USE": agg["in_use"] or 0,
                "MAINTENANCE": agg["maintenance"] or 0,
                "RETIRED": agg["retired"] or 0,
                "TRANSFERRED": agg["transferred"] or 0,
            },
            "by_department": by_department,
            "by_category": by_category,
            "total_purchase_value": float(agg["total_value"] or 0),
            "maintenance_overdue": overdue,
            "warranty_expiring_soon": warranty,
            "low_stock_consumables": low_stock,
            "unread_notifications": unread,
            "pending_transfers": TransferRequest.objects.filter(status="PENDING").count(),
            "generated_at": timezone.now().isoformat(),
        })


# ── Realtime events (Server-Sent Events) ────────────────────────────────────
def _realtime_snapshot(user):
    today = timezone.now().date()
    assets = Asset.objects.all()
    agg = assets.aggregate(
        total=Count("id"),
        in_maintenance=Count("id", filter=Q(status="MAINTENANCE")),
        overdue=Count("id", filter=Q(next_maintenance_date__lt=today) & ~Q(status="RETIRED")),
    )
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
        "total_assets": agg["total"] or 0,
        "assets_in_maintenance": agg["in_maintenance"] or 0,
        "maintenance_overdue": agg["overdue"] or 0,
        "low_stock_consumables": Consumable.objects.filter(
            quantity_on_hand__lte=F("reorder_threshold")
        ).count(),
        "pending_transfers": TransferRequest.objects.filter(status="PENDING").count(),
        "unread_notifications": Notification.objects.filter(
            Q(recipient__isnull=True) | Q(recipient=user), is_read=False
        ).count(),
        "recent_activity": recent_logs,
        "latest_notifications": latest_notifications,
    }




class BulkAssetImportView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        if not is_staff_or_admin(request.user):
            return Response({"detail": "Only STAFF or ADMIN users can import assets."},
                            status=status.HTTP_403_FORBIDDEN)
        uploaded = request.FILES.get("file")
        if not uploaded:
            return Response({"detail": "Select a CSV or XLSX file to import."},
                            status=status.HTTP_400_BAD_REQUEST)
        if not uploaded.name.lower().endswith((".csv", ".xlsx")):
            return Response({"detail": "Only CSV and XLSX files are supported."},
                            status=status.HTTP_400_BAD_REQUEST)
        default_department = None
        department_id = request.data.get("default_department")
        if department_id:
            try:
                default_department = Department.objects.get(pk=int(department_id))
            except (Department.DoesNotExist, TypeError, ValueError):
                return Response({"detail": "Select a valid default department."},
                                status=status.HTTP_400_BAD_REQUEST)
        try:
            rows, errors = parse_bulk_upload(
                uploaded,
                max_rows=getattr(settings, "BULK_UPLOAD_MAX_ROWS", 5000),
            )
            if errors:
                return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)
            with transaction.atomic():
                assets = build_assets_from_rows(rows, default_department=default_department)
                Asset.objects.bulk_create(assets)
                created = list(Asset.objects.filter(asset_id__in=[asset.asset_id for asset in assets]))
                for asset in created:
                    asset.generate_qr_code()
                    asset.generate_barcode()
                AssetLog.objects.bulk_create([
                    AssetLog(
                        asset=asset,
                        action="CREATED",
                        remarks="Bulk-imported via React application",
                        performed_by=request.user,
                    )
                    for asset in created
                ])
        except (ValueError, TypeError, KeyError, OSError) as exc:
            return Response({"detail": f"Import validation failed: {exc}"},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response({"count": len(created), "asset_ids": [asset.asset_id for asset in created]},
                        status=status.HTTP_201_CREATED)


class MaintenanceOverviewView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        today = timezone.now().date()
        assets = Asset.objects.select_related("department")
        overdue = assets.filter(next_maintenance_date__lt=today).exclude(status="RETIRED")
        due_soon = assets.filter(
            next_maintenance_date__gte=today,
            next_maintenance_date__lte=today + timedelta(days=7),
        ).exclude(status="RETIRED")
        scheduled = assets.filter(next_maintenance_date__gt=today + timedelta(days=7)).exclude(status="RETIRED")
        warranty_expiring = assets.filter(
            warranty_expiry_date__gte=today,
            warranty_expiry_date__lte=today + timedelta(days=30),
        )
        warranty_expired = assets.filter(warranty_expiry_date__lt=today).exclude(status="RETIRED")
        return Response({
            "overdue": AssetSerializer(overdue, many=True).data,
            "due_soon": AssetSerializer(due_soon, many=True).data,
            "scheduled": AssetSerializer(scheduled, many=True).data,
            "warranty_expiring": AssetSerializer(warranty_expiring, many=True).data,
            "warranty_expired": AssetSerializer(warranty_expired, many=True).data,
        })


class ReportsOverviewView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        today = timezone.now().date()
        department_rows = []
        for department in Department.objects.all():
            assets = Asset.objects.filter(department=department)
            current_value = sum(
                asset.depreciated_value or 0
                for asset in assets.exclude(status="RETIRED").only(
                    "purchase_cost", "useful_life_years", "salvage_value_pct", "purchase_date"
                )
            )
            department_rows.append({
                "id": department.pk,
                "department": department.name,
                "total": assets.count(),
                "in_use": assets.filter(status="IN_USE").count(),
                "maintenance": assets.filter(status="MAINTENANCE").count(),
                "retired": assets.filter(status="RETIRED").count(),
                "overdue": assets.filter(next_maintenance_date__lt=today).exclude(status="RETIRED").count(),
                "warranty_soon": assets.filter(
                    warranty_expiry_date__gte=today,
                    warranty_expiry_date__lte=today + timedelta(days=30),
                ).count(),
                "current_value": round(float(current_value), 2),
            })
        department_rows.sort(key=lambda row: row["total"], reverse=True)
        budget = budget_by_department_quarter(quarters=4)
        budget_rows = [
            {
                "department": row["department"].name,
                "spend_per_quarter": row["spend_per_quarter"],
                "total_spend": row["total_spend"],
                "current_value": row["current_value"],
            }
            for row in budget["rows"]
        ]
        return Response({
            "departments": department_rows,
            "unassigned_assets": Asset.objects.filter(department__isnull=True).count(),
            "budget": {"labels": budget["labels"], "rows": budget_rows},
            "utilization": utilization_by_location(),
        })


class RealtimeEventsView(APIView):
    """Return one dashboard snapshot per request; clients poll at a bounded interval.

    A non-streaming response avoids holding a Gunicorn worker for the lifetime of
    a dashboard connection. The optional once query parameter remains compatible
    with existing React clients.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(_realtime_snapshot(request.user))
