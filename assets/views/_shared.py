# ruff: noqa: F401
import json
import secrets
from decimal import Decimal, InvalidOperation
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import FileResponse, HttpResponse, JsonResponse
from rest_framework.response import Response
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..serializers import (AssetSerializer, AssetLogSerializer,
                          DepartmentSerializer, EmployeeProfileSerializer,
                          TransferRequestSerializer, ConsumableSerializer,
                          NotificationSerializer)
from ..decorators import role_required
from ..forms import (AssetForm, AssetStatusUpdateForm, BulkAssetUploadForm, ConsumableForm,
                    EmployeeLoginForm, EmployeeProfileForm, EmployeeRegistrationForm,
                    ManualScanForm, OTPVerifyForm, TransferRequestForm)
from ..models import (Asset, AssetLog, Consumable, Department, EmployeeProfile,
                     LoginOTP, Notification, ScanLog, TransferRequest)
from ..utils import (asset_health_breakdown, budget_by_department_quarter, build_assets_from_rows,
                    export_assets_csv, export_assets_pdf, export_assets_xlsx,
                    fail_to_maintain_trend, generate_system_notifications,
                    maintenance_accuracy_series, parse_bulk_upload, send_login_otp,
                    utilization_by_location, verify_login_otp)
