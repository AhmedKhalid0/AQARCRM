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

    # Automations
    path('automations/', views.sms_automations_view, name='sms_automations'),
    path('automations/<int:rule_id>/edit/', views.sms_automation_edit_view, name='sms_automation_edit'),
    path('automations/<int:rule_id>/toggle/', views.sms_automation_toggle_ajax, name='sms_automation_toggle_ajax'),
    path('automations/<int:rule_id>/test/', views.sms_automation_test_ajax, name='sms_automation_test_ajax'),
    path('automations/run-now/', views.sms_automations_run_now_ajax, name='sms_automations_run_now_ajax'),

    # AJAX API Endpoints
    path('api/test-connection/', views.sms_test_connection_ajax, name='sms_test_connection_ajax'),
    path('api/bulk-send-leads/', views.sms_bulk_send_leads_ajax, name='sms_bulk_send_leads_ajax'),
    path('api/send-lead-sms/<int:lead_id>/', views.sms_send_single_lead_ajax, name='sms_send_single_lead_ajax'),
    path('api/send-installment-sms/<int:installment_id>/', views.sms_send_installment_ajax, name='sms_send_installment_ajax'),
    path('api/send-contract-sms/<int:invoice_id>/', views.sms_send_contract_ajax, name='sms_send_contract_ajax'),
]

