from django.contrib import admin
from .models import Asset, AssetLog, Department, EmployeeProfile, TransferRequest

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ["name"]

@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = ["employee_id","user","department","role"]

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
