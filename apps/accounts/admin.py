"""Django admin configuration for accounts."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "department", "can_issue_orders", "is_superuser", "is_active")
    list_filter = ("can_issue_orders", "is_superuser", "is_staff", "is_active")
    search_fields = ("username", "email", "first_name", "last_name", "department")
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "Staff Profile & Permissions",
            {"fields": ("phone", "address", "department", "avatar", "can_issue_orders")},
        ),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (
            "Staff Profile & Permissions",
            {"fields": ("email", "phone", "address", "department", "can_issue_orders")},
        ),
    )
