"""
AQAR CRM - Client Portal & Post-Sales URL Configuration
"""
from django.urls import path
from apps.client_portal import views_portal, views_crm

app_name = 'client_portal'

urlpatterns = [
    # ─── 1. Client Facing Portal Routes (/portal/...) ───
    path('', views_portal.portal_dashboard_view, name='portal_home'),
    path('login/', views_portal.portal_login_view, name='portal_login'),
    path('verify-otp/', views_portal.portal_verify_otp_view, name='portal_verify_otp'),
    path('logout/', views_portal.portal_logout_view, name='portal_logout'),
    path('dashboard/', views_portal.portal_dashboard_view, name='portal_dashboard'),
    path('invoices/<str:invoice_number>/', views_portal.portal_invoice_detail_view, name='portal_invoice_detail'),
    path('projects/<int:project_id>/construction/', views_portal.portal_construction_view, name='portal_construction'),
    path('invoices/<str:invoice_number>/handover/', views_portal.portal_handover_view, name='portal_handover'),
    path('tickets/', views_portal.portal_tickets_view, name='portal_tickets'),
    path('tickets/<str:ticket_number>/', views_portal.portal_ticket_detail_view, name='portal_ticket_detail'),

    # ─── 2. Internal CRM Staff Management Routes ───
    path('crm/milestones/', views_crm.crm_milestones_list_view, name='crm_milestones_list'),
    path('crm/milestones/create/', views_crm.crm_milestone_create_view, name='crm_milestone_create'),
    path('crm/milestones/<int:milestone_id>/edit/', views_crm.crm_milestone_edit_view, name='crm_milestone_edit'),
    
    path('crm/handovers/', views_crm.crm_handovers_list_view, name='crm_handovers_list'),
    path('crm/handovers/<int:session_id>/', views_crm.crm_handover_detail_view, name='crm_handover_detail'),
    path('crm/snags/<int:snag_id>/resolve/', views_crm.crm_snag_resolve_view, name='crm_snag_resolve'),

    path('crm/tickets/', views_crm.crm_tickets_list_view, name='crm_tickets_list'),
    path('crm/tickets/<int:ticket_id>/', views_crm.crm_ticket_detail_view, name='crm_ticket_detail'),
]
