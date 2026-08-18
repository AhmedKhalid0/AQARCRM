from django.urls import path
from . import views

urlpatterns = [
    path('', views.meta_leads_dashboard_view, name='meta_leads_dashboard'),
    path('settings/', views.meta_leads_settings_view, name='meta_leads_settings'),
    path('mappings/', views.meta_leads_form_mappings_list_view, name='meta_leads_form_mappings'),
    path('mappings/add/', views.meta_leads_form_mapping_create_view, name='meta_leads_form_mapping_create'),
    path('mappings/<int:pk>/edit/', views.meta_leads_form_mapping_update_view, name='meta_leads_form_mapping_update'),
    path('mappings/<int:pk>/delete/', views.meta_leads_form_mapping_delete_view, name='meta_leads_form_mapping_delete'),
    path('test-connection/', views.meta_leads_test_connection_view, name='meta_leads_test_connection'),
    path('test-simulate/', views.meta_leads_test_simulate_view, name='meta_leads_test_simulate'),
]
