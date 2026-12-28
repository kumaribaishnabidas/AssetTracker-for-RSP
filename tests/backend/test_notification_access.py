import pytest
from django.urls import reverse

from assets.models import Notification

pytestmark = pytest.mark.django_db


def test_notification_read_requires_post(client, staff_user):
    note = Notification.objects.create(
        recipient=staff_user,
        category="SYSTEM",
        title="Private alert",
        message="Only for this user",
    )
    client.force_login(staff_user)

    response = client.get(reverse("notification_mark_read", args=[note.pk]))

    assert response.status_code == 405
    note.refresh_from_db()
    assert note.is_read is False


def test_user_cannot_mark_another_users_notification_read(client, staff_user, viewer_user):
    note = Notification.objects.create(
        recipient=viewer_user,
        category="SYSTEM",
        title="Private alert",
        message="Only for another user",
    )
    client.force_login(staff_user)

    response = client.post(reverse("notification_mark_read", args=[note.pk]))

    assert response.status_code == 404
    note.refresh_from_db()
    assert note.is_read is False


def test_user_can_mark_own_notification_read(client, staff_user):
    note = Notification.objects.create(
        recipient=staff_user,
        category="SYSTEM",
        title="My alert",
        message="For this user",
    )
    client.force_login(staff_user)

    response = client.post(reverse("notification_mark_read", args=[note.pk]))

    assert response.status_code == 302
    note.refresh_from_db()
    assert note.is_read is True


def test_user_can_mark_broadcast_notification_read(client, staff_user):
    note = Notification.objects.create(
        recipient=None,
        category="SYSTEM",
        title="Shared alert",
        message="For all users",
    )
    client.force_login(staff_user)

    response = client.post(reverse("notification_mark_read", args=[note.pk]))

    assert response.status_code == 302
    note.refresh_from_db()
    assert note.is_read is True
