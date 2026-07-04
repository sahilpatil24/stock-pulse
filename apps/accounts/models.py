"""Custom User model unifying authentication, profile fields, and issuer role."""

import uuid
from pathlib import Path

from django.contrib.auth.models import AbstractUser
from django.db import models

from .validators import validate_avatar_file


def avatar_upload_path(instance: "User", filename: str) -> str:
    """Generate collision-free upload paths for user avatars."""
    ext = Path(filename).suffix.lower() or ".png"
    return f"avatars/{uuid.uuid4().hex}{ext}"


class User(AbstractUser):
    """Application user with integrated staff profile and order-issuance permission."""

    email = models.EmailField("email address", unique=True)
    phone = models.CharField(max_length=20, blank=True)
    address = models.CharField(max_length=255, blank=True)
    department = models.CharField(max_length=100, blank=True)
    avatar = models.ImageField(
        upload_to=avatar_upload_path,
        blank=True,
        validators=[validate_avatar_file],
    )
    can_issue_orders = models.BooleanField(
        default=False,
        help_text="Allow this staff member to view all orders and update issuance status.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["username"]

    def save(self, *args, **kwargs) -> None:
        if self.email:
            self.email = self.email.strip().lower()
        if self.is_superuser:
            self.can_issue_orders = True
        super().save(*args, **kwargs)

    @property
    def can_issue(self) -> bool:
        """Return True if the user can manage/issue orders."""
        return bool(self.is_superuser or self.can_issue_orders)

    @property
    def role_label(self) -> str:
        """Human-readable role badge label."""
        if self.is_superuser:
            return "Admin"
        if self.can_issue_orders:
            return "Issuer"
        return "Staff"
