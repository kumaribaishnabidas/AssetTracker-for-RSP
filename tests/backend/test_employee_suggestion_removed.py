import pytest
from django.urls import reverse


@pytest.mark.django_db
class TestEmployeeSuggestionRemoved:
    def test_public_employee_suggestion_endpoint_is_not_found(self, client, staff_user):
        response = client.get("/api/employee-suggest/?q=EMP")
        assert response.status_code == 404

    def test_login_page_has_no_employee_suggestion_lookup(self, client):
        response = client.get(reverse("login"))
        assert response.status_code == 200
        assert b"Employee ID" in response.content
        assert b"employee-suggest" not in response.content
        assert b"suggest-box" not in response.content
        assert b"suggest-item" not in response.content
