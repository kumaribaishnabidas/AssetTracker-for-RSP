import pytest
from django.core.management import get_commands
from django.urls import reverse

from assets.models import Asset, DailySeedLog

pytestmark = pytest.mark.django_db


def test_dashboard_request_does_not_seed_demo_assets(client, staff_user):
    client.force_login(staff_user)
    before_count = Asset.objects.count()

    response = client.get(reverse("legacy_dashboard"))

    assert response.status_code == 200
    assert Asset.objects.count() == before_count
    assert DailySeedLog.objects.count() == 0


def test_root_redirects_to_react_application(client):
    response = client.get(reverse("dashboard"))

    assert response.status_code == 302
    assert response["Location"] == "/app/"


def test_explicit_seed_assets_management_command_remains_available():
    assert "seed_assets" in get_commands()
