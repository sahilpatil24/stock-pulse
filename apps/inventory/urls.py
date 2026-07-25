"""URL routes for inventory catalog."""

from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    path("products/", views.product_list, name="product_list"),
    path("products/export/", views.export_products, name="export_products"),
    path("products/<int:pk>/edit/", views.product_update, name="product_update"),
    path("products/<int:pk>/adjust/", views.product_adjust_stock, name="product_adjust"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),
    path("movements/", views.stock_movement_list, name="stock_movements"),
    path("api/products/<int:pk>/", views.product_detail_api, name="product_detail_api"),
]
