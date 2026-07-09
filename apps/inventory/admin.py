"""Django admin configuration for inventory."""

from django.contrib import admin

from .models import Product, StockMovement


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "model_no", "category", "quantity", "low_stock_threshold", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "model_no")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("product", "reason", "delta", "quantity_after", "actor", "created_at")
    list_filter = ("reason", "created_at")
    search_fields = ("product__name", "product__model_no", "note", "actor__username")
    readonly_fields = ("product", "reason", "delta", "quantity_after", "actor", "note", "created_at")
