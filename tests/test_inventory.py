"""Tests for inventory product CRUD, stock audit movements, soft archiving, and API."""

import pytest
from django.core.management import call_command
from django.db import IntegrityError
from django.urls import reverse

from apps.inventory.models import Product, StockMovement
from apps.orders.services import place_order


@pytest.mark.django_db
def test_product_case_insensitive_model_no_and_stock_status(sample_product, low_stock_product):
    assert sample_product.stock_status == "in_stock"
    assert low_stock_product.stock_status == "low_stock"

    zero_item = Product.objects.create(
        name="Zero Stock",
        model_no="ZERO-01",
        category=Product.Category.OTHER,
        quantity=0,
        low_stock_threshold=2,
    )
    assert zero_item.stock_status == "out_of_stock"

    with pytest.raises(IntegrityError):
        Product.objects.create(
            name="Duplicate Model",
            model_no=sample_product.model_no.lower(),
            category=Product.Category.HARDWARE,
            quantity=5,
        )


@pytest.mark.django_db
def test_inventory_admin_rbac(client, staff_client, issuer_client, sample_product):
    urls = [
        reverse("inventory:product_list"),
        reverse("inventory:product_update", args=[sample_product.pk]),
        reverse("inventory:product_adjust", args=[sample_product.pk]),
        reverse("inventory:product_delete", args=[sample_product.pk]),
        reverse("inventory:stock_movements"),
    ]
    for url in urls:
        assert client.get(url).status_code == 302
        assert staff_client.get(url).status_code == 403
        assert issuer_client.get(url).status_code == 403


@pytest.mark.django_db
def test_admin_create_update_and_filter_products(admin_client, sample_product, low_stock_product):
    list_url = reverse("inventory:product_list")
    response = admin_client.post(
        list_url,
        data={
            "name": "  USB-C Dock  ",
            "model_no": "  DOCK-100  ",
            "category": Product.Category.HARDWARE,
            "quantity": 12,
            "low_stock_threshold": 4,
            "description": "Thunderbolt dock",
        },
    )
    assert response.status_code == 302
    created = Product.objects.get(model_no="DOCK-100")
    assert created.name == "USB-C Dock"

    initial_movement = StockMovement.objects.get(product=created)
    assert initial_movement.reason == StockMovement.Reason.INITIAL
    assert initial_movement.delta == 12
    assert initial_movement.quantity_after == 12

    # Duplicate case-insensitive model_no rejected by form
    dup_resp = admin_client.post(
        list_url,
        data={
            "name": "Duplicate Dock",
            "model_no": "dock-100",
            "category": Product.Category.HARDWARE,
            "quantity": 1,
            "low_stock_threshold": 1,
        },
    )
    assert dup_resp.status_code == 200
    assert "already exists" in dup_resp.content.decode()

    # Search and low-stock filtering
    search_resp = admin_client.get(list_url, {"q": "HP-58A", "search_type": "model_no"})
    assert "Toner Cartridge" in search_resp.content.decode()
    assert "ThinkPad X1 Carbon" not in search_resp.content.decode()

    low_resp = admin_client.get(list_url, {"stock": "low"})
    assert "Toner Cartridge" in low_resp.content.decode()


@pytest.mark.django_db
def test_stock_adjustment_restock_and_over_deduction(admin_client, sample_product):
    adjust_url = reverse("inventory:product_adjust", args=[sample_product.pk])

    resp_add = admin_client.post(
        adjust_url,
        data={"adjustment_type": "restock", "quantity": 5, "note": "PO-101"},
    )
    assert resp_add.status_code == 302
    sample_product.refresh_from_db()
    assert sample_product.quantity == 15

    latest = StockMovement.objects.filter(product=sample_product).first()
    assert latest is not None
    assert latest.reason == StockMovement.Reason.RESTOCK
    assert latest.delta == 5
    assert latest.quantity_after == 15

    # Cannot deduct more than current stock
    resp_bad = admin_client.post(
        adjust_url,
        data={"adjustment_type": "deduct", "quantity": 99, "note": "Too much"},
    )
    assert resp_bad.status_code == 200
    assert "only 15 units in stock" in resp_bad.content.decode()
    sample_product.refresh_from_db()
    assert sample_product.quantity == 15


@pytest.mark.django_db
def test_product_delete_vs_soft_archive(admin_client, staff_user, sample_product, low_stock_product):
    # Product with no orders is hard-deleted
    delete_unused_url = reverse("inventory:product_delete", args=[low_stock_product.pk])
    resp = admin_client.post(delete_unused_url)
    assert resp.status_code == 302
    assert not Product.objects.filter(pk=low_stock_product.pk).exists()

    # Product referenced by an order is soft-archived
    place_order(staff=staff_user, product_id=sample_product.pk, quantity=2)
    delete_used_url = reverse("inventory:product_delete", args=[sample_product.pk])
    resp_archive = admin_client.post(delete_used_url)
    assert resp_archive.status_code == 302

    sample_product.refresh_from_db()
    assert sample_product.is_active is False


@pytest.mark.django_db
def test_product_detail_api(client, staff_client, sample_product, inactive_product):
    active_url = reverse("inventory:product_detail_api", args=[sample_product.pk])
    inactive_url = reverse("inventory:product_detail_api", args=[inactive_product.pk])

    assert client.get(active_url).status_code == 302

    resp = staff_client.get(active_url)
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["valid"] is True
    assert payload["model_no"] == sample_product.model_no
    assert payload["quantity"] == sample_product.quantity

    assert staff_client.get(inactive_url).status_code == 404


@pytest.mark.django_db
def test_seed_demo_data_is_idempotent():
    call_command("seed_demo_data")
    first_product_count = Product.objects.count()
    assert first_product_count >= 8

    call_command("seed_demo_data")
    assert Product.objects.count() == first_product_count
