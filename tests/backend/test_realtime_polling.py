import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_realtime_dashboard_endpoint_returns_json_snapshot_not_stream(staff_user):
    client = APIClient()
    client.force_authenticate(user=staff_user)

    response = client.get("/api/v1/realtime/events/")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/json")
    assert not response.streaming
    assert isinstance(response.data, dict)


def test_realtime_dashboard_once_parameter_remains_compatible(staff_user):
    client = APIClient()
    client.force_authenticate(user=staff_user)

    response = client.get("/api/v1/realtime/events/?once=1")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/json")
    assert not response.streaming
    assert isinstance(response.data, dict)
