"""Tests for the core AssetTrack journeys: sign-in, the register, transfers and reminders."""

import re
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Asset, Consumable, Department, EmployeeProfile, TransferRequest


@override_settings(DAILY_SEED_COUNT=0, ENABLE_2FA_OTP=False)
class AssetTrackTestCase(TestCase):
    def setUp(self):
        self.it = Department.objects.create(name="IT")
        self.ops = Department.objects.create(name="Operations")
        self.user = User.objects.create_user(
            username="RSP-EMP-001",
            first_name="Asha",
            last_name="Mohanty",
            email="asha@rsp.example.in",
            password="a-good-long-password",
        )
        EmployeeProfile.objects.create(
            user=self.user,
            employee_id="RSP-EMP-001",
            department=self.it,
            role="ADMIN",
        )
        self.asset = Asset.objects.create(
            name="Dell Latitude Laptop",
            category="IT_EQUIPMENT",
            department=self.it,
            location="IT Block, Room 204",
            purchase_date=timezone.now().date() - timedelta(days=365),
            purchase_cost=60000,
            useful_life_years=5,
            warranty_expiry_date=timezone.now().date() + timedelta(days=10),
            next_maintenance_date=timezone.now().date() - timedelta(days=2),
        )

    def sign_in(self):
        response = self.client.post(reverse("login"), {
            "employee_id": "RSP-EMP-001",
            "email": "asha@rsp.example.in",
            "password": "a-good-long-password",
        })
        self.assertEqual(response.status_code, 302)
        return response

    def test_login_rejects_wrong_details(self):
        response = self.client.post(reverse("login"), {
            "employee_id": "RSP-EMP-001",
            "email": "asha@rsp.example.in",
            "password": "wrong-password",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "couldn&#x27;t match those details", html=False)

    def test_login_with_employee_id_then_dashboard(self):
        self.sign_in()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Asha")
        self.assertContains(response, "Dell Latitude Laptop")

    @override_settings(ENABLE_2FA_OTP=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", DEMO_OTP_DISPLAY=False)
    def test_two_factor_login_flow(self):
        response = self.client.post(reverse("login"), {
            "employee_id": "RSP-EMP-001",
            "email": "asha@rsp.example.in",
            "password": "a-good-long-password",
        })
        self.assertRedirects(response, reverse("otp_verify"))
        from django.core import mail
        body = mail.outbox[-1].body
        code = re.search(r"\b\d{6}\b", body).group(0)
        response = self.client.post(reverse("otp_verify"), {"code": code})
        self.assertRedirects(response, reverse("dashboard"))

    def test_main_pages_render(self):
        self.sign_in()
        pages = [
            "dashboard", "asset_list", "asset_add", "scan_asset", "maintenance_list",
            "consumables_list", "consumable_add", "transfer_list", "department_summary",
            "budget_report", "utilization_heatmap", "activity_log", "notification_center",
            "bulk_import", "qr_label_bulk", "profile", "recycle_bin",
        ]
        for name in pages:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_asset_detail_and_search(self):
        self.sign_in()
        detail = self.client.get(self.asset.get_absolute_url())
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Dell Latitude Laptop")
        results = self.client.get(reverse("asset_list"), {"q": "Latitude"})
        self.assertEqual(results.status_code, 200)
        self.assertContains(results, "Dell Latitude Laptop")

    def test_soft_delete_and_restore(self):
        self.sign_in()
        self.client.post(reverse("asset_delete", args=[self.asset.asset_id]))
        self.assertFalse(Asset.objects.filter(pk=self.asset.pk).exists())
        self.assertTrue(Asset.all_objects.filter(pk=self.asset.pk, is_deleted=True).exists())
        self.client.post(reverse("asset_restore", args=[self.asset.asset_id]))
        self.assertTrue(Asset.objects.filter(pk=self.asset.pk).exists())

    def test_transfer_request_and_approval(self):
        self.sign_in()
        response = self.client.post(
            reverse("transfer_create", args=[self.asset.asset_id]),
            {"to_department": self.ops.pk, "reason": "Moving to the ops floor"},
        )
        self.assertEqual(response.status_code, 302)
        transfer = TransferRequest.objects.get(asset=self.asset)
        self.assertEqual(transfer.status, "PENDING")
        self.client.post(reverse("transfer_resolve", args=[transfer.pk]), {"action": "approve"})
        transfer.refresh_from_db()
        self.asset.refresh_from_db()
        self.assertEqual(transfer.status, "APPROVED")
        self.assertEqual(self.asset.department, self.ops)

    def test_overdue_warranty_and_depreciation_helpers(self):
        self.assertTrue(self.asset.is_maintenance_overdue)
        self.assertTrue(self.asset.warranty_expiring_soon)
        self.assertIsNotNone(self.asset.depreciated_value)
        self.assertLess(self.asset.depreciated_value, float(self.asset.purchase_cost))

    def test_low_stock_consumable(self):
        self.sign_in()
        item = Consumable.objects.create(
            name="Printer toner", department=self.it,
            quantity_on_hand=2, reorder_threshold=5,
        )
        self.assertTrue(item.is_low_stock)
        self.assertContains(self.client.get(reverse("consumables_list")), "Printer toner")
