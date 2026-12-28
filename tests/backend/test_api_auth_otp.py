import base64
import re

from datetime import timedelta

import pytest
from django.conf import settings
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token

from assets.models import LoginOTP


pytestmark = pytest.mark.django_db


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_password_stage_sends_otp_without_issuing_token(api_client, admin_user):
    with override_settings(ENABLE_2FA_OTP=False):
        response = api_client.post(
            "/api/v1/auth/token/",
            {"username": "admin", "password": "StrongPass123!"},
            format="json",
        )

    assert response.status_code == 200
    body = response.json()
    assert body["otp_required"] is True
    assert body["challenge"]
    assert "token" not in body
    assert Token.objects.filter(user=admin_user).count() == 0
    assert len(mail.outbox) == 1
    assert LoginOTP.objects.filter(user=admin_user, is_used=False).exists()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_api_token_is_issued_only_after_valid_otp(api_client, admin_user):
    start = api_client.post(
        "/api/v1/auth/token/",
        {"username": "admin", "password": "StrongPass123!"},
        format="json",
    )
    challenge = start.json()["challenge"]
    code = re.search(r"\b(\d{6})\b", mail.outbox[0].body).group(1)

    verify = api_client.post(
        "/api/v1/auth/token/verify/",
        {"challenge": challenge, "code": code},
        format="json",
    )

    assert verify.status_code == 200
    body = verify.json()
    assert body["token"]
    assert body["role"] == "ADMIN"
    assert body["employee_id"] == "EMP-ADMIN"
    assert Token.objects.filter(user=admin_user, key=body["token"]).exists()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_wrong_otp_does_not_issue_api_token(api_client, admin_user):
    start = api_client.post(
        "/api/v1/auth/token/",
        {"username": "admin", "password": "StrongPass123!"},
        format="json",
    )
    actual_code = re.search(r"\b(\d{6})\b", mail.outbox[0].body).group(1)
    wrong_code = "000000" if actual_code != "000000" else "000001"
    response = api_client.post(
        "/api/v1/auth/token/verify/",
        {"challenge": start.json()["challenge"], "code": wrong_code},
        format="json",
    )

    assert response.status_code == 400
    assert "token" not in response.json()
    assert not Token.objects.filter(user=admin_user).exists()


def test_tampered_challenge_does_not_issue_api_token(api_client, admin_user):
    response = api_client.post(
        "/api/v1/auth/token/verify/",
        {"challenge": "tampered.challenge.value", "code": "123456"},
        format="json",
    )
    assert response.status_code == 400
    assert not Token.objects.filter(user=admin_user).exists()


def test_basic_authentication_is_not_enabled(api_client, admin_user):
    credentials = base64.b64encode(b"admin:StrongPass123!").decode("ascii")
    response = api_client.get(
        "/api/v1/assets/",
        HTTP_AUTHORIZATION=f"Basic {credentials}",
    )

    assert response.status_code in (401, 403)
    configured = settings.REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"]
    assert "rest_framework.authentication.BasicAuthentication" not in configured


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_expired_otp_does_not_issue_api_token(api_client, admin_user):
    start = api_client.post(
        "/api/v1/auth/token/",
        {"username": "admin", "password": "StrongPass123!"},
        format="json",
    )
    otp = LoginOTP.objects.get(user=admin_user, is_used=False)
    otp.expires_at = timezone.now() - timedelta(minutes=1)
    otp.save(update_fields=["expires_at"])
    code = re.search(r"\b(\d{6})\b", mail.outbox[0].body).group(1)

    response = api_client.post(
        "/api/v1/auth/token/verify/",
        {"challenge": start.json()["challenge"], "code": code},
        format="json",
    )

    assert response.status_code == 400
    assert not Token.objects.filter(user=admin_user).exists()
