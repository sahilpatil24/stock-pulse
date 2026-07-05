"""Role-based access decorators and class-based view mixins."""

from collections.abc import Callable
from functools import wraps
from typing import Any

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse


def admin_required(view_func: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    """Allow access only to authenticated superusers."""

    @login_required
    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not request.user.is_superuser:
            raise PermissionDenied("Administrator privileges are required.")
        return view_func(request, *args, **kwargs)

    return _wrapped


def issuer_required(view_func: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    """Allow access only to superusers or staff granted order-issuance permission."""

    @login_required
    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not request.user.can_issue:
            raise PermissionDenied("Order issuance privileges are required.")
        return view_func(request, *args, **kwargs)

    return _wrapped


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Mixin restricting CBVs to superusers."""

    def test_func(self) -> bool:
        return bool(self.request.user.is_superuser)


class IssuerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Mixin restricting CBVs to superusers or authorized issuers."""

    def test_func(self) -> bool:
        return bool(self.request.user.can_issue)
