import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from assets.models import Asset, AssetLog, ScanLog

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def test_staff_can_bulk_import_csv_assets_and_audit_them(staff_user):
    upload = SimpleUploadedFile(
        "assets.csv",
        b"name,category,department,location\nNew drill,TOOL,Workshop,Store A\n",
        content_type="text/csv",
    )

    response = client_for(staff_user).post(
        "/api/v1/assets/import/",
        {"file": upload},
        format="multipart",
    )

    assert response.status_code == 201
    assert response.data["count"] == 1
    created = Asset.objects.get(asset_id=response.data["asset_ids"][0])
    assert created.name == "New drill"
    assert created.department.name == "Workshop"
    assert AssetLog.objects.filter(asset=created, performed_by=staff_user).exists()


def test_viewer_cannot_bulk_import_assets(viewer_user):
    upload = SimpleUploadedFile(
        "assets.csv",
        b"name\nRestricted drill\n",
        content_type="text/csv",
    )

    response = client_for(viewer_user).post(
        "/api/v1/assets/import/",
        {"file": upload},
        format="multipart",
    )

    assert response.status_code == 403
    assert not Asset.objects.filter(name="Restricted drill").exists()


def test_manual_scan_records_authenticated_scan(staff_user, asset):
    response = client_for(staff_user).post(
        "/api/v1/assets/scan/",
        {"asset_id": asset.asset_id},
        format="json",
    )

    assert response.status_code == 200
    assert ScanLog.objects.filter(asset=asset, scanned_by=staff_user, method="MANUAL").exists()


def test_manual_scan_rejects_unknown_asset(staff_user):
    response = client_for(staff_user).post(
        "/api/v1/assets/scan/",
        {"asset_id": "RSP-UNKNOWN"},
        format="json",
    )

    assert response.status_code == 404
