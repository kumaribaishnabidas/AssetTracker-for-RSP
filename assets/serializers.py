from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (Asset, AssetLog, Consumable, DailySeedLog, Department,
                     EmployeeProfile, LoginOTP, Notification, ScanLog, TransferRequest)


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name"]


class EmployeeProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployeeProfile
        fields = ["id", "employee_id", "department", "role", "phone",
                  "profile_photo", "has_passkey", "has_face_login"]


class AssetSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Asset
        fields = [
            "asset_id", "name", "category", "category_display", "department",
            "department_name", "purchase_date", "status", "status_display",
            "location", "qr_code", "barcode", "next_maintenance_date",
            "maintenance_notes", "created_at", "updated_at",
            "purchase_cost", "useful_life_years", "salvage_value_pct",
            "warranty_expiry_date", "age_years_months", "life_progress_pct",
            "depreciated_value", "value_lost",
        ]
        read_only_fields = ["asset_id", "qr_code", "barcode", "created_at", "updated_at"]


class AssetLogSerializer(serializers.ModelSerializer):
    performed_by_name = serializers.CharField(
        source="performed_by.get_full_name", read_only=True, allow_null=True
    )

    class Meta:
        model = AssetLog
        fields = [
            "id", "asset", "action", "action_display" if hasattr else "action",
            "remarks", "performed_by", "performed_by_name", "timestamp",
        ]
        read_only_fields = ["id", "timestamp"]


class NotificationSerializer(serializers.ModelSerializer):
    asset_name = serializers.CharField(source="asset.name", read_only=True)
    consumable_name = serializers.CharField(source="consumable.name", read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id", "category", "category_display", "title", "message",
            "asset", "asset_name", "consumable", "consumable_name",
            "is_read", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class TransferRequestSerializer(serializers.ModelSerializer):
    from_department_name = serializers.CharField(
        source="from_department.name", read_only=True
    )
    to_department_name = serializers.CharField(
        source="to_department.name", read_only=True
    )
    requested_by_name = serializers.CharField(
        source="requested_by.get_full_name", read_only=True
    )
    resolved_by_name = serializers.CharField(
        source="resolved_by.get_full_name", read_only=True, allow_null=True
    )

    class Meta:
        model = TransferRequest
        fields = [
            "id", "asset", "from_department", "from_department_name",
            "to_department", "to_department_name", "requested_by",
            "requested_by_name", "reason", "status", "requested_at",
            "resolved_at", "rejection_reason", "resolved_by_name",
        ]
        read_only_fields = ["id", "requested_at"]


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


class EmployeeLoginSerializer(serializers.Serializer):
    """Serializer for employee login with Employee ID + Email + Password."""
    employee_id = serializers.CharField(max_length=20)
    email = serializers.EmailField(max_length=255)
    password = serializers.CharField(max_length=128, write_only=True)


class EmployeeRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for employee registration."""
    password1 = serializers.CharField(write_only=True)
    password2 = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "email",
                  "password1", "password2"]
        extra_kwargs = {"username": {"write_only": True}}

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["email"]
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data.get("last_name", "")
        password = self.cleaned_data["password1"]
        if commit:
            user.set_password(password)
            user.save()
            EmployeeProfile.objects.create(user=user,
                                         employee_id=user.username)
        return user