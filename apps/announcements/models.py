"""System-wide announcement / notice board model."""

from django.conf import settings
from django.db import models


class Announcement(models.Model):
    """Broadcast notice shown to authenticated staff and administrators."""

    class Priority(models.TextChoices):
        INFO = "info", "Information"
        WARNING = "warning", "Notice"
        URGENT = "danger", "Urgent"

    title = models.CharField(max_length=120, default="System Notice")
    message = models.TextField()
    priority = models.CharField(
        max_length=16,
        choices=Priority.choices,
        default=Priority.INFO,
    )
    is_active = models.BooleanField(default=True, db_index=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="announcements_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    def __str__(self) -> str:
        return f"{self.title} ({self.get_priority_display()})"
