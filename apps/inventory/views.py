"""Inventory product catalog views (admin-protected)."""

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import F
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.permissions import admin_required

from .forms import ProductForm
from .models import Product


@admin_required
def product_list(request: HttpRequest) -> HttpResponse:
    """List, search, filter, and paginate products; allow inline creation by admins."""
    if request.method == "POST":
        form = ProductForm(request.POST)
        if form.is_valid():
            product = form.save()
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

    context = {
        "page_obj": page_obj,
        "form": form,
        "query": query,
        "search_type": search_type,
        "selected_category": category,
        "stock_filter": stock_filter,
        "show_archived": show_archived,
        "categories": Product.Category.choices,
        "query_string": query_params.urlencode(),
    }
    return render(request, "inventory/product_list.html", context)


@admin_required
def product_update(request: HttpRequest, pk: int) -> HttpResponse:
    """Update an existing product's metadata and stock settings."""
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            form.save()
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
