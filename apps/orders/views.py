"""Order request, personal history, and cancellation views."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Case, IntegerField, Value, When
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts.permissions import issuer_required

from .exports import export_orders_workbook
from .forms import OrderRequestForm, OrderStatusForm
from .models import Order
from .services import OrderError, cancel_staff_order, place_order, update_order_status


@login_required
def my_orders(request: HttpRequest) -> HttpResponse:
    """Allow authenticated users to place new requests and view/filter their own orders."""
    if request.method == "POST":
        form = OrderRequestForm(request.POST)
        if form.is_valid():
            product = form.cleaned_data["product"]
            quantity = form.cleaned_data["quantity"]
            notes = form.cleaned_data["notes"]
            try:
                order = place_order(
                    staff=request.user,
                    product_id=product.pk,
                    quantity=quantity,
                    notes=notes,
                )
            except OrderError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(
                    request,
                    f"Order #{order.pk} for {order.quantity}x {order.product.name} placed.",
                )
                return redirect("orders:my_orders")
    else:
        form = OrderRequestForm()

    orders_qs = Order.objects.filter(staff=request.user).select_related("product", "issued_by")

    query = request.GET.get("q", "").strip()
    search_type = request.GET.get("search_type", "product_name")
    status_filter = request.GET.get("status", "")

    if query:
        if search_type == "model_no":
            orders_qs = orders_qs.filter(model_no_snapshot__icontains=query)
        else:
            orders_qs = orders_qs.filter(product__name__icontains=query)

    if status_filter in dict(Order.Status.choices):
        orders_qs = orders_qs.filter(status=status_filter)

    paginator = Paginator(orders_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)

    context = {
        "form": form,
        "page_obj": page_obj,
        "query": query,
        "search_type": search_type,
        "status_filter": status_filter,
        "status_choices": Order.Status.choices,
        "query_string": query_params.urlencode(),
    }
    return render(request, "orders/my_orders.html", context)


@login_required
@require_POST
def cancel_my_order(request: HttpRequest, pk: int) -> HttpResponse:
    """Cancel a pending order owned by the current user and restore stock."""
    order = get_object_or_404(Order, pk=pk)
    try:
        cancel_staff_order(actor=request.user, order_id=order.pk)
    except PermissionDenied:
        raise
    except OrderError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"Order #{order.pk} cancelled and stock restored.")
    return redirect("orders:my_orders")


@issuer_required
def order_queue(request: HttpRequest) -> HttpResponse:
    """Display all orders for issuers and admins with search, filter, sort, and pagination."""
    orders_qs = Order.objects.select_related("product", "staff", "issued_by").annotate(
        status_rank=Case(
            When(status=Order.Status.PENDING, then=Value(0)),
            When(status=Order.Status.ISSUED, then=Value(1)),
            When(status=Order.Status.CANCELLED, then=Value(2)),
            default=Value(3),
            output_field=IntegerField(),
        )
    )

    query = request.GET.get("q", "").strip()
    search_type = request.GET.get("search_type", "product_name")
    status_filter = request.GET.get("status", "")
    sort_by = request.GET.get("sort", "priority")

    if query:
        if search_type == "ordered_by":
            orders_qs = orders_qs.filter(staff__username__icontains=query)
        elif search_type == "model_no":
            orders_qs = orders_qs.filter(model_no_snapshot__icontains=query)
        else:
            orders_qs = orders_qs.filter(product__name__icontains=query)

    if status_filter in dict(Order.Status.choices):
        orders_qs = orders_qs.filter(status=status_filter)

    if sort_by == "newest":
        orders_qs = orders_qs.order_by("-created_at", "-id")
    elif sort_by == "oldest":
        orders_qs = orders_qs.order_by("created_at", "id")
    else:
        orders_qs = orders_qs.order_by("status_rank", "-created_at", "-id")

    paginator = Paginator(orders_qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)

    context = {
        "page_obj": page_obj,
        "query": query,
        "search_type": search_type,
        "status_filter": status_filter,
        "sort_by": sort_by,
        "status_choices": Order.Status.choices,
        "pending_count": Order.objects.filter(status=Order.Status.PENDING).count(),
        "query_string": query_params.urlencode(),
    }
    return render(request, "orders/order_queue.html", context)


@issuer_required
@require_POST
def update_status(request: HttpRequest, pk: int) -> HttpResponse:
    """Update an order's issuance status via POST."""
    order = get_object_or_404(Order, pk=pk)
    form = OrderStatusForm(request.POST)
    if form.is_valid():
        try:
            update_order_status(
                actor=request.user,
                order_id=order.pk,
                new_status=form.cleaned_data["status"],
            )
        except OrderError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"Order #{order.pk} updated.")
    else:
        messages.error(request, "Invalid order status selection.")

    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("orders:order_queue")


@login_required
def export_my_orders(request: HttpRequest) -> HttpResponse:
    """Export the authenticated user's own orders as an .xlsx file."""
    orders = (
        Order.objects.filter(staff=request.user)
        .select_related("product", "staff", "issued_by")
        .order_by("-created_at", "-id")
    )
    return export_orders_workbook(orders, filename="my-orders.xlsx")


@issuer_required
def export_all_orders(request: HttpRequest) -> HttpResponse:
    """Export all orders for issuers and admins as an .xlsx file."""
    orders = (
        Order.objects.select_related("product", "staff", "issued_by")
        .order_by("-created_at", "-id")
    )
    return export_orders_workbook(orders, filename="all-orders.xlsx")
