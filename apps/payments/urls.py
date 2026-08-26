from django.urls import path
from . import views

urlpatterns = [
    # Invoice CRUD
    path('', views.invoice_list_view, name='invoice_list'),
    path('create/', views.invoice_create_view, name='invoice_create'),
    path('<int:pk>/', views.invoice_detail_view, name='invoice_detail'),
    path('<int:pk>/cancel/', views.cancel_invoice_view, name='invoice_cancel'),
    path('<int:pk>/transfer/', views.transfer_invoice_view, name='invoice_transfer'),
    path('<int:pk>/settlement/', views.cash_settlement_view, name='invoice_settlement'),
    path('<int:pk>/attachment/', views.add_attachment_view, name='invoice_add_attachment'),
    path('<int:pk>/print/', views.invoice_print_view, name='invoice_print'),
    path('<int:pk>/edit-status/', views.edit_invoice_status_view, name='invoice_edit_status'),
    path('<int:pk>/edit-installments/', views.edit_installments_view, name='invoice_edit_installments'),
    path('public/contract/<str:token>/', views.invoice_public_view, name='invoice_public'),

    # Installment collection
    path('collection/', views.installment_collection_view, name='installment_collection'),
    path('collection/increment-whatsapp/<int:pk>/', views.increment_whatsapp_reminder, name='increment_whatsapp_reminder'),

    # Record payment on installment
    path('installment/<int:installment_pk>/pay/', views.record_payment_view, name='record_payment'),

    # API
    path('api/project/<int:project_id>/plans/', views.api_project_plans, name='api_project_plans'),
    path('api/unit/<int:unit_id>/info/', views.api_unit_info, name='api_unit_info'),

    # Bulk price increase (project-level)
    path('api/project/<int:project_id>/price-increase/', views.bulk_price_increase_view, name='bulk_price_increase'),

    # Price Calculator
    path('calculator/', views.calculator_view, name='calculator'),

    # Automated PDF Quotations & Smart Brochures
    path('quotations/<int:unit_id>/builder/', views.unit_quotation_builder_view, name='unit_quotation_builder'),
    path('quotations/<int:unit_id>/sheet/', views.unit_quotation_sheet_view, name='unit_quotation_sheet'),
    path('quotations/<int:unit_id>/pdf/', views.unit_quotation_pdf_download_view, name='unit_quotation_pdf'),
    path('quotations/share/<str:token>/', views.unit_quotation_public_view, name='unit_quotation_public'),

    # Legal Contracts & Official Document Generator (PAY-01)
    path('templates/', views.contract_template_list_view, name='contract_template_list'),
    path('templates/create/', views.contract_template_create_view, name='contract_template_create'),
    path('templates/<int:pk>/edit/', views.contract_template_edit_view, name='contract_template_edit'),
    path('templates/<int:pk>/delete/', views.contract_template_delete_view, name='contract_template_delete'),
    path('templates/<int:pk>/duplicate/', views.contract_template_duplicate_view, name='contract_template_duplicate'),
    path('templates/<int:pk>/set-default/', views.contract_template_set_default_view, name='contract_template_set_default'),
    path('templates/<int:pk>/preview/', views.contract_template_preview_view, name='contract_template_preview'),
    path('<int:pk>/contract/', views.contract_generate_view, name='contract_generate'),
    path('<int:pk>/contract/pdf/', views.contract_pdf_download_view, name='contract_pdf_download'),
    path('public/legal/<str:token>/', views.contract_public_legal_view, name='contract_public_legal'),
]
