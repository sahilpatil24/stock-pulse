"""Shared pytest fixtures for the Inventory Management System test suite."""

from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image

from apps.inventory.models import Product

User = get_user_model()


@pytest.fixture(autouse=True)
def _isolated_media_root(settings, tmp_path):
    """Isolate uploaded media files per test run."""
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser(
        username="admin_test",
        email="admin@example.com",
        password="TestPassword123!",
        department="Operations",
    )


@pytest.fixture
def issuer_user(db):
    return User.objects.create_user(
        username="issuer_test",
        email="issuer@example.com",
        password="TestPassword123!",
        department="Warehouse",
        can_issue_orders=True,
    )


@pytest.fixture
def staff_user(db):
    return User.objects.create_user(
        username="staff_test",
        email="staff@example.com",
        password="TestPassword123!",
        department="Engineering",
        can_issue_orders=False,
    )


@pytest.fixture
def other_staff_user(db):
    return User.objects.create_user(
        username="other_staff",
        email="other@example.com",
        password="TestPassword123!",
        department="Design",
        can_issue_orders=False,
    )


@pytest.fixture
def admin_client(admin_user) -> Client:
    client = Client()
    client.force_login(admin_user)
    return client


@pytest.fixture
def issuer_client(issuer_user) -> Client:
    client = Client()
    client.force_login(issuer_user)
    return client


@pytest.fixture
def staff_client(staff_user) -> Client:
    client = Client()
    client.force_login(staff_user)
    return client


@pytest.fixture
def sample_product(db) -> Product:
    return Product.objects.create(
        name="ThinkPad X1 Carbon",
        model_no="TP-X1C-G12",
        category=Product.Category.HARDWARE,
        quantity=10,
        low_stock_threshold=3,
        description="Ultrabook laptop",
    )


@pytest.fixture
def low_stock_product(db) -> Product:
    return Product.objects.create(
        name="Toner Cartridge",
        model_no="HP-58A",
        category=Product.Category.CONSUMABLE,
        quantity=2,
        low_stock_threshold=5,
    )


@pytest.fixture
def inactive_product(db) -> Product:
    return Product.objects.create(
        name="Legacy VGA Cable",
        model_no="LEG-VGA-01",
        category=Product.Category.OTHER,
        quantity=5,
        low_stock_threshold=2,
        is_active=False,
    )


@pytest.fixture
def png_upload():
    """Return a factory creating valid in-memory PNG upload files."""

    def _make(filename: str = "avatar.png", size: tuple[int, int] = (32, 32)) -> SimpleUploadedFile:
        buf = BytesIO()
        Image.new("RGB", size, color=(18, 43, 78)).save(buf, format="PNG")
        return SimpleUploadedFile(filename, buf.getvalue(), content_type="image/png")

    return _make
