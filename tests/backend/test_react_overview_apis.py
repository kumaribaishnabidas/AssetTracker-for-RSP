from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from assets.models import Asset, AssetLog

pytestmark = pytest.mark.django_db


def api_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def test_maintenance_overview_returns_maintenance_and_warranty_groups(staff_user, department):
    today = timezone.now().date()
    overdue = Asset.objects.create(
        name="Overdue compressor",
        department=department,
        next_maintenance_date=today - timedelta(days=2),
    )
    due = Asset.objects.create(
        name="Due pump",
        department=department,
        next_maintenance_date=today + timedelta(days=3),
    )
    warranty = Asset.objects.create(
        name="Warranty unit",
        department=department,
        warranty_expiry_date=today + timedelta(days=12),
    )

    response = api_client(staff_user).get("/api/v1/maintenance/overview/")

    assert response.status_code == 200
    assert overdue.asset_id in {row["asset_id"] for row in response.data["overdue"]}
    assert due.asset_id in {row["asset_id"] for row in response.data["due_soon"]}
    assert warranty.asset_id in {row["asset_id"] for row in response.data["warranty_expiring"]}


def test_reports_overview_returns_department_budget_and_utilization(staff_user, department):
    Asset.objects.create(name="Report asset", department=department, location="Workshop")

    response = api_client(staff_user).get("/api/v1/reports/overview/")

    assert response.status_code == 200
    assert any(row["department"] == department.name for row in response.data["departments"])
    assert "labels" in response.data["budget"]
    assert any(row["location"] == "Workshop" for row in response.data["utilization"])


def test_asset_logs_support_search_and_action_filters(staff_user, department):
    asset = Asset.objects.create(name="Filter target", department=department)
    log = AssetLog.objects.create(
        asset=asset,
        action="CREATED",
        remarks="Imported from register",
        performed_by=staff_user,
    )
    response = api_client(staff_user).get(
        "/api/v1/asset-logs/?search=Filter%20target&action=CREATED"
    )

    assert response.status_code == 200
    assert log.pk in {row["id"] for row in response.data["results"]}
