"""Inventory product catalog and stock movement audit trail models."""

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class Product(models.Model):
    """Tracked inventory item with stock threshold and soft-archive support."""

    class Category(models.TextChoices):
        HARDWARE = "Hardware", "Hardware"
        SOFTWARE = "Software", "Software"
        CONSUMABLE = "Consumable", "Consumable"
        OTHER = "Other", "Other"

    name = models.CharField(max_length=120, db_index=True)
    model_no = models.CharField(max_length=120, unique=True)
    category = models.CharField(max_length=20, choices=Category.choices)
    quantity = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(
        default=5,
        help_text="Alert threshold for low-stock warnings.",
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "model_no"]
        constraints = [
            models.UniqueConstraint(
                Lower("model_no"),
                name="uniq_product_model_no_ci",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.model_no})"

    def save(self, *args, **kwargs) -> None:
        self.clean()
        super().save(*args, **kwargs)

    def clean(self) -> None:
        if self.name:
            self.name = self.name.strip()
        if self.model_no:
            self.model_no = self.model_no.strip()

    @property
    def stock_status(self) -> str:
        if self.quantity == 0:
            return "out_of_stock"
        if self.quantity <= self.low_stock_threshold:
            return "low_stock"
        return "in_stock"


class StockMovement(models.Model):
    """Immutable ledger of every stock change on a product."""

    class Reason(models.TextChoices):
        INITIAL = "initial", "Initial Stock"
        RESTOCK = "restock", "Restock"
        ADJUSTMENT = "adjustment", "Manual Adjustment"
        ORDER_RESERVED = "order_reserved", "Order Reserved"
        ORDER_RELEASED = "order_released", "Order Released"

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="movements",
    )
    reason = models.CharField(max_length=24, choices=Reason.choices)
    delta = models.IntegerField()
    quantity_after = models.PositiveIntegerField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        sign = "+" if self.delta >= 0 else ""
        return f"{self.product.model_no}: {sign}{self.delta} ({self.get_reason_display()})"
