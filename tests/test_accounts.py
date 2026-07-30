"""Tests for authentication, profile validation, and RBAC staff management."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.validators import MAX_AVATAR_BYTES, validate_avatar_file

User = get_user_model()


@pytest.mark.django_db
def test_superuser_enforces_can_issue_and_normalizes_email(admin_user, staff_user):
    assert admin_user.can_issue_orders is True
    assert admin_user.can_issue is True
    assert admin_user.role_label == "Admin"

    assert staff_user.can_issue is False
    assert staff_user.role_label == "Staff"

    mixed = User.objects.create_user(
        username="mixed_case",
        email="Mixed.User@Example.COM",
        password="TestPassword123!",
    )
    assert mixed.email == "mixed.user@example.com"


@pytest.mark.django_db
def test_registration_creates_non_privileged_staff(client):
    url = reverse("accounts:register")
    response = client.post(
        url,
        data={
            "username": "new_hire",
            "email": "NewHire@Example.com",
            "first_name": "New",
            "last_name": "Hire",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
            "is_superuser": "true",
            "can_issue_orders": "true",
        },
    )
    assert response.status_code == 302
    assert response.url == reverse("accounts:login")

    user = User.objects.get(username="new_hire")
    assert user.email == "newhire@example.com"
    assert user.is_superuser is False
    assert user.can_issue_orders is False


@pytest.mark.django_db
def test_registration_rejects_duplicate_case_insensitive_email(client, staff_user):
    response = client.post(
        reverse("accounts:register"),
        data={
            "username": "another_user",
            "email": staff_user.email.upper(),
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert response.status_code == 200
    assert "An account with this email already exists." in response.content.decode()


@pytest.mark.django_db
def test_logout_requires_post_method(staff_client):
    logout_url = reverse("accounts:logout")
    assert staff_client.get(logout_url).status_code == 405

    response = staff_client.post(logout_url)
    assert response.status_code == 302
    assert response.url == reverse("accounts:login")
    assert staff_client.get(reverse("accounts:profile")).status_code == 302


def test_avatar_validator_rejects_invalid_files(png_upload):
    validate_avatar_file(png_upload())

    bad_ext = SimpleUploadedFile("note.txt", b"hello", content_type="text/plain")
    with pytest.raises(ValidationError, match="Allowed image formats"):
        validate_avatar_file(bad_ext)

    corrupt = SimpleUploadedFile("fake.png", b"not-an-image", content_type="image/png")
    with pytest.raises(ValidationError, match="valid, non-corrupted"):
        validate_avatar_file(corrupt)

    oversized = SimpleUploadedFile("big.png", b"0" * (MAX_AVATAR_BYTES + 1), content_type="image/png")
    with pytest.raises(ValidationError, match="2 MB"):
        validate_avatar_file(oversized)


@pytest.mark.django_db
def test_profile_requires_login_and_updates_avatar(client, staff_client, staff_user, png_upload):
    assert client.get(reverse("accounts:profile")).status_code == 302
    assert client.get(reverse("accounts:profile_edit")).status_code == 302

    response = staff_client.post(
        reverse("accounts:profile_edit"),
        data={
            "username": staff_user.username,
            "email": staff_user.email,
            "first_name": "Rohan",
            "last_name": "Patil",
            "department": "Platform",
            "phone": "+91-9000011111",
            "address": "Desk 42",
            "avatar": png_upload("me.png"),
        },
    )
    assert response.status_code == 302
    assert response.url == reverse("accounts:profile")

    staff_user.refresh_from_db()
    assert staff_user.department == "Platform"
    assert bool(staff_user.avatar.name) is True


@pytest.mark.django_db
def test_staff_directory_rbac_and_permission_toggle(
    client, staff_client, issuer_client, admin_client, staff_user, admin_user
):
    list_url = reverse("accounts:staff_list")
    detail_url = reverse("accounts:staff_detail", args=[staff_user.pk])
    toggle_url = reverse("accounts:toggle_issue_permission", args=[staff_user.pk])

    assert client.get(list_url).status_code == 302
    assert staff_client.get(list_url).status_code == 403
    assert issuer_client.get(list_url).status_code == 403
    assert staff_client.get(detail_url).status_code == 403
    assert issuer_client.post(toggle_url, {"can_issue_orders": "yes"}).status_code == 403

    assert admin_client.get(list_url, {"q": "staff", "role": "staff"}).status_code == 200
    assert admin_client.get(detail_url).status_code == 200

    # Grant issuance permission
    resp = admin_client.post(toggle_url, {"can_issue_orders": "yes"})
    assert resp.status_code == 302
    staff_user.refresh_from_db()
    assert staff_user.can_issue_orders is True

    # Revoke issuance permission
    resp = admin_client.post(toggle_url, {"can_issue_orders": "no"})
    assert resp.status_code == 302
    staff_user.refresh_from_db()
    assert staff_user.can_issue_orders is False

    # Superuser cannot have issuance permission revoked
    admin_toggle_url = reverse("accounts:toggle_issue_permission", args=[admin_user.pk])
    admin_client.post(admin_toggle_url, {"can_issue_orders": "no"})
    admin_user.refresh_from_db()
    assert admin_user.can_issue_orders is True
