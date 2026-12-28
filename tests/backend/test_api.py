import pytest
from django.urls import reverse

from assets.models import Asset, AssetLog, Consumable, Department, Notification, TransferRequest

pytestmark = pytest.mark.django_db


def auth(client, user):
    client.force_authenticate(user=user)
    return client


class TestTokenAuth:
    def test_token_endpoint_returns_token_and_role(self, api_client, admin_user):
        response = api_client.post(
            "/api/v1/auth/token/",
            {"username": "admin", "password": "StrongPass123!"},
            format="json",
        )
        assert response.status_code == 200
        body = response.json()
        assert body["token"]
        assert body["role"] == "ADMIN"
        assert body["employee_id"] == "EMP-ADMIN"


class TestAssetAPI:
    def test_requires_authentication(self, api_client):
        response = api_client.get("/api/v1/assets/")
        assert response.status_code in (401, 403)

    def test_list_assets(self, api_client, staff_user, asset):
        auth(api_client, staff_user)
        response = api_client.get("/api/v1/assets/")
        assert response.status_code == 200
        assert response.json()["count"] == 1

    def test_search_and_filter(self, api_client, staff_user, asset):
        auth(api_client, staff_user)
        assert api_client.get("/api/v1/assets/?search=Laptop").json()["count"] == 1
        assert api_client.get("/api/v1/assets/?status=RETIRED").json()["count"] == 0

    def test_viewer_cannot_create_asset(self, api_client, viewer_user):
        auth(api_client, viewer_user)
        response = api_client.post("/api/v1/assets/", {"name": "Viewer Asset"}, format="json")
        assert response.status_code == 403

    def test_staff_can_create_asset_and_log_created(self, api_client, staff_user):
        auth(api_client, staff_user)
        response = api_client.post(
            "/api/v1/assets/",
            {"name": "New Server", "category": "IT_EQUIPMENT", "status": "IN_USE"},
            format="json",
        )
        assert response.status_code == 201
        assert Asset.objects.filter(name="New Server").exists()
        log = AssetLog.objects.get(action="CREATED")
        assert log.performed_by == staff_user

    def test_status_update_creates_audit_log(self, api_client, staff_user, asset):
        auth(api_client, staff_user)
        response = api_client.patch(
            f"/api/v1/assets/{asset.asset_id}/",
            {"status": "MAINTENANCE", "location": "Workshop"},
            format="json",
        )
        assert response.status_code == 200
        actions = set(AssetLog.objects.filter(asset=asset).values_list("action", flat=True))
        assert {"STATUS_CHANGE", "LOCATION_CHANGE"} <= actions

    def test_staff_cannot_delete_asset(self, api_client, staff_user, asset):
        auth(api_client, staff_user)
        response = api_client.delete(f"/api/v1/assets/{asset.asset_id}/")
        assert response.status_code == 403
        assert Asset.objects.filter(pk=asset.pk).exists()

    def test_admin_delete_is_soft_delete(self, api_client, admin_user, asset):
        auth(api_client, admin_user)
        response = api_client.delete(f"/api/v1/assets/{asset.asset_id}/")
        assert response.status_code == 204
        assert not Asset.objects.filter(pk=asset.pk).exists()
        assert Asset.all_objects.filter(pk=asset.pk, is_deleted=True).exists()


class TestTransferWorkflow:
    def _make_transfer(self, admin_user, asset):
        to_dept = Department.objects.create(name="Operations")
        tr = TransferRequest.objects.create(
            asset=asset,
            from_department=asset.department,
            to_department=to_dept,
            requested_by=admin_user,
            reason="Needed by operations",
        )
        return tr, to_dept

    def test_staff_cannot_approve_transfer(self, api_client, staff_user, admin_user, asset):
        tr, _ = self._make_transfer(admin_user, asset)
        auth(api_client, staff_user)
        response = api_client.post(f"/api/v1/transfer-requests/{tr.pk}/approve/")
        assert response.status_code == 403
        tr.refresh_from_db()
        assert tr.status == "PENDING"

    def test_admin_approve_moves_asset_and_logs(self, api_client, admin_user, asset):
        tr, to_dept = self._make_transfer(admin_user, asset)
        auth(api_client, admin_user)
        response = api_client.post(f"/api/v1/transfer-requests/{tr.pk}/approve/")
        assert response.status_code == 200
        assert response.json()["status"] == "APPROVED"
        asset.refresh_from_db()
        assert asset.department == to_dept
        assert AssetLog.objects.filter(asset=asset, action="DEPARTMENT_TRANSFER").exists()
        assert Notification.objects.filter(dedupe_key=f"transfer-approved-{tr.pk}").exists()

    def test_transfer_cannot_be_resolved_twice(self, api_client, admin_user, asset):
        tr, _ = self._make_transfer(admin_user, asset)
        auth(api_client, admin_user)
        assert api_client.post(f"/api/v1/transfer-requests/{tr.pk}/approve/").status_code == 200
        response = api_client.post(f"/api/v1/transfer-requests/{tr.pk}/reject/")
        assert response.status_code == 400

    def test_reject_keeps_department(self, api_client, admin_user, asset):
        tr, _ = self._make_transfer(admin_user, asset)
        original_dept = asset.department_id
        auth(api_client, admin_user)
        response = api_client.post(
            f"/api/v1/transfer-requests/{tr.pk}/reject/",
            {"rejection_reason": "Not needed"},
            format="json",
        )
        assert response.status_code == 200
        asset.refresh_from_db()
        assert asset.department_id == original_dept
        assert response.json()["rejection_reason"] == "Not needed"

    def test_create_sets_requested_by_and_departments(self, api_client, staff_user, asset):
        to_dept = Department.objects.create(name="Finance")
        auth(api_client, staff_user)
        response = api_client.post(
            "/api/v1/transfer-requests/",
            {"asset": asset.asset_id, "to_department": to_dept.id, "reason": "Audit support"},
            format="json",
        )
        assert response.status_code == 201
        tr = TransferRequest.objects.get(pk=response.json()["id"])
        assert tr.requested_by == staff_user
        assert tr.from_department_id == asset.department_id


class TestConsumablesAndNotifications:
    def test_adjust_consumable(self, api_client, staff_user):
        item = Consumable.objects.create(name="Toner", quantity_on_hand=5, reorder_threshold=2)
        auth(api_client, staff_user)
        response = api_client.post(f"/api/v1/consumables/{item.pk}/adjust/", {"delta": -2}, format="json")
        assert response.status_code == 200
        item.refresh_from_db()
        assert float(item.quantity_on_hand) == 3.0

    def test_adjust_cannot_go_negative(self, api_client, staff_user):
        item = Consumable.objects.create(name="Toner", quantity_on_hand=1, reorder_threshold=2)
        auth(api_client, staff_user)
        response = api_client.post(f"/api/v1/consumables/{item.pk}/adjust/", {"delta": -5}, format="json")
        assert response.status_code == 400

    def test_viewer_cannot_adjust(self, api_client, viewer_user):
        item = Consumable.objects.create(name="Toner", quantity_on_hand=5)
        auth(api_client, viewer_user)
        response = api_client.post(f"/api/v1/consumables/{item.pk}/adjust/", {"delta": 1}, format="json")
        assert response.status_code == 403

    def test_notifications_are_visible_and_markable(self, api_client, staff_user):
        note = Notification.objects.create(category="SYSTEM", title="Hello", message="World")
        auth(api_client, staff_user)
        response = api_client.get("/api/v1/notifications/")
        assert response.status_code == 200
        assert response.json()["count"] == 1
        response = api_client.post(f"/api/v1/notifications/{note.pk}/read/")
        assert response.status_code == 200
        note.refresh_from_db()
        assert note.is_read is True


class TestDashboardRealtimeAndSchema:
    def test_dashboard_stats(self, api_client, staff_user, asset):
        auth(api_client, staff_user)
        response = api_client.get("/api/v1/dashboard/stats/")
        assert response.status_code == 200
        body = response.json()
        assert body["total_assets"] == 1
        assert body["by_status"]["IN_USE"] == 1

    def test_realtime_snapshot(self, api_client, staff_user, asset):
        auth(api_client, staff_user)
        response = api_client.get("/api/v1/realtime/events/?once=1")
        assert response.status_code == 200
        body = response.json()
        assert body["type"] == "snapshot"
        assert body["total_assets"] == 1
        assert "recent_activity" in body

    def test_realtime_requires_auth(self, api_client):
        assert api_client.get("/api/v1/realtime/events/?once=1").status_code in (401, 403)

    def test_openapi_schema(self, client):
        response = client.get("/api/schema/")
        assert response.status_code == 200
        assert b"openapi" in response.content


class TestDjangoViewsPermissionHardening:
    def test_viewer_cannot_post_asset_detail(self, client, viewer_user, asset):
        client.force_login(viewer_user)
        response = client.post(
            reverse("asset_detail", args=[asset.asset_id]),
            {"status": "RETIRED", "location": "Bin"},
        )
        assert response.status_code == 302
        asset.refresh_from_db()
        assert asset.status == "IN_USE"

    def test_dashboard_renders_for_authenticated_user(self, client, staff_user):
        client.force_login(staff_user)
        response = client.get(reverse("dashboard"))
        assert response.status_code == 200

    def test_face_login_disabled_by_default(self, client, settings):
        settings.ALLOW_FACE_LOGIN = False
        response = client.post(
            reverse("face_login_verify"),
            data="{}",
            content_type="application/json",
        )
        assert response.status_code == 403


class TestHardeningAndNewFeatures:
    def test_healthz_endpoint(self, client):
        response = client.get("/healthz/")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["database"] == "ok"

    def test_invalid_department_filter_returns_empty_not_500(self, api_client, staff_user, asset):
        auth(api_client, staff_user)
        response = api_client.get("/api/v1/assets/?department=not-an-id")
        assert response.status_code == 200
        assert response.json()["count"] == 0

    def test_overdue_filter_and_dashboard_breakdowns(self, api_client, staff_user, department):
        from datetime import date, timedelta

        Asset.objects.create(
            name="Overdue Drill",
            department=department,
            status="IN_USE",
            next_maintenance_date=date.today() - timedelta(days=5),
        )
        Consumable.objects.create(
            name="Low Bolts",
            department=department,
            quantity_on_hand=2,
            reorder_threshold=5,
        )
        auth(api_client, staff_user)
        res = api_client.get("/api/v1/assets/?overdue=1")
        assert res.status_code == 200
        assert res.json()["count"] == 1

        stats = api_client.get("/api/v1/dashboard/stats/").json()
        assert stats["maintenance_overdue"] == 1
        assert stats["low_stock_consumables"] == 1
        assert "by_department" in stats
        assert "by_category" in stats

    def test_consumable_low_stock_query_and_decimal_validation(self, api_client, staff_user, department):
        item = Consumable.objects.create(
            name="Grease",
            department=department,
            quantity_on_hand=3,
            reorder_threshold=5,
        )
        auth(api_client, staff_user)
        res = api_client.get("/api/v1/consumables/?low_stock=1")
        assert res.status_code == 200
        assert res.json()["count"] == 1

        bad = api_client.post(f"/api/v1/consumables/{item.id}/adjust/", {"delta": "NaN"}, format="json")
        assert bad.status_code == 400

    def test_export_csv_and_formula_safety(self, api_client, staff_user, department):
        Asset.objects.create(name="=CMD('evil')", department=department, status="IN_USE")
        auth(api_client, staff_user)
        res = api_client.get("/api/v1/assets/export-csv/")
        assert res.status_code == 200
        assert "text/csv" in res["Content-Type"]
        assert "'=CMD('evil')" in res.content.decode("utf-8")

    def test_bulk_status_update_and_logs(self, api_client, staff_user, department):
        a1 = Asset.objects.create(name="Pump A", department=department, status="IN_USE")
        a2 = Asset.objects.create(name="Pump B", department=department, status="IN_USE")
        auth(api_client, staff_user)
        res = api_client.post(
            "/api/v1/assets/bulk-status/",
            {"asset_ids": [a1.asset_id, a2.asset_id], "status": "MAINTENANCE"},
            format="json",
        )
        assert res.status_code == 200
        assert res.json()["updated"] == 2
        logs_res = api_client.get(f"/api/v1/assets/{a1.asset_id}/logs/")
        assert logs_res.status_code == 200
        assert any(log["action"] == "STATUS_CHANGE" for log in logs_res.json())

    def test_recycle_bin_and_restore_admin_only(self, api_client, admin_user, staff_user, asset):
        auth(api_client, staff_user)
        assert api_client.get("/api/v1/assets/recycle-bin/").status_code == 403

        auth(api_client, admin_user)
        assert api_client.delete(f"/api/v1/assets/{asset.asset_id}/").status_code == 204
        trash = api_client.get("/api/v1/assets/recycle-bin/")
        assert trash.status_code == 200
        assert trash.json()["count"] == 1

        restored = api_client.post(f"/api/v1/assets/{asset.asset_id}/restore/", {}, format="json")
        assert restored.status_code == 200
        assert Asset.objects.filter(asset_id=asset.asset_id).exists()

    def test_mark_all_notifications_read(self, api_client, staff_user):
        Notification.objects.create(category="SYSTEM", title="N1", message="m1")
        Notification.objects.create(category="SYSTEM", title="N2", message="m2")
        auth(api_client, staff_user)
        res = api_client.post("/api/v1/notifications/mark-all-read/", {}, format="json")
        assert res.status_code == 200
        assert res.json()["updated"] == 2
        assert Notification.objects.filter(is_read=False).count() == 0
