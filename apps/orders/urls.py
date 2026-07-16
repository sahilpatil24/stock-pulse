"""URL routes for orders and issuance."""

from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("mine/", views.my_orders, name="my_orders"),
    path("<int:pk>/cancel/", views.cancel_my_order, name="cancel_my_order"),
]
