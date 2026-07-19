"""Django admin configuration for announcements."""

from django.contrib import admin

from .models import Announcement


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "priority", "is_active", "updated_by", "updated_at")
    list_filter = ("priority", "is_active")
    search_fields = ("title", "message")
