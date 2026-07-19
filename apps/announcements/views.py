"""Views for viewing and managing system announcements."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from apps.accounts.permissions import issuer_required

from .forms import AnnouncementForm
from .models import Announcement


@login_required
def notice_board(request: HttpRequest) -> HttpResponse:
    """Display the active announcement and recent notice history."""
    active = Announcement.objects.filter(is_active=True).select_related("updated_by").first()
    history = Announcement.objects.select_related("updated_by")[:10]
    return render(
        request,
        "announcements/notice_board.html",
        {"active": active, "history": history},
    )


@issuer_required
def edit_notice(request: HttpRequest) -> HttpResponse:
    """Create or update the active system announcement."""
    current = Announcement.objects.filter(is_active=True).first()
    if request.method == "POST":
        form = AnnouncementForm(request.POST, instance=current)
        if form.is_valid():
            notice = form.save(commit=False)
            notice.updated_by = request.user
            notice.save()
            messages.success(request, "Announcement updated.")
            return redirect("announcements:notice_board")
    else:
        form = AnnouncementForm(instance=current)

    return render(request, "announcements/notice_form.html", {"form": form})
