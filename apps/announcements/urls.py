"""URL routes for announcements."""

from django.urls import path

from . import views

app_name = "announcements"

urlpatterns = [
    path("", views.notice_board, name="notice_board"),
    path("edit/", views.edit_notice, name="edit_notice"),
]
