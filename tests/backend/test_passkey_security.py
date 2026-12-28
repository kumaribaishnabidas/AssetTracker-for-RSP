import base64
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.urls import reverse

from assets.models import EmployeeProfile


def b64url(value):
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


@pytest.mark.django_db
def test_registration_options_uses_cryptographic_challenge_and_configured_rp(client, staff_user, settings):
    settings.WEBAUTHN_RP_ID = "assets.example.test"
    client.force_login(staff_user)
    options = SimpleNamespace()
    with patch("assets.views.auth.secrets.token_bytes", return_value=b"r" * 32) as token, patch(
        "assets.views.auth.generate_registration_options", return_value=options
    ) as generate, patch("assets.views.auth.options_to_json", return_value='{"challenge":"test"}'):
        response = client.get(reverse("passkey_register_options"))

    assert response.status_code == 200
    token.assert_called_once_with(32)
    assert client.session["passkey_reg_challenge"] == b64url(b"r" * 32)
    assert generate.call_args.kwargs["rp_id"] == "assets.example.test"
    assert generate.call_args.kwargs["challenge"] == b"r" * 32


@pytest.mark.django_db
def test_registration_verification_delegates_origin_and_rp_checks(client, staff_user, settings):
    settings.WEBAUTHN_RP_ID = "assets.example.test"
    settings.WEBAUTHN_ORIGIN = "https://assets.example.test"
    client.force_login(staff_user)
    session = client.session
    session["passkey_reg_challenge"] = b64url(b"c" * 32)
    session.save()
    verified = SimpleNamespace(
        credential_id=b"credential-id",
        credential_public_key=b"public-key-bytes",
        sign_count=4,
    )
    with patch("assets.views.auth.verify_registration_response", return_value=verified) as verify:
        response = client.post(
            reverse("passkey_register_verify"),
            data='{"id":"credential","rawId":"Y3JlZGVudGlhbA","type":"public-key","response":{}}',
            content_type="application/json",
        )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert verify.call_args.kwargs["expected_challenge"] == b"c" * 32
    assert verify.call_args.kwargs["expected_rp_id"] == "assets.example.test"
    assert verify.call_args.kwargs["expected_origin"] == "https://assets.example.test"
    profile = EmployeeProfile.objects.get(user=staff_user)
    assert profile.webauthn_public_key == b64url(b"public-key-bytes")
    assert profile.webauthn_sign_count == 4


@pytest.mark.django_db
def test_authentication_options_are_bound_to_the_requested_employee(client, staff_user):
    profile = staff_user.profile
    profile.webauthn_credential_id = b64url(b"stored-credential")
    profile.webauthn_public_key = b64url(b"stored-public-key")
    profile.save()
    with patch("assets.views.auth.secrets.token_bytes", return_value=b"a" * 32), patch(
        "assets.views.auth.generate_authentication_options"
    ) as generate, patch(
        "assets.views.auth.options_to_json",
        return_value='{"challenge":"auth-challenge","rpId":"example.test","allowCredentials":[]}',
    ):
        response = client.get(
            reverse("passkey_login_options"),
            {"employee_id": profile.employee_id},
        )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert generate.call_args.kwargs["challenge"] == b"a" * 32
    descriptor = generate.call_args.kwargs["allow_credentials"][0]
    assert descriptor.id == b"stored-credential"
    assert client.session["passkey_login_employee_id"] == profile.employee_id


@pytest.mark.django_db
def test_authentication_verification_uses_expected_origin_rp_and_updates_counter(
    client, staff_user, settings
):
    settings.WEBAUTHN_RP_ID = "assets.example.test"
    settings.WEBAUTHN_ORIGIN = "https://assets.example.test"
    profile = staff_user.profile
    profile.webauthn_credential_id = b64url(b"credential-id")
    profile.webauthn_public_key = b64url(b"public-key")
    profile.webauthn_sign_count = 2
    profile.save()
    session = client.session
    session["passkey_login_challenge"] = b64url(b"z" * 32)
    session["passkey_login_employee_id"] = profile.employee_id
    session.save()
    verified = SimpleNamespace(credential_id=b"credential-id", new_sign_count=3)
    with patch("assets.views.auth.verify_authentication_response", return_value=verified) as verify:
        response = client.post(
            reverse("passkey_login_verify"),
            data='{"id":"credential","rawId":"Y3JlZGVudGlhbC1pZA","type":"public-key","response":{}}',
            content_type="application/json",
        )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert verify.call_args.kwargs["expected_challenge"] == b"z" * 32
    assert verify.call_args.kwargs["expected_rp_id"] == "assets.example.test"
    assert verify.call_args.kwargs["expected_origin"] == "https://assets.example.test"
    profile.refresh_from_db()
    assert profile.webauthn_sign_count == 3
    assert client.session.get("_auth_user_id") == str(staff_user.pk)


@pytest.mark.django_db
def test_invalid_origin_or_rp_response_is_rejected(client, staff_user):
    profile = staff_user.profile
    profile.webauthn_credential_id = b64url(b"credential-id")
    profile.webauthn_public_key = b64url(b"public-key")
    profile.save()
    session = client.session
    session["passkey_login_challenge"] = b64url(b"x" * 32)
    session["passkey_login_employee_id"] = profile.employee_id
    session.save()
    with patch(
        "assets.views.auth.verify_authentication_response",
        side_effect=ValueError("Unexpected origin or RP ID hash"),
    ):
        response = client.post(
            reverse("passkey_login_verify"),
            data='{"id":"credential","rawId":"Y3JlZGVudGlhbC1pZA","type":"public-key","response":{}}',
            content_type="application/json",
        )

    assert response.status_code == 401
    assert "_auth_user_id" not in client.session
