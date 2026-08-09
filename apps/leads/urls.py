"""Leads Web URLs"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.lead_list_view, name='lead_list'),
    path('create/', views.lead_create_view, name='lead_create'),
    path('<int:pk>/', views.lead_detail_view, name='lead_detail'),
    path('<int:pk>/edit/', views.lead_update_view, name='lead_update'),
    path('<int:pk>/change-stage/', views.lead_change_stage, name='lead_change_stage'),
]
