"""Inventory product catalog views, stock adjustments, and JSON lookup API."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.permissions import admin_required
from apps.orders.exports import export_products_workbook

from .forms import ProductForm, StockAdjustmentForm
from .models import Product, StockMovement


@admin_required
def product_list(request: HttpRequest) -> HttpResponse:
    """List, search, filter, and paginate products; allow inline creation by admins."""
    if request.method == "POST":
        form = ProductForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                product = form.save()
                if product.quantity > 0:
                    StockMovement.objects.create(
                        product=product,
                        reason=StockMovement.Reason.INITIAL,
                        delta=product.quantity,
                        quantity_after=product.quantity,
                        actor=request.user,
                        note="Initial catalog entry",
                    )
            messages.success(request, f"Product '{product.name}' added to catalog.")
            return redirect("inventory:product_list")
    else:
        form = ProductForm()

    show_archived = request.GET.get("archived") == "1"
    products_qs = Product.objects.filter(is_active=not show_archived)

    query = request.GET.get("q", "").strip()
    search_type = request.GET.get("search_type", "name")
    category = request.GET.get("category", "")
    stock_filter = request.GET.get("stock", "")

    if query:
        if search_type == "model_no":
            products_qs = products_qs.filter(model_no__icontains=query)
        else:
            products_qs = products_qs.filter(name__icontains=query)

    if category in dict(Product.Category.choices):
        products_qs = products_qs.filter(category=category)

    if stock_filter == "out":
        products_qs = products_qs.filter(quantity=0)
    elif stock_filter == "low":
        products_qs = products_qs.filter(quantity__gt=0, quantity__lte=F("low_stock_threshold"))

    paginator = Paginator(products_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)

    low_stock_count = Product.objects.filter(
        is_active=True,
        quantity__lte=F("low_stock_threshold"),
    ).count()

    context = {
        "page_obj": page_obj,
        "form": form,
        "query": query,
        "search_type": search_type,
        "selected_category": category,
        "stock_filter": stock_filter,
        "show_archived": show_archived,
        "low_stock_count": low_stock_count,
        "categories": Product.Category.choices,
        "query_string": query_params.urlencode(),
    }
    return render(request, "inventory/product_list.html", context)


@admin_required
def product_update(request: HttpRequest, pk: int) -> HttpResponse:
    """Update an existing product's metadata and log manual stock deltas."""
    product = get_object_or_404(Product, pk=pk)
    previous_quantity = product.quantity

    if request.method == "POST":
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            with transaction.atomic():
                updated = form.save()
                delta = updated.quantity - previous_quantity
                if delta != 0:
                    StockMovement.objects.create(
                        product=updated,
                        reason=StockMovement.Reason.ADJUSTMENT,
                        delta=delta,
                        quantity_after=updated.quantity,
                        actor=request.user,
                        note="Adjusted via product edit",
                    )
            messages.success(request, f"Updated '{product.name}'.")
            return redirect("inventory:product_list")
    else:
        form = ProductForm(instance=product)

    return render(
        request,
        "inventory/product_form.html",
        {"form": form, "product": product},
    )


@admin_required
def product_adjust_stock(request: HttpRequest, pk: int) -> HttpResponse:
    """Atomically restock or deduct inventory with an explicit audit trail note."""
    product = get_object_or_404(Product, pk=pk, is_active=True)

    if request.method == "POST":
        form = StockAdjustmentForm(request.POST)
        if form.is_valid():
            adj_type = form.cleaned_data["adjustment_type"]
            qty = form.cleaned_data["quantity"]
            note = form.cleaned_data["note"].strip()

            with transaction.atomic():
                locked = Product.objects.select_for_update().get(pk=product.pk)
                if adj_type == "deduct":
                    if qty > locked.quantity:
                        form.add_error(
                            "quantity",
                            f"Cannot deduct {qty}; only {locked.quantity} units in stock.",
                        )
                        return render(
                            request,
                            "inventory/product_adjust.html",
                            {"product": locked, "form": form},
                        )
                    delta = -qty
                    reason = StockMovement.Reason.ADJUSTMENT
                else:
                    delta = qty
                    reason = StockMovement.Reason.RESTOCK

                locked.quantity += delta
                locked.save(update_fields=["quantity", "updated_at"])
                StockMovement.objects.create(
                    product=locked,
                    reason=reason,
                    delta=delta,
                    quantity_after=locked.quantity,
                    actor=request.user,
                    note=note or ("Restock" if delta > 0 else "Manual deduction"),
                )
            messages.success(
                request,
                f"Stock updated for '{product.name}' (new stock: {locked.quantity}).",
            )
            return redirect("inventory:product_list")
    else:
        form = StockAdjustmentForm()

    return render(
        request,
        "inventory/product_adjust.html",
        {"product": product, "form": form},
    )


@admin_required
def product_delete(request: HttpRequest, pk: int) -> HttpResponse:
    """Delete a product, or archive it when historical orders reference it."""
    product = get_object_or_404(Product, pk=pk)
    has_orders = hasattr(product, "orders") and product.orders.exists()

    if request.method == "POST":
        if has_orders:
            product.is_active = False
            product.save(update_fields=["is_active", "updated_at"])
            messages.warning(
                request,
                f"'{product.name}' has existing orders and was archived instead of deleted.",
            )
        else:
            name = product.name
            product.delete()
            messages.success(request, f"Deleted product '{name}'.")
        return redirect("inventory:product_list")

    return render(
        request,
        "inventory/product_confirm_delete.html",
        {"product": product, "has_orders": has_orders},
    )


@admin_required
def stock_movement_list(request: HttpRequest) -> HttpResponse:
    """Display paginated audit log of all stock movements."""
    movements = StockMovement.objects.select_related("product", "actor")
    product_id = request.GET.get("product")
    if product_id and product_id.isdigit():
        movements = movements.filter(product_id=int(product_id))

    paginator = Paginator(movements, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)

    return render(
        request,
        "inventory/stock_movements.html",
        {"page_obj": page_obj, "query_string": query_params.urlencode()},
    )


@login_required
def product_detail_api(request: HttpRequest, pk: int) -> JsonResponse:
    """Return live model number and stock level for an active product."""
    try:
        product = Product.objects.get(pk=pk, is_active=True)
    except Product.DoesNotExist:
        return JsonResponse({"valid": False}, status=404)

    return JsonResponse(
        {
            "valid": True,
            "id": product.pk,
            "name": product.name,
            "model_no": product.model_no,
            "category": product.category,
            "quantity": product.quantity,
            "stock_status": product.stock_status,
        }
    )


@admin_required
def export_products(request: HttpRequest) -> HttpResponse:
    """Export the product catalog to an .xlsx workbook."""
    products = Product.objects.order_by("name", "model_no")
    return export_products_workbook(products, filename="products.xlsx")
