"""
AQAR CRM - SaaS Master URLs
"""
from django.urls import path
from . import views

app_name = 'saas_master'

urlpatterns = [
    path('', views.saas_dashboard_view, name='dashboard'),
    path('tenants/create/', views.saas_tenant_create_view, name='tenant_create'),
    path('tenants/<int:tenant_id>/edit/', views.saas_tenant_edit_view, name='tenant_edit'),
    path('tenants/<int:tenant_id>/toggle-status/', views.saas_tenant_toggle_status_view, name='tenant_toggle_status'),
    path('tenants/<int:tenant_id>/backup/', views.saas_tenant_backup_view, name='tenant_backup'),
    path('tenants/<int:tenant_id>/recharge/', views.saas_tenant_recharge_tokens_view, name='tenant_recharge'),
    path('tenants/<int:tenant_id>/update-storage/', views.saas_tenant_update_storage_quota_view, name='tenant_update_storage'),
]
