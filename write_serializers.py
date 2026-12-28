from rest_framework import serializers
from .models import Asset, AssetLog, Department, EmployeeProfile, TransferRequest, Consumable, Notification, LoginOTP


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields =  __all__


class EmployeeProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployeeProfile
        fields = __all__


class AssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Asset
        fields = __all__


class AssetLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetLog
        fields = __all__


class TransferRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransferRequest
        fields = __all__


class ConsumableSerializer(serializers.ModelSerializer):
    class Meta:
        model = Consumable
        fields = __all__


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = __all__


class LoginOTPSerializer(serializers.ModelSerializer):
    class Meta:
        model = LoginOTP
        fields = __all__
