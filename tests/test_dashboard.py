"""Tests for role-aware dashboard routing, KPI metrics, and chart analytics."""

import json
import re

import pytest
from django.urls import reverse

from apps.orders.models import Order
from apps.orders.services import place_order, update_order_status


@pytest.mark.django_db
def test_home_and_dashboard_role_routing(client, staff_client, issuer_client, admin_client):
    assert client.get(reverse("home")).url == reverse("accounts:login")
    assert staff_client.get(reverse("home")).url == reverse("dashboard")

    assert staff_client.get(reverse("dashboard")).url == reverse("orders:my_orders")
    assert issuer_client.get(reverse("dashboard")).url == reverse("orders:my_orders")

    admin_resp = admin_client.get(reverse("dashboard"))
    assert admin_resp.status_code == 200
    assert "Operations Dashboard" in admin_resp.content.decode()


@pytest.mark.django_db
def test_admin_dashboard_kpis_and_chart_json(
    admin_client, staff_user, issuer_user, sample_product, low_stock_product
):
    pending_order = place_order(staff=staff_user, product_id=sample_product.pk, quantity=2)
    issued_order = place_order(staff=staff_user, product_id=sample_product.pk, quantity=1)
    update_order_status(actor=issuer_user, order_id=issued_order.pk, new_status=Order.Status.ISSUED)
    cancelled_order = place_order(staff=staff_user, product_id=low_stock_product.pk, quantity=1)
    update_order_status(
        actor=issuer_user, order_id=cancelled_order.pk, new_status=Order.Status.CANCELLED
    )

    resp = admin_client.get(reverse("dashboard"))
    assert resp.status_code == 200
    assert resp.context["product_count"] == 2
    assert resp.context["pending_order_count"] == 1
    assert resp.context["low_stock_count"] == 1
    assert pending_order.pk is not None

    html = resp.content.decode()
    status_match = re.search(
        r'<script id="status-chart-data" type="application/json">(.*?)</script>', html
    )
    assert status_match is not None
    status_payload = json.loads(status_match.group(1))
    assert status_payload["counts"] == [1, 1, 1]

    stock_match = re.search(
        r'<script id="stock-chart-data" type="application/json">(.*?)</script>', html
    )
    assert stock_match is not None
    stock_payload = json.loads(stock_match.group(1))
    idx = stock_payload["labels"].index(f"{sample_product.name} ({sample_product.model_no})")
    assert stock_payload["ordered"][idx] == 3
    assert stock_payload["stock"][idx] == 7


@pytest.mark.django_db
def test_staff_vs_issuer_my_orders_navigation(staff_client, issuer_client):
    staff_html = staff_client.get(reverse("orders:my_orders")).content.decode()
    issuer_html = issuer_client.get(reverse("orders:my_orders")).content.decode()

    assert "Open Issuance Queue" not in staff_html
    assert "Open Issuance Queue" in issuer_html
