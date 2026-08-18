"""Notification URLs."""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.notification_list_view, name='notification_list'),
    path('<int:pk>/read/', views.mark_notification_read, name='notification_read'),
    path('<int:pk>/delete/', views.delete_notification_view, name='notification_delete'),
    path('mark-all-read/', views.mark_all_read_view, name='notification_mark_all_read'),
    path('clear-read/', views.clear_read_notifications_view, name='notification_clear_read'),
]
