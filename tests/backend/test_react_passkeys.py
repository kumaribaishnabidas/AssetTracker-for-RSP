import base64
from types import SimpleNamespace

import pytest
from django.core import signing
from rest_framework.test import APIClient

from assets.models import EmployeeProfile

pytestmark = pytest.mark.django_db


def b64(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def auth_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def test_passkey_registration_options_are_bound_to_authenticated_user(staff_user, monkeypatch):
    monkeypatch.setattr("assets.api_views.generate_registration_options", lambda **kwargs: object())
    monkeypatch.setattr("assets.api_views.options_to_json", lambda options: '{"challenge":"encoded"}')

    response = auth_client(staff_user).get("/api/v1/auth/passkey/register/options/")

    assert response.status_code == 200
    token = signing.loads(response.data["challenge_token"], salt="assets.api_passkey_registration", max_age=300)
    assert token["user_id"] == staff_user.pk


def test_passkey_registration_verifies_expected_origin_and_stores_credential(staff_user, monkeypatch, settings):
    settings.WEBAUTHN_RP_ID = "assets.example.com"
    settings.WEBAUTHN_ORIGIN = "https://assets.example.com"
    challenge = b"registration-challenge"
    token = signing.dumps(
        {"user_id": staff_user.pk, "challenge": b64(challenge)},
        salt="assets.api_passkey_registration",
    )
    captured = {}

    def verify(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(credential_id=b"credential", credential_public_key=b"public-key", sign_count=3)

    monkeypatch.setattr("assets.api_views.verify_registration_response", verify)
    response = auth_client(staff_user).post(
        "/api/v1/auth/passkey/register/verify/",
        {"challenge_token": token, "credential": {"id": "credential"}},
        format="json",
    )

    assert response.status_code == 200
    assert captured["expected_challenge"] == challenge
    assert captured["expected_rp_id"] == "assets.example.com"
    assert captured["expected_origin"] == "https://assets.example.com"
    staff_user.profile.refresh_from_db()
    assert staff_user.profile.webauthn_credential_id == b64(b"credential")
    assert staff_user.profile.webauthn_sign_count == 3


def test_passkey_login_options_are_bound_to_employee_credential(staff_user, monkeypatch):
    staff_user.profile.webauthn_credential_id = b64(b"credential")
    staff_user.profile.webauthn_public_key = b64(b"public-key")
    staff_user.profile.save()
    captured = {}

    def options(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr("assets.api_views.generate_authentication_options", options)
    monkeypatch.setattr("assets.api_views.options_to_json", lambda value: '{"challenge":"encoded"}')
    response = APIClient().get(
        f"/api/v1/auth/passkey/login/options/?employee_id={staff_user.profile.employee_id}"
    )

    assert response.status_code == 200
    assert captured["allow_credentials"][0].id == b"credential"
    token = signing.loads(response.data["challenge_token"], salt="assets.api_passkey_login", max_age=300)
    assert token["user_id"] == staff_user.pk


def test_passkey_login_verification_still_requires_email_otp(staff_user, monkeypatch, settings):
    settings.WEBAUTHN_RP_ID = "assets.example.com"
    settings.WEBAUTHN_ORIGIN = "https://assets.example.com"
    staff_user.profile.webauthn_credential_id = b64(b"credential")
    staff_user.profile.webauthn_public_key = b64(b"public-key")
    staff_user.profile.save()
    token = signing.dumps(
        {
            "user_id": staff_user.pk,
            "profile_id": staff_user.profile.pk,
            "challenge": b64(b"login-challenge"),
        },
        salt="assets.api_passkey_login",
    )
    monkeypatch.setattr(
        "assets.api_views.verify_authentication_response",
        lambda **kwargs: SimpleNamespace(credential_id=b"credential", new_sign_count=5),
    )
    monkeypatch.setattr("assets.api_views.send_login_otp", lambda user: None)

    response = APIClient().post(
        "/api/v1/auth/passkey/login/verify/",
        {"challenge_token": token, "credential": {"id": "credential"}},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["otp_required"] is True
    assert "challenge" in response.data
    staff_user.profile.refresh_from_db()
    assert staff_user.profile.webauthn_sign_count == 5
