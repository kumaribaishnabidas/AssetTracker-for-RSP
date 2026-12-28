import pytest
from django.urls import reverse

from assets.models import EmployeeProfile


@pytest.mark.django_db
def test_face_authentication_endpoints_are_removed(client):
    assert client.post("/api/face/enroll/", data="{}", content_type="application/json").status_code == 404
    assert client.post("/api/face/login-verify/", data="{}", content_type="application/json").status_code == 404


@pytest.mark.django_db
def test_face_authentication_ui_is_removed_and_legacy_data_is_preserved(client, staff_user):
    profile = EmployeeProfile.objects.get(user=staff_user)
    legacy_descriptor = "[0.1, 0.2, 0.3]"
    profile.face_descriptor = legacy_descriptor
    profile.save(update_fields=["face_descriptor"])

    login_page = client.get(reverse("login"))
    assert login_page.status_code == 200
    assert b"Face sign-in" not in login_page.content
    assert b"face-api" not in login_page.content

    client.force_login(staff_user)
    profile_page = client.get(reverse("profile"))
    assert profile_page.status_code == 200
    assert b"face sign-in" not in profile_page.content
    assert b"face-api" not in profile_page.content

    profile.refresh_from_db()
    assert profile.face_descriptor == legacy_descriptor
