"""Tests for order placement, atomic stock reservation, issuance workflow, and RBAC."""

from datetime import timedelta

import pytest
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.utils import timezone

from apps.inventory.models import StockMovement
from apps.orders.models import Order
from apps.orders.services import (
    InsufficientStockError,
    InvalidStatusTransitionError,
    OrderError,
    cancel_staff_order,
    place_order,
    update_order_status,
)


@pytest.mark.django_db
def test_place_order_reserves_stock_and_snapshots_model_no(staff_user, sample_product):
    order = place_order(
        staff=staff_user,
        product_id=sample_product.pk,
        quantity=3,
        notes="  Sprint hardware  ",
    )
    sample_product.refresh_from_db()

    assert order.status == Order.Status.PENDING
    assert order.model_no_snapshot == sample_product.model_no
    assert order.notes == "Sprint hardware"
    assert sample_product.quantity == 7

    movement = StockMovement.objects.get(product=sample_product, reason=StockMovement.Reason.ORDER_RESERVED)
    assert movement.delta == -3
    assert movement.quantity_after == 7
    assert movement.actor == staff_user


@pytest.mark.django_db
def test_place_order_validates_stock_quantity_and_active_flag(
    staff_user, sample_product, inactive_product
):
    with pytest.raises(OrderError, match="at least 1"):
        place_order(staff=staff_user, product_id=sample_product.pk, quantity=0)

    with pytest.raises(InsufficientStockError):
        place_order(staff=staff_user, product_id=sample_product.pk, quantity=99)

    with pytest.raises(OrderError, match="unavailable or archived"):
        place_order(staff=staff_user, product_id=inactive_product.pk, quantity=1)

    sample_product.refresh_from_db()
    assert sample_product.quantity == 10


@pytest.mark.django_db
def test_staff_can_cancel_own_pending_order_only(
    staff_client, staff_user, other_staff_user, issuer_user, sample_product
):
    own_order = place_order(staff=staff_user, product_id=sample_product.pk, quantity=4)
    other_order = place_order(staff=other_staff_user, product_id=sample_product.pk, quantity=2)
    sample_product.refresh_from_db()
    assert sample_product.quantity == 4

    # Cannot cancel another user's order
    forbidden_resp = staff_client.post(reverse("orders:cancel_my_order", args=[other_order.pk]))
    assert forbidden_resp.status_code == 403

    # Cancel own pending order restores stock
    resp = staff_client.post(reverse("orders:cancel_my_order", args=[own_order.pk]))
    assert resp.status_code == 302
    own_order.refresh_from_db()
    sample_product.refresh_from_db()
    assert own_order.status == Order.Status.CANCELLED
    assert sample_product.quantity == 8

    # Issued orders cannot be cancelled by staff
    update_order_status(actor=issuer_user, order_id=other_order.pk, new_status=Order.Status.ISSUED)
    with pytest.raises(InvalidStatusTransitionError):
        cancel_staff_order(actor=other_staff_user, order_id=other_order.pk)


@pytest.mark.django_db
def test_issuer_status_transitions_and_reopen_guard(
    staff_user, issuer_user, sample_product
):
    order = place_order(staff=staff_user, product_id=sample_product.pk, quantity=2)

    with pytest.raises(PermissionDenied):
        update_order_status(actor=staff_user, order_id=order.pk, new_status=Order.Status.ISSUED)

    issued = update_order_status(actor=issuer_user, order_id=order.pk, new_status=Order.Status.ISSUED)
    assert issued.status == Order.Status.ISSUED
    assert issued.issued_by == issuer_user
    assert issued.issued_at is not None

    cancelled = update_order_status(
        actor=issuer_user, order_id=order.pk, new_status=Order.Status.CANCELLED
    )
    assert cancelled.status == Order.Status.CANCELLED
    assert cancelled.issued_by is None
    sample_product.refresh_from_db()
    assert sample_product.quantity == 10

    with pytest.raises(InvalidStatusTransitionError, match="cannot be reopened"):
        update_order_status(actor=issuer_user, order_id=order.pk, new_status=Order.Status.ISSUED)


@pytest.mark.django_db
def test_my_orders_isolation_and_post_creation(
    staff_client, staff_user, other_staff_user, sample_product, low_stock_product
):
    other_order = place_order(
        staff=other_staff_user, product_id=low_stock_product.pk, quantity=1, notes="Other"
    )
    url = reverse("orders:my_orders")

    post_resp = staff_client.post(
        url,
        data={
            "product": sample_product.pk,
            "quantity": 2,
            "notes": "My laptop",
            "model_no_snapshot": "FORGED-123",
        },
    )
    assert post_resp.status_code == 302
    created = Order.objects.get(staff=staff_user)
    assert created.model_no_snapshot == sample_product.model_no
    assert created.notes == "My laptop"

    list_resp = staff_client.get(url)
    html = list_resp.content.decode()
    assert list(list_resp.context["page_obj"]) == [created]
    assert f"Cancel order #{created.pk}" in html
    assert f"Cancel order #{other_order.pk}" not in html
    assert "Showing 1 order" in html


@pytest.mark.django_db
def test_order_queue_rbac_search_and_no_five_day_cutoff(
    client, staff_client, issuer_client, staff_user, issuer_user, sample_product
):
    queue_url = reverse("orders:order_queue")
    assert client.get(queue_url).status_code == 302
    assert staff_client.get(queue_url).status_code == 403

    old_order = place_order(staff=staff_user, product_id=sample_product.pk, quantity=1, notes="Old issued")
    update_order_status(actor=issuer_user, order_id=old_order.pk, new_status=Order.Status.ISSUED)
    Order.objects.filter(pk=old_order.pk).update(created_at=timezone.now() - timedelta(days=30))

    resp = issuer_client.get(queue_url, {"q": staff_user.username, "search_type": "ordered_by"})
    assert resp.status_code == 200
    html = resp.content.decode()
    assert f"#{old_order.pk}" in html
    assert sample_product.name in html
    assert f"by {issuer_user.username}" in html

    status_url = reverse("orders:update_status", args=[old_order.pk])
    assert staff_client.post(status_url, {"status": Order.Status.PENDING}).status_code == 403
    assert issuer_client.post(status_url, {"status": Order.Status.PENDING}).status_code == 302
    old_order.refresh_from_db()
    assert old_order.status == Order.Status.PENDING
