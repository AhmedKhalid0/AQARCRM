"""Leads Web URLs"""
from django.urls import path
from . import views
from .import_views import import_leads_view

urlpatterns = [
    path('', views.lead_list_view, name='lead_list'),
    path('create/', views.lead_create_view, name='lead_create'),
    path('import/', import_leads_view, name='import_leads'),
    path('<int:pk>/', views.lead_detail_view, name='lead_detail'),
    path('<int:pk>/edit/', views.lead_update_view, name='lead_update'),
    path('<int:pk>/documents/upload/', views.lead_document_upload_view, name='lead_document_upload'),
    path('<int:pk>/change-stage/', views.lead_change_stage, name='lead_change_stage'),
    path('<int:pk>/inline-stage/', views.inline_change_stage, name='inline_change_stage'),
    path('<int:pk>/assign/', views.assign_lead_view, name='assign_lead'),
    path('export/', views.lead_export_view, name='lead_export'),
]

