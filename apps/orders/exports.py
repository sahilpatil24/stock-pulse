"""Shared XLSX workbook export helpers with formula-injection protection."""

from collections.abc import Iterable, Sequence
from io import BytesIO
from typing import Any

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.inventory.models import Product

from .models import Order

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
HEADER_FILL = PatternFill(start_color="122B4E", end_color="122B4E", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def sanitize_cell(value: Any) -> Any:
    """Neutralize leading spreadsheet formula characters in string cells."""
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return f"'{value}"
    return value


def build_xlsx_response(
    *,
    filename: str,
    sheet_title: str,
    headers: Sequence[str],
    rows: Iterable[Sequence[Any]],
) -> HttpResponse:
    """Build a styled openpyxl workbook and return it as a downloadable HttpResponse."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]
    ws.freeze_panes = "A2"

    ws.append(list(headers))
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT

    col_widths = [len(str(h)) for h in headers]

    for row in rows:
        sanitized_row = [sanitize_cell(cell) for cell in row]
        ws.append(sanitized_row)
        for idx, val in enumerate(sanitized_row):
            col_widths[idx] = max(col_widths[idx], len(str(val or "")))

    for idx, width in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = min(width + 4, 48)

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def export_orders_workbook(orders: Iterable[Order], *, filename: str) -> HttpResponse:
    """Export an iterable of orders to a styled .xlsx download."""
    headers = [
        "Order ID",
        "Product Name",
        "Category",
        "Model Number",
        "Available Stock",
        "Ordered Quantity",
        "Status",
        "Ordered By",
        "Issued By",
        "Order Date",
    ]
    rows = (
        [
            order.pk,
            order.product.name,
            order.product.get_category_display(),
            order.model_no_snapshot,
            order.product.quantity,
            order.quantity,
            order.get_status_display(),
            order.staff.username,
            order.issued_by.username if order.issued_by else "",
            order.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        ]
        for order in orders
    )
    return build_xlsx_response(
        filename=filename,
        sheet_title="Orders",
        headers=headers,
        rows=rows,
    )


def export_products_workbook(products: Iterable[Product], *, filename: str) -> HttpResponse:
    """Export an iterable of products to a styled .xlsx download."""
    headers = [
        "Product Name",
        "Model Number",
        "Category",
        "Current Stock",
        "Low Stock Threshold",
        "Status",
    ]
    rows = (
        [
            product.name,
            product.model_no,
            product.get_category_display(),
            product.quantity,
            product.low_stock_threshold,
            "Active" if product.is_active else "Archived",
        ]
        for product in products
    )
    return build_xlsx_response(
        filename=filename,
        sheet_title="Products",
        headers=headers,
        rows=rows,
    )
