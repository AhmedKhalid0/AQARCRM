"""Brokers app URLs."""
from django.urls import path
from . import views

urlpatterns = [
    # ─── CRM Internal Broker Management ───
    path('', views.broker_list_view, name='broker_list'),
    path('create/', views.broker_create_view, name='broker_create'),
    path('<int:pk>/', views.broker_detail_view, name='broker_detail'),
    path('<int:pk>/edit/', views.broker_edit_view, name='broker_edit'),
    path('<int:pk>/delete/', views.broker_delete_view, name='broker_delete'),
    path('<int:broker_pk>/employees/create/', views.broker_employee_create_view, name='broker_employee_create'),
    path('employees/<int:pk>/edit/', views.broker_employee_edit_view, name='broker_employee_edit'),
    
    # ─── CRM Split Commissions ───
    path('commissions/', views.broker_commission_list_view, name='broker_commission_list'),
    path('commissions/<int:pk>/approve/', views.approve_broker_commission_view, name='approve_broker_commission'),
    path('commissions/<int:pk>/pay/', views.pay_broker_commission_view, name='pay_broker_commission'),

    # ─── CRM Unit Holds ───
    path('holds/', views.broker_unit_holds_list_view, name='broker_unit_holds_list'),
    path('holds/<int:pk>/action/', views.broker_unit_hold_action_view, name='broker_unit_hold_action'),
    path('holds/<int:pk>/release/', views.broker_unit_hold_action_view, name='broker_unit_hold_release'),

    # ─── Dedicated Broker Partner Portal ───
    path('portal/login/', views.broker_portal_login_view, name='broker_portal_login'),
    path('portal/logout/', views.broker_portal_logout_view, name='broker_portal_logout'),
    path('portal/dashboard/', views.broker_portal_dashboard_view, name='broker_portal_dashboard'),
    path('portal/employees/', views.broker_portal_employees_list_view, name='broker_portal_employees'),
    path('portal/employees/<int:pk>/edit/', views.broker_portal_employee_edit_view, name='broker_portal_employee_edit'),
    path('portal/projects/', views.broker_portal_projects_view, name='broker_portal_projects'),
    path('portal/inventory/', views.broker_portal_inventory_view, name='broker_portal_inventory'),
    path('portal/units/<int:pk>/hold/', views.broker_portal_unit_hold_view, name='broker_portal_unit_hold'),
    path('portal/holds/', views.broker_portal_holds_list_view, name='broker_portal_holds'),
    path('portal/holds/<int:pk>/release/', views.broker_portal_hold_release_view, name='broker_portal_hold_release'),
    path('portal/leads/', views.broker_portal_leads_list_view, name='broker_portal_leads'),
    path('portal/leads/create/', views.broker_portal_lead_create_view, name='broker_portal_lead_create'),
    path('portal/commissions/', views.broker_portal_commissions_view, name='broker_portal_commissions'),

    # ─── Public Live Units Portal (Token link) ───
    path('portal/<uuid:token>/', views.broker_public_portal_view, name='broker_public_portal'),
    path('portal/<uuid:token>/submit-lead/', views.broker_submit_lead_view, name='broker_submit_lead'),
]
