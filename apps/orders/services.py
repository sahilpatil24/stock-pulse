"""Transactional service layer for atomic order placement and status transitions."""

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.inventory.models import Product, StockMovement

from .models import Order


class OrderError(Exception):
    """Base domain error for order operations."""


class InsufficientStockError(OrderError):
    """Raised when requested order quantity exceeds available product stock."""


class InvalidStatusTransitionError(OrderError):
    """Raised when an order status change violates workflow rules."""


@transaction.atomic
def place_order(
    *,
    staff: User,
    product_id: int,
    quantity: int,
    notes: str = "",
) -> Order:
    """Atomically reserve stock and create a pending order."""
    if quantity < 1:
        raise OrderError("Order quantity must be at least 1.")

    product = Product.objects.select_for_update().filter(pk=product_id, is_active=True).first()
    if product is None:
        raise OrderError("Selected product is unavailable or archived.")

    if quantity > product.quantity:
        raise InsufficientStockError(
            f"Requested {quantity} unit(s) of {product.name}, but only {product.quantity} available."
        )

    product.quantity -= quantity
    product.save(update_fields=["quantity", "updated_at"])

    order = Order.objects.create(
        product=product,
        staff=staff,
        model_no_snapshot=product.model_no,
        quantity=quantity,
        status=Order.Status.PENDING,
        notes=notes.strip(),
    )

    StockMovement.objects.create(
        product=product,
        reason=StockMovement.Reason.ORDER_RESERVED,
        delta=-quantity,
        quantity_after=product.quantity,
        actor=staff,
        note=f"Order #{order.pk} placed",
    )
    return order


@transaction.atomic
def update_order_status(*, actor: User, order_id: int, new_status: str) -> Order:
    """Transition an order status as an authorized issuer/admin with stock sync."""
    if not actor.can_issue:
        raise PermissionDenied("You do not have permission to update order status.")

    if new_status not in dict(Order.Status.choices):
        raise InvalidStatusTransitionError("Invalid order status.")

    order = Order.objects.select_for_update().select_related("product").get(pk=order_id)
    old_status = order.status

    if old_status == new_status:
        return order

    if old_status == Order.Status.CANCELLED:
        raise InvalidStatusTransitionError("Cancelled orders cannot be reopened.")

    if new_status == Order.Status.ISSUED:
        order.status = Order.Status.ISSUED
        order.issued_by = actor
        order.issued_at = timezone.now()
        order.save(update_fields=["status", "issued_by", "issued_at", "updated_at"])
        return order

    if new_status == Order.Status.PENDING:
        order.status = Order.Status.PENDING
        order.issued_by = None
        order.issued_at = None
        order.save(update_fields=["status", "issued_by", "issued_at", "updated_at"])
        return order

    if new_status == Order.Status.CANCELLED:
        product = Product.objects.select_for_update().get(pk=order.product_id)
        product.quantity += order.quantity
        product.save(update_fields=["quantity", "updated_at"])

        order.status = Order.Status.CANCELLED
        order.issued_by = None
        order.issued_at = None
        order.save(update_fields=["status", "issued_by", "issued_at", "updated_at"])

        StockMovement.objects.create(
            product=product,
            reason=StockMovement.Reason.ORDER_RELEASED,
            delta=order.quantity,
            quantity_after=product.quantity,
            actor=actor,
            note=f"Order #{order.pk} cancelled by {actor.username}",
        )
        return order

    raise InvalidStatusTransitionError("Unsupported status transition.")


@transaction.atomic
def cancel_staff_order(*, actor: User, order_id: int) -> Order:
    """Allow the requesting staff member to cancel their own pending order."""
    order = Order.objects.select_for_update().select_related("product").get(pk=order_id)

    if order.staff_id != actor.pk and not actor.can_issue:
        raise PermissionDenied("You can only cancel your own orders.")

    if order.status != Order.Status.PENDING:
        raise InvalidStatusTransitionError("Only pending (Not Issued) orders can be cancelled.")

    product = Product.objects.select_for_update().get(pk=order.product_id)
    product.quantity += order.quantity
    product.save(update_fields=["quantity", "updated_at"])

    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "updated_at"])

    StockMovement.objects.create(
        product=product,
        reason=StockMovement.Reason.ORDER_RELEASED,
        delta=order.quantity,
        quantity_after=product.quantity,
        actor=actor,
        note=f"Order #{order.pk} cancelled by owner",
    )
    return order
