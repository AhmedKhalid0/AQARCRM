from django.urls import path
from . import views

urlpatterns = [
    path('', views.sms_dashboard_view, name='sms_dashboard'),
    path('send/', views.sms_send_view, name='sms_send'),
    path('logs/', views.sms_logs_view, name='sms_logs'),
    path('logs/<int:pk>/retry/', views.sms_retry_log_view, name='sms_retry_log'),
    path('templates/', views.sms_templates_list_view, name='sms_templates_list'),
    path('templates/create/', views.sms_template_create_view, name='sms_template_create'),
    path('templates/<int:pk>/edit/', views.sms_template_edit_view, name='sms_template_edit'),
    path('templates/<int:pk>/delete/', views.sms_template_delete_view, name='sms_template_delete'),
    path('settings/', views.sms_settings_view, name='sms_settings'),

    # AJAX API Endpoints
    path('api/test-connection/', views.sms_test_connection_ajax, name='sms_test_connection_ajax'),
    path('api/bulk-send-leads/', views.sms_bulk_send_leads_ajax, name='sms_bulk_send_leads_ajax'),
]
