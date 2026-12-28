from decimal import Decimal

import pytest
from django.urls import reverse

from assets.models import Consumable

pytestmark = pytest.mark.django_db


@pytest.fixture
def consumable(department):
    return Consumable.objects.create(
        name="Workshop gloves",
        department=department,
        quantity_on_hand=Decimal("8.00"),
        reorder_threshold=Decimal("2.00"),
    )


def test_consumable_adjust_requires_post(client, staff_user, consumable):
    client.force_login(staff_user)

    response = client.get(reverse("consumable_adjust", args=[consumable.pk]))

    assert response.status_code == 405
    consumable.refresh_from_db()
    assert consumable.quantity_on_hand == Decimal("8.00")


@pytest.mark.parametrize("delta", ["not-a-number", "NaN", "Infinity"])
def test_consumable_adjust_rejects_invalid_or_non_finite_values(
    client, staff_user, consumable, delta
):
    client.force_login(staff_user)

    response = client.post(
        reverse("consumable_adjust", args=[consumable.pk]),
        {"delta": delta},
    )

    assert response.status_code == 302
    consumable.refresh_from_db()
    assert consumable.quantity_on_hand == Decimal("8.00")


def test_consumable_adjust_rejects_negative_result(client, staff_user, consumable):
    client.force_login(staff_user)

    response = client.post(
        reverse("consumable_adjust", args=[consumable.pk]),
        {"delta": "-9"},
    )

    assert response.status_code == 302
    consumable.refresh_from_db()
    assert consumable.quantity_on_hand == Decimal("8.00")


def test_consumable_adjust_applies_valid_delta(client, staff_user, consumable):
    client.force_login(staff_user)

    response = client.post(
        reverse("consumable_adjust", args=[consumable.pk]),
        {"delta": "-1.25"},
    )

    assert response.status_code == 302
    consumable.refresh_from_db()
    assert consumable.quantity_on_hand == Decimal("6.75")
