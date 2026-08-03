"""Tests for XLSX export endpoints, role scoping, and formula-injection protection."""

from io import BytesIO

import pytest
from django.urls import reverse
from openpyxl import load_workbook

from apps.inventory.models import Product
from apps.orders.exports import sanitize_cell
from apps.orders.services import place_order


def test_sanitize_cell_neutralizes_formula_prefixes():
    for payload in ("=CMD()", "+SUM(A1:A2)", "-1+1", "@HYPERLINK", "\tcmd", "\rcmd"):
        sanitized = sanitize_cell(payload)
        assert sanitized == f"'{payload}"

    assert sanitize_cell("Normal Product") == "Normal Product"
    assert sanitize_cell(42) == 42


@pytest.mark.django_db
def test_export_my_orders_scoped_and_sanitized(
    client, staff_client, staff_user, other_staff_user, sample_product
):
    url = reverse("orders:export_mine")
    assert client.get(url).status_code == 302

    evil_product = Product.objects.create(
        name="=HYPERLINK(\"http://evil.example\")",
        model_no="+MODEL-1",
        category=Product.Category.OTHER,
        quantity=5,
    )
    place_order(staff=staff_user, product_id=evil_product.pk, quantity=1)
    place_order(staff=other_staff_user, product_id=sample_product.pk, quantity=2)

    resp = staff_client.get(url)
    assert resp.status_code == 200
    assert (
        resp["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    wb = load_workbook(BytesIO(resp.content))
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    # Header + 1 own order (other_staff_user's order excluded)
    assert len(rows) == 2
    assert rows[1][1] == "'=HYPERLINK(\"http://evil.example\")"
    assert rows[1][3] == "'+MODEL-1"
    assert rows[1][7] == staff_user.username


@pytest.mark.django_db
def test_export_all_orders_rbac(staff_client, issuer_client, staff_user, other_staff_user, sample_product):
    url = reverse("orders:export_all")
    assert staff_client.get(url).status_code == 403

    place_order(staff=staff_user, product_id=sample_product.pk, quantity=1)
    place_order(staff=other_staff_user, product_id=sample_product.pk, quantity=2)

    resp = issuer_client.get(url)
    assert resp.status_code == 200
    wb = load_workbook(BytesIO(resp.content))
    rows = list(wb.active.iter_rows(values_only=True))
    assert len(rows) == 3  # Header + 2 orders


@pytest.mark.django_db
def test_export_products_rbac_and_contents(staff_client, issuer_client, admin_client, sample_product):
    url = reverse("inventory:export_products")
    assert staff_client.get(url).status_code == 403
    assert issuer_client.get(url).status_code == 403

    resp = admin_client.get(url)
    assert resp.status_code == 200
    wb = load_workbook(BytesIO(resp.content))
    rows = list(wb.active.iter_rows(values_only=True))
    assert len(rows) == 2
    assert rows[1][0] == sample_product.name
    assert rows[1][1] == sample_product.model_no
