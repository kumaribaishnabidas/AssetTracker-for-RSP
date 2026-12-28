from django.contrib.auth.models import User
from rest_framework import serializers

from .models import (
    Asset,
    AssetLog,
    Consumable,
    DailySeedLog,
    Department,
    EmployeeProfile,
    LoginOTP,
    Notification,
    ScanLog,
    TransferRequest,
)


class DepartmentSerializer(serializers.ModelSerializer):
    asset_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Department
        fields = ["id", "name", "asset_count"]


class EmployeeProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.CharField(source="user.get_full_name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = EmployeeProfile
        fields = [
            "id", "employee_id", "username", "email", "full_name",
            "department", "department_name", "role", "phone",
            "has_passkey", "has_face_login",
        ]


class AssetLogSerializer(serializers.ModelSerializer):
    performed_by_name = serializers.SerializerMethodField()
    action_display = serializers.CharField(source="get_action_display", read_only=True)
    asset_name = serializers.CharField(source="asset.name", read_only=True)

    class Meta:
        model = AssetLog
        fields = [
            "id", "asset", "asset_name", "action", "action_display",
            "remarks", "performed_by", "performed_by_name", "timestamp",
        ]
        read_only_fields = ["id", "timestamp", "performed_by"]

    def get_performed_by_name(self, obj):
        if not obj.performed_by:
            return None
        return obj.performed_by.get_full_name() or obj.performed_by.username


class AssetSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    is_maintenance_overdue = serializers.BooleanField(read_only=True)
    maintenance_due_soon = serializers.BooleanField(read_only=True)
    is_warranty_expired = serializers.BooleanField(read_only=True)
    warranty_expiring_soon = serializers.BooleanField(read_only=True)
    depreciated_value = serializers.FloatField(read_only=True, allow_null=True)
    value_lost = serializers.FloatField(read_only=True, allow_null=True)
    age_years_months = serializers.CharField(read_only=True)
    life_progress_pct = serializers.IntegerField(read_only=True)

    class Meta:
        model = Asset
        fields = [
            "asset_id", "name", "category", "category_display", "department",
            "department_name", "purchase_date", "status", "status_display",
            "location", "qr_code", "barcode", "next_maintenance_date",
            "maintenance_notes", "created_at", "updated_at",
            "purchase_cost", "useful_life_years", "salvage_value_pct",
            "warranty_expiry_date", "age_years_months", "life_progress_pct",
            "depreciated_value", "value_lost", "is_maintenance_overdue",
            "maintenance_due_soon", "is_warranty_expired", "warranty_expiring_soon",
        ]
        read_only_fields = ["asset_id", "qr_code", "barcode", "created_at", "updated_at"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Asset name cannot be blank.")
        return value


class NotificationSerializer(serializers.ModelSerializer):
    asset_name = serializers.CharField(source="asset.name", read_only=True)
    consumable_name = serializers.CharField(source="consumable.name", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id", "category", "category_display", "title", "message",
            "asset", "asset_name", "consumable", "consumable_name",
            "is_read", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class TransferRequestSerializer(serializers.ModelSerializer):
    asset = serializers.SlugRelatedField(slug_field="asset_id", queryset=Asset.objects.all())
    asset_name = serializers.CharField(source="asset.name", read_only=True)
    asset_code = serializers.CharField(source="asset.asset_id", read_only=True)
    from_department_name = serializers.CharField(
        source="from_department.name", read_only=True, allow_null=True
    )
    to_department_name = serializers.CharField(
        source="to_department.name", read_only=True, allow_null=True
    )
    requested_by_name = serializers.SerializerMethodField()
    resolved_by_name = serializers.SerializerMethodField()

    class Meta:
        model = TransferRequest
        fields = [
            "id", "asset", "asset_name", "asset_code",
            "from_department", "from_department_name",
            "to_department", "to_department_name", "requested_by",
            "requested_by_name", "reason", "status", "requested_at",
            "resolved_at", "rejection_reason", "resolved_by_name",
        ]
        read_only_fields = [
            "id", "requested_by", "requested_at", "resolved_at",
            "status", "rejection_reason",
        ]

    def get_requested_by_name(self, obj):
        if not obj.requested_by:
            return None
        return obj.requested_by.get_full_name() or obj.requested_by.username

    def get_resolved_by_name(self, obj):
        if not obj.resolved_by:
            return None
        return obj.resolved_by.get_full_name() or obj.resolved_by.username

    def validate(self, attrs):
        asset = attrs.get("asset") or getattr(self.instance, "asset", None)
        to_dept = attrs.get("to_department") or getattr(self.instance, "to_department", None)
        if asset and to_dept and asset.department_id == to_dept.id:
            raise serializers.ValidationError(
                {"to_department": "Asset is already in that department."}
            )
        return attrs


class ConsumableSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    unit_display = serializers.CharField(source="get_unit_display", read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Consumable
        fields = [
            "id", "name", "department", "department_name", "location",
            "unit", "unit_display", "quantity_on_hand", "reorder_threshold",
            "is_low_stock", "unit_cost", "notes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class ScanLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScanLog
        fields = ["id", "asset", "scanned_by", "method", "timestamp"]


class LoginOTPSerializer(serializers.ModelSerializer):
    class Meta:
        model = LoginOTP
        fields = ["id", "user", "created_at", "expires_at", "is_used", "attempts"]
        read_only_fields = fields


class EmployeeLoginSerializer(serializers.Serializer):
    """Serializer for employee login with Employee ID + Email + Password."""

    employee_id = serializers.CharField(max_length=20)
    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(max_length=128, write_only=True)


class EmployeeRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for employee self-registration."""

    password1 = serializers.CharField(write_only=True, min_length=8)
    password2 = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = [
            "id", "username", "first_name", "last_name", "email",
            "password1", "password2",
        ]
        extra_kwargs = {"username": {"required": False}}

    def validate(self, attrs):
        if attrs["password1"] != attrs["password2"]:
            raise serializers.ValidationError({"password2": "Passwords do not match."})
        if User.objects.filter(email__iexact=attrs["email"]).exists():
            raise serializers.ValidationError({"email": "Email is already registered."})
        return attrs

    def create(self, validated_data):
        validated_data.pop("password2")
        password = validated_data.pop("password1")
        email = validated_data["email"].strip().lower()
        user = User(
            username=email,
            email=email,
            first_name=validated_data.get("first_name", ""),
            last_name=validated_data.get("last_name", ""),
        )
        user.set_password(password)
        user.save()
        EmployeeProfile.objects.create(user=user, employee_id=f"EMP-{user.pk:04d}")
        return user
