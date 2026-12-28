from django.contrib import admin
from .models import (
    Asset, AssetLog, Consumable, Department, EmployeeProfile, LoginOTP,
    Notification, ScanLog, TransferRequest,
)

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ["name"]

@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = ["employee_id","user","department","role"]

    @staticmethod
    def _can_manage_roles(request):
        if request.user.is_superuser:
            return True
        try:
            return request.user.is_staff and request.user.profile.role == "ADMIN"
        except EmployeeProfile.DoesNotExist:
            return False

    def has_add_permission(self, request):
        return self._can_manage_roles(request)

    def has_change_permission(self, request, obj=None):
        return self._can_manage_roles(request)

    def has_delete_permission(self, request, obj=None):
        return self._can_manage_roles(request)

    def has_view_permission(self, request, obj=None):
        return self._can_manage_roles(request)

@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display  = ["asset_id","name","category","department","status","location","next_maintenance_date"]
    list_filter   = ["category","status","department"]
    search_fields = ["asset_id","name","location"]
    readonly_fields = ["asset_id","qr_code","created_at","updated_at"]

@admin.register(AssetLog)
class AssetLogAdmin(admin.ModelAdmin):
    list_display = ["asset","action","performed_by","timestamp"]

@admin.register(TransferRequest)
class TransferRequestAdmin(admin.ModelAdmin):
    list_display = ["asset","from_department","to_department","requested_by","status","requested_at"]


@admin.register(Consumable)
class ConsumableAdmin(admin.ModelAdmin):
    list_display = ["name", "department", "quantity_on_hand", "reorder_threshold", "unit"]
    list_filter = ["department", "unit"]
    search_fields = ["name", "location"]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "recipient", "is_read", "created_at"]
    list_filter = ["category", "is_read"]


@admin.register(ScanLog)
class ScanLogAdmin(admin.ModelAdmin):
    list_display = ["asset", "scanned_by", "method", "timestamp"]


@admin.register(LoginOTP)
class LoginOTPAdmin(admin.ModelAdmin):
    list_display = ["user", "created_at", "expires_at", "is_used", "attempts"]
