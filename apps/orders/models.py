"""Order model with full lifecycle status, stock snapshot, and audit metadata."""

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.inventory.models import Product


class Order(models.Model):
    """Inventory stock request placed by staff and fulfilled by authorized issuers."""

    class Status(models.TextChoices):
        PENDING = "Pending", "Not Issued"
        ISSUED = "Issued", "Issued"
        CANCELLED = "Cancelled", "Cancelled"

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    staff = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    model_no_snapshot = models.CharField(max_length=120, editable=False)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    notes = models.CharField(max_length=255, blank=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issued_orders",
    )
    issued_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"Order #{self.pk}: {self.product.name} x{self.quantity} ({self.staff.username})"

    def save(self, *args, **kwargs) -> None:
        if self.product_id and not self.model_no_snapshot:
            self.model_no_snapshot = self.product.model_no
        super().save(*args, **kwargs)

    @property
    def is_cancellable_by_owner(self) -> bool:
        """Pending orders can be cancelled by the requesting staff member."""
        return self.status == self.Status.PENDING
