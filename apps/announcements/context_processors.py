"""Template context processor exposing the current active announcement."""

from django.db import DatabaseError
from django.http import HttpRequest

from .models import Announcement


def active_announcement(request: HttpRequest) -> dict[str, Announcement | None]:
    """Provide the most recent active announcement to authenticated views."""
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {"active_announcement": None}
    try:
        notice = Announcement.objects.filter(is_active=True).first()
    except DatabaseError:
        notice = None
    return {"active_announcement": notice}
