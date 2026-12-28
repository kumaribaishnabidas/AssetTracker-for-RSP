import pytest
from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory
from django.urls import reverse

from assets.admin import EmployeeProfileAdmin
from assets.models import Asset, EmployeeProfile


@pytest.mark.django_db
def test_registration_creates_viewer_and_ignores_submitted_role(client):
    response = client.post(
        reverse("register"),
        {
            "first_name": "New",
            "last_name": "Employee",
            "employee_id": "EMP-NEW-001",
            "email": "new.employee@example.com",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
            "role": "ADMIN",
        },
    )

    assert response.status_code == 302
    profile = EmployeeProfile.objects.get(employee_id="EMP-NEW-001")
    assert profile.role == "VIEWER"


@pytest.mark.django_db
def test_viewer_cannot_write_through_django_view_or_rest_api(client, api_client, viewer_user):
    client.force_login(viewer_user)
    django_response = client.post(
        reverse("asset_add"),
        {"name": "Viewer must not create this asset"},
    )
    assert django_response.status_code == 302
    assert not Asset.objects.filter(name="Viewer must not create this asset").exists()

    api_client.force_authenticate(user=viewer_user)
    api_response = api_client.post(
        "/api/v1/assets/",
        {"name": "Viewer must not create this asset"},
        format="json",
    )
    assert api_response.status_code == 403
    assert not Asset.objects.filter(name="Viewer must not create this asset").exists()


@pytest.mark.django_db
def test_only_admin_role_can_manage_employee_profiles_in_django_admin(make_user):
    staff_user = make_user("role-editor-staff", role="STAFF")
    admin_user = make_user("role-editor-admin", role="ADMIN")
    staff_user.is_staff = True
    staff_user.save(update_fields=["is_staff"])
    admin_user.is_staff = True
    admin_user.save(update_fields=["is_staff"])

    model_admin = EmployeeProfileAdmin(EmployeeProfile, AdminSite())
    request = RequestFactory().post("/admin/assets/employeeprofile/")
    request.user = staff_user
    assert model_admin.has_change_permission(request, staff_user.profile) is False
    assert model_admin.has_add_permission(request) is False

    request.user = admin_user
    assert model_admin.has_change_permission(request, staff_user.profile) is True
    assert model_admin.has_add_permission(request) is True


@pytest.mark.django_db
def test_user_without_profile_cannot_gain_staff_role_through_profile_page(client, django_user_model):
    user = django_user_model.objects.create_user(
        username="profile-only-user",
        email="profile.only@example.com",
        password="StrongPass123!",
    )
    client.force_login(user)

    response = client.post(reverse("profile"), {"email": "profile.only@example.com"})

    assert response.status_code == 302
    profile = EmployeeProfile.objects.get(user=user)
    assert profile.role == "VIEWER"
