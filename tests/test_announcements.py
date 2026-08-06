"""Tests for notice board announcements, context processor, and RBAC."""

import pytest
from django.urls import reverse

from apps.announcements.models import Announcement


@pytest.mark.django_db
def test_announcements_require_login_and_restrict_editing(
    client, staff_client, issuer_client, admin_client
):
    board_url = reverse("announcements:notice_board")
    edit_url = reverse("announcements:edit_notice")

    assert client.get(board_url).status_code == 302
    assert client.get(edit_url).status_code == 302

    assert staff_client.get(board_url).status_code == 200
    assert staff_client.get(edit_url).status_code == 403
    assert issuer_client.get(edit_url).status_code == 200
    assert admin_client.get(edit_url).status_code == 200


@pytest.mark.django_db
def test_issuer_can_publish_and_deactivate_announcement(
    client, issuer_client, staff_client, issuer_user
):
    edit_url = reverse("announcements:edit_notice")
    resp = issuer_client.post(
        edit_url,
        data={
            "title": "Maintenance Window",
            "message": "Stockroom closes at 16:00 today.",
            "priority": Announcement.Priority.WARNING,
            "is_active": "on",
        },
    )
    assert resp.status_code == 302

    notice = Announcement.objects.get(title="Maintenance Window")
    assert notice.updated_by == issuer_user
    assert notice.is_active is True

    # Visible to authenticated staff, hidden on anonymous login page
    staff_html = staff_client.get(reverse("orders:my_orders")).content.decode()
    assert "Maintenance Window" in staff_html
    assert "Stockroom closes at 16:00 today." in staff_html

    anon_html = client.get(reverse("accounts:login")).content.decode()
    assert "Maintenance Window" not in anon_html

    # Deactivating hides banner
    issuer_client.post(
        edit_url,
        data={
            "title": "Maintenance Window",
            "message": "Stockroom closes at 16:00 today.",
            "priority": Announcement.Priority.INFO,
        },
    )
    notice.refresh_from_db()
    assert notice.is_active is False
    staff_after = staff_client.get(reverse("orders:my_orders")).content.decode()
    assert "Stockroom closes at 16:00 today." not in staff_after
