"""Settings Web URLs — Full CRUD + Backup/Restore"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.settings_dashboard_view, name='settings_dashboard'),

    # System Settings
    path('save/', views.save_system_settings_view, name='settings_system_save'),
    path('distribution/save/', views.save_distribution_settings_view, name='settings_distribution_save'),
    path('distribution/distribute-unassigned/', views.distribute_unassigned_leads_view, name='settings_distribute_unassigned'),
    path('whatsapp/save/', views.save_whatsapp_settings_view, name='settings_whatsapp_save'),
    path('ai/save/', views.save_ai_settings_view, name='settings_ai_save'),
    path('subscription/save/', views.save_subscription_settings_view, name='settings_subscription_save'),
    path('subscription/add-tokens/', views.add_extra_tokens_view, name='settings_subscription_add_tokens'),
    path('subscription/reset-quota/', views.reset_ai_quota_view, name='settings_subscription_reset_quota'),
    path('subscription-plan/add/', views.save_subscription_plan_view, name='settings_subscription_plan_add'),
    path('subscription-plan/<int:pk>/edit/', views.save_subscription_plan_view, name='settings_subscription_plan_edit'),
    path('subscription-plan/<int:pk>/delete/', views.delete_subscription_plan_view, name='settings_subscription_plan_delete'),
    path('automation/save/', views.settings_automation_save_view, name='settings_automation_save'),
    path('automation/trigger/<str:task_key>/', views.trigger_celery_task_ajax, name='settings_automation_trigger'),


    # Stage CRUD
    path('stage/add/', views.save_stage_view, name='settings_stage_add'),
    path('stage/<int:pk>/edit/', views.save_stage_view, name='settings_stage_edit'),
    path('stage/<int:pk>/delete/', views.delete_stage_view, name='settings_stage_delete'),

    # Unit Type CRUD
    path('unit-type/add/', views.save_unit_type_view, name='settings_unittype_add'),
    path('unit-type/<int:pk>/edit/', views.save_unit_type_view, name='settings_unittype_edit'),
    path('unit-type/<int:pk>/delete/', views.delete_unit_type_view, name='settings_unittype_delete'),

    # Unit Status CRUD
    path('unit-status/add/', views.save_unit_status_view, name='settings_unitstatus_add'),
    path('unit-status/<int:pk>/edit/', views.save_unit_status_view, name='settings_unitstatus_edit'),
    path('unit-status/<int:pk>/delete/', views.delete_unit_status_view, name='settings_unitstatus_delete'),

    # Lead Source CRUD
    path('lead-source/add/', views.save_lead_source_view, name='settings_leadsource_add'),
    path('lead-source/<int:pk>/edit/', views.save_lead_source_view, name='settings_leadsource_edit'),
    path('lead-source/<int:pk>/delete/', views.delete_lead_source_view, name='settings_leadsource_delete'),

    # Payment Plan Template CRUD
    path('payment-plan/add/', views.save_payment_plan_view, name='settings_paymentplan_add'),
    path('payment-plan/<int:pk>/edit/', views.save_payment_plan_view, name='settings_paymentplan_edit'),
    path('payment-plan/<int:pk>/delete/', views.delete_payment_plan_view, name='settings_paymentplan_delete'),

    # Request Status CRUD
    path('request-status/add/', views.save_request_status_view, name='settings_requeststatus_add'),
    path('request-status/<int:pk>/edit/', views.save_request_status_view, name='settings_requeststatus_edit'),
    path('request-status/<int:pk>/delete/', views.delete_request_status_view, name='settings_requeststatus_delete'),

    # Backup & Restore
    path('backup/download/', views.backup_download_view, name='settings_backup_download'),
    path('backup/restore/', views.backup_restore_view, name='settings_backup_restore'),
    path('backup/<str:filename>/delete/', views.backup_delete_view, name='settings_backup_delete'),
]
