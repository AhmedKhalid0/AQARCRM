"""Settings Web URLs"""
from django.urls import path
from . import views
urlpatterns = [
    path('', views.settings_dashboard_view, name='settings_dashboard'),
]
