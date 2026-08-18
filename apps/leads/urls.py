"""Leads Web URLs"""
from django.urls import path
from . import views
from .import_views import import_leads_view, download_import_template_view

urlpatterns = [
    path('', views.lead_list_view, name='lead_list'),
    path('create/', views.lead_create_view, name='lead_create'),
    path('import/', import_leads_view, name='import_leads'),
    path('import/template/', download_import_template_view, name='download_import_template'),
    path('<int:pk>/', views.lead_detail_view, name='lead_detail'),
    path('<int:pk>/edit/', views.lead_update_view, name='lead_update'),
    path('<int:pk>/documents/upload/', views.lead_document_upload_view, name='lead_document_upload'),
    path('<int:pk>/change-stage/', views.lead_change_stage, name='lead_change_stage'),
    path('<int:pk>/inline-stage/', views.inline_change_stage, name='inline_change_stage'),
    path('<int:pk>/assign/', views.assign_lead_view, name='assign_lead'),
    path('<int:pk>/assign-broker/', views.assign_broker_view, name='assign_broker'),
    path('<int:pk>/recalculate-score/', views.lead_recalculate_score_view, name='lead_recalculate_score'),
    path('export/', views.lead_export_view, name='lead_export'),
    path('duplicates/', views.lead_duplicates_view, name='lead_duplicates'),
    path('merge/', views.lead_merge_view, name='lead_merge'),
    path('merge/<int:primary_id>/<int:secondary_id>/', views.lead_merge_view, name='lead_merge_detail'),
    path('api/check-duplicate/', views.api_check_duplicate, name='api_check_duplicate'),
    path('api/search/', views.api_lead_search, name='api_lead_search'),
]

