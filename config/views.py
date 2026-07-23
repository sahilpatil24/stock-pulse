"""Core project views: healthcheck, role-aware dashboard, and custom error handlers."""

import logging

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError, connection
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render

from apps.inventory.models import Product, StockMovement
from apps.orders.models import Order

logger = logging.getLogger(__name__)
User = get_user_model()


def home_redirect(request: HttpRequest) -> HttpResponse:
    """Route root path to dashboard for signed-in users, else login."""
    if request.user.is_authenticated:
        return redirect("dashboard")
    return redirect("accounts:login")


@login_required
def dashboard(request: HttpRequest) -> HttpResponse:
    """Role-aware landing view: analytics for admins, request workspace for staff/issuers."""
    if not request.user.is_superuser:
        return redirect("orders:my_orders")

    active_products = Product.objects.filter(is_active=True)
    staff_count = User.objects.filter(is_active=True).count()
    product_count = active_products.count()
    pending_order_count = Order.objects.filter(status=Order.Status.PENDING).count()
    low_stock_products = active_products.filter(
        quantity__lte=F("low_stock_threshold")
    ).order_by("quantity", "name")[:6]
    low_stock_count = active_products.filter(quantity__lte=F("low_stock_threshold")).count()

    # Chart 1: Top active products with stock vs. total non-cancelled ordered quantity
    top_products = active_products.annotate(
        ordered_qty=Coalesce(
            Sum("orders__quantity", filter=~Q(orders__status=Order.Status.CANCELLED)),
            0,
        )
    ).order_by("-ordered_qty", "-quantity")[:8]

    stock_chart_data = {
        "labels": [f"{p.name} ({p.model_no})" for p in top_products],
        "stock": [p.quantity for p in top_products],
        "ordered": [p.ordered_qty for p in top_products],
    }

    # Chart 2: Orders grouped by status
    status_counts = {
        row["status"]: row["total"]
        for row in Order.objects.values("status").annotate(total=Count("id"))
    }
    status_chart_data = {
        "labels": ["Not Issued", "Issued", "Cancelled"],
        "counts": [
            status_counts.get(Order.Status.PENDING, 0),
            status_counts.get(Order.Status.ISSUED, 0),
            status_counts.get(Order.Status.CANCELLED, 0),
        ],
    }

    recent_movements = StockMovement.objects.select_related("product", "actor")[:6]

    context = {
        "staff_count": staff_count,
        "product_count": product_count,
        "pending_order_count": pending_order_count,
        "low_stock_count": low_stock_count,
        "low_stock_products": low_stock_products,
        "recent_movements": recent_movements,
        "stock_chart_data": stock_chart_data,
        "status_chart_data": status_chart_data,
        "total_orders": sum(status_chart_data["counts"]),
    }
    return render(request, "dashboard/admin_dashboard.html", context)


def healthcheck(request: HttpRequest) -> JsonResponse:
    """Return service and database readiness status for load balancers."""
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        logger.exception("Healthcheck database probe failed")
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)

    return JsonResponse({"status": "ok", "database": "ok"}, status=200)


def custom_403(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    """Render 403 Forbidden page."""
    return render(request, "errors/403.html", status=403)


def custom_404(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    """Render 404 Not Found page."""
    return render(request, "errors/404.html", status=404)


def custom_500(request: HttpRequest) -> HttpResponse:
    """Render 500 Internal Server Error page without DB-dependent context."""
    return render(request, "errors/500.html", status=500)
