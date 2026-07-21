"""Authentication and registration views for accounts."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST

from .forms import LoginForm, RegisterForm, UserProfileForm
from .permissions import admin_required

User = get_user_model()


def register(request: HttpRequest) -> HttpResponse:
    """Register a new standard staff account."""
    if request.user.is_authenticated:
        return redirect("accounts:profile")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.can_issue_orders = False
            user.is_superuser = False
            user.save()
            messages.success(
                request,
                f"Account created for {user.username}. You can now sign in.",
            )
            return redirect("accounts:login")
    else:
        form = RegisterForm()

    return render(request, "accounts/register.html", {"form": form})


class CustomLoginView(auth_views.LoginView):
    """Login view with styled form and authenticated-user redirect."""

    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class CustomPasswordResetView(auth_views.PasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/password_reset_email.txt"
    success_url = reverse_lazy("accounts:password_reset_done")


class CustomPasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class CustomPasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")


class CustomPasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"


@login_required
def profile_detail(request: HttpRequest) -> HttpResponse:
    """Display the authenticated user's profile."""
    return render(request, "accounts/profile.html")


@login_required
def profile_edit(request: HttpRequest) -> HttpResponse:
    """Allow the authenticated user to update their own profile details."""
    if request.method == "POST":
        form = UserProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:profile")
    else:
        form = UserProfileForm(instance=request.user)

    return render(request, "accounts/profile_edit.html", {"form": form})


@admin_required
def staff_list(request: HttpRequest) -> HttpResponse:
    """List, search, filter, and paginate staff accounts for admins."""
    users_qs = User.objects.all()

    query = request.GET.get("q", "").strip()
    search_type = request.GET.get("search_type", "username")
    role_filter = request.GET.get("role", "")

    if query:
        if search_type == "email":
            users_qs = users_qs.filter(email__icontains=query)
        else:
            users_qs = users_qs.filter(username__icontains=query)

    if role_filter == "admin":
        users_qs = users_qs.filter(is_superuser=True)
    elif role_filter == "issuer":
        users_qs = users_qs.filter(is_superuser=False, can_issue_orders=True)
    elif role_filter == "staff":
        users_qs = users_qs.filter(is_superuser=False, can_issue_orders=False)

    paginator = Paginator(users_qs, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    query_params = request.GET.copy()
    query_params.pop("page", None)

    context = {
        "page_obj": page_obj,
        "query": query,
        "search_type": search_type,
        "role_filter": role_filter,
        "query_string": query_params.urlencode(),
    }
    return render(request, "accounts/staff_list.html", context)


@admin_required
def staff_detail(request: HttpRequest, pk: int) -> HttpResponse:
    """View a staff member's profile details and recent orders."""
    staff_member = get_object_or_404(User, pk=pk)
    recent_orders = staff_member.orders.select_related("product")[:10]
    return render(
        request,
        "accounts/staff_detail.html",
        {"staff_member": staff_member, "recent_orders": recent_orders},
    )


@admin_required
@require_POST
def toggle_issue_permission(request: HttpRequest, pk: int) -> HttpResponse:
    """Grant or revoke order-issuance permission for a non-superuser account."""
    staff_member = get_object_or_404(User, pk=pk)
    desired = request.POST.get("can_issue_orders", "").strip().lower()

    if desired not in {"yes", "no", "true", "false"}:
        messages.error(request, "Invalid permission value.")
        return redirect("accounts:staff_list")

    grant = desired in {"yes", "true"}
    if staff_member.is_superuser and not grant:
        messages.warning(
            request,
            f"Superuser '{staff_member.username}' always retains issuance permission.",
        )
        return redirect("accounts:staff_list")

    staff_member.can_issue_orders = grant
    staff_member.save(update_fields=["can_issue_orders", "updated_at"])
    state_label = "granted to" if grant else "revoked from"
    messages.success(request, f"Issuance permission {state_label} '{staff_member.username}'.")
    return redirect("accounts:staff_list")
