import pytest
from django.contrib.auth.models import User
from django.core import mail
from django.test import override_settings
from django.urls import reverse

from assets.models import EmployeeProfile, LoginOTP
from assets.utils import send_login_otp, verify_login_otp


@pytest.mark.django_db
class TestUserAuthentication:
    def test_login_page_renders(self, client):
        response = client.get(reverse("login"))
        assert response.status_code == 200
        assert b"Sign in" in response.content or b"Employee ID" in response.content

    def test_employee_password_login(self, client, staff_user):
        response = client.post(
            reverse("login"),
            {
                "employee_id": staff_user.profile.employee_id,
                "email": staff_user.email,
                "password": "StrongPass123!",
            },
        )
        assert response.status_code == 302
        assert response.url == reverse("dashboard")
        assert client.session.get("_auth_user_id") == str(staff_user.pk)

    def test_login_rejects_wrong_password(self, client, staff_user):
        response = client.post(
            reverse("login"),
            {
                "employee_id": staff_user.profile.employee_id,
                "email": staff_user.email,
                "password": "wrong-password",
            },
        )
        assert response.status_code == 200
        assert "_auth_user_id" not in client.session

    def test_register_creates_profile(self, client):
        response = client.post(
            reverse("register"),
            {
                "first_name": "New",
                "last_name": "Employee",
                "employee_id": "EMP-NEW01",
                "email": "new.employee@example.com",
                "phone": "9999999999",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        assert response.status_code == 302
        user = User.objects.get(username="EMP-NEW01")
        assert user.check_password("StrongPass123!")
        profile = EmployeeProfile.objects.get(user=user)
        assert profile.role == "VIEWER"


@pytest.mark.django_db
class TestEmailOTP:
    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEMO_OTP_DISPLAY=False,
    )
    def test_send_and_verify_otp(self, staff_user):
        code = send_login_otp(staff_user)
        assert len(code) == 6 and code.isdigit()
        assert len(mail.outbox) == 1
        assert code in mail.outbox[0].body
        assert LoginOTP.objects.filter(user=staff_user, is_used=False).count() == 1

        ok, err = verify_login_otp(staff_user, code)
        assert ok is True
        assert err is None
        assert LoginOTP.objects.filter(user=staff_user, is_used=True).count() == 1

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_verify_otp_rejects_wrong_code(self, staff_user):
        send_login_otp(staff_user)
        ok, err = verify_login_otp(staff_user, "000000")
        assert ok is False
        assert "Incorrect" in err

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_login_with_2fa_redirects_to_otp(self, client, staff_user):
        client.logout()
        with override_settings(ENABLE_2FA_OTP=True, DEMO_OTP_DISPLAY=True):
            response = client.post(
                reverse("login"),
                {
                    "employee_id": staff_user.profile.employee_id,
                    "email": staff_user.email,
                    "password": "StrongPass123!",
                },
            )
        assert response.status_code == 302
        assert response.url == reverse("otp_verify")
        assert "otp_pending_user_id" in client.session

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_otp_rate_limit(self, staff_user):
        for _ in range(3):
            send_login_otp(staff_user)
        with pytest.raises(Exception, match="Too many OTP requests"):
            send_login_otp(staff_user)
