"""URL routes for orders and issuance."""

from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("", views.order_queue, name="order_queue"),
    path("mine/", views.my_orders, name="my_orders"),
    path("<int:pk>/status/", views.update_status, name="update_status"),
    path("<int:pk>/cancel/", views.cancel_my_order, name="cancel_my_order"),
]
