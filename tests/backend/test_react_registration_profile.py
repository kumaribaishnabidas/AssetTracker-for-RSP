import pytest
from rest_framework.test import APIClient

from assets.models import EmployeeProfile

pytestmark = pytest.mark.django_db


def test_react_registration_creates_viewer_role_and_ignores_role_input():
    response = APIClient().post(
        "/api/v1/auth/register/",
        {
            "email": "new.employee@example.com",
            "first_name": "New",
            "last_name": "Employee",
            "password": "StrongPass123!Secure",
            "password_confirm": "StrongPass123!Secure",
            "role": "ADMIN",
        },
        format="json",
    )

    assert response.status_code == 201
    profile = EmployeeProfile.objects.get(employee_id=response.data["employee_id"])
    assert profile.role == "VIEWER"


def test_react_registration_rejects_mismatched_passwords():
    response = APIClient().post(
        "/api/v1/auth/register/",
        {
            "email": "mismatch@example.com",
            "password": "StrongPass123!Secure",
            "password_confirm": "DifferentPass123!",
        },
        format="json",
    )

    assert response.status_code == 400


def test_self_profile_can_update_contact_fields_but_not_role(staff_user, department):
    client = APIClient()
    client.force_authenticate(user=staff_user)

    response = client.patch(
        "/api/v1/profile/me/",
        {
            "phone": "9876543210",
            "department": department.pk,
            "first_name": "Updated",
            "role": "ADMIN",
        },
        format="json",
    )

    assert response.status_code == 400
    staff_user.profile.refresh_from_db()
    assert staff_user.profile.role == "STAFF"


def test_self_profile_updates_allowed_fields(staff_user, department):
    client = APIClient()
    client.force_authenticate(user=staff_user)

    response = client.patch(
        "/api/v1/profile/me/",
        {
            "phone": "9876543210",
            "department": department.pk,
            "first_name": "Updated",
        },
        format="json",
    )

    assert response.status_code == 200
    staff_user.profile.refresh_from_db()
    staff_user.refresh_from_db()
    assert staff_user.profile.phone == "9876543210"
    assert staff_user.profile.department_id == department.pk
    assert staff_user.first_name == "Updated"
