"""Core project views including healthcheck and custom error handlers."""

import logging

from django.db import DatabaseError, connection
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render

logger = logging.getLogger(__name__)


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
