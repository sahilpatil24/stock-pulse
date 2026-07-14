"""Django admin configuration for orders."""

from django.contrib import admin

from .models import Order


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "product",
        "model_no_snapshot",
        "quantity",
        "staff",
        "status",
        "issued_by",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("product__name", "model_no_snapshot", "staff__username", "notes")
    readonly_fields = ("model_no_snapshot", "created_at", "updated_at")
