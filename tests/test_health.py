"""Tests for readiness healthcheck endpoint and custom error handlers."""

from unittest.mock import patch

import pytest
from django.db import DatabaseError
from django.test import RequestFactory
from django.urls import reverse

from config.views import custom_403, custom_404, custom_500


@pytest.mark.django_db
def test_healthcheck_returns_200_when_database_reachable(client):
    resp = client.get(reverse("healthcheck"))
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "ok"}


@pytest.mark.django_db
def test_healthcheck_returns_503_when_database_unavailable(client):
    with patch("config.views.connection.ensure_connection", side_effect=DatabaseError("db down")):
        resp = client.get(reverse("healthcheck"))
    assert resp.status_code == 503
    assert resp.json() == {"status": "error", "database": "unavailable"}


def test_custom_error_views_render_expected_status_codes():
    rf = RequestFactory()
    request = rf.get("/nonexistent/")

    assert custom_403(request).status_code == 403
    assert custom_404(request).status_code == 404
    assert custom_500(request).status_code == 500
