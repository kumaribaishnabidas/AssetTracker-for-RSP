import os
import sys
from pathlib import Path

import pytest
from rest_framework.test import APIClient

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "asset_management.settings")


@pytest.fixture(autouse=True)
def _test_settings(settings):
    from django.core.cache import cache

    cache.clear()
    settings.DAILY_SEED_COUNT = 0
    settings.ENABLE_2FA_OTP = False
    settings.DEMO_OTP_DISPLAY = True
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def department(db):
    from assets.models import Department

    department, _ = Department.objects.get_or_create(name="Engineering")
    return department


@pytest.fixture
def department(db):
    from assets.models import Department

    department, _ = Department.objects.get_or_create(name="Engineering")
    return department


@pytest.fixture
def make_user(db, django_user_model):
    from assets.models import Department, EmployeeProfile

    dept, _ = Department.objects.get_or_create(name="Engineering")

    def _create(username="alice", role="STAFF", email=None, department=dept):
        user = django_user_model.objects.create_user(
            username=username,
            email=email or f"{username}@example.com",
            password="StrongPass123!",
        )
        EmployeeProfile.objects.create(
            user=user,
            employee_id=f"EMP-{username.upper()}",
            role=role,
            department=department,
        )
        return user

    return _create


@pytest.fixture
def admin_user(make_user):
    return make_user("admin", role="ADMIN")


@pytest.fixture
def staff_user(make_user):
    return make_user("staff", role="STAFF")


@pytest.fixture
def viewer_user(make_user):
    return make_user("viewer", role="VIEWER")


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def asset(db, admin_user):
    from assets.models import Asset, Department

    dept = Department.objects.get(name="Engineering")
    return Asset.objects.create(
        name="Test Laptop",
        category="IT_EQUIPMENT",
        department=dept,
        status="IN_USE",
        location="Room 101",
        purchase_cost="50000.00",
    )
