"""Order request, personal history, and cancellation views."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import OrderRequestForm
from .models import Order
from .services import OrderError, cancel_staff_order, place_order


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
