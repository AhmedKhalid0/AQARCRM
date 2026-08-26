"""
Payments App API URLs.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api_views import (
    InvoiceViewSet, InstallmentViewSet,
    InstallmentPaymentViewSet, LatePenaltyViewSet,
    ContractAttachmentViewSet, PaymentPlanTemplateViewSet,
    ContractTemplateViewSet, GeneratedContractViewSet
)

router = DefaultRouter()
router.register(r'invoices', InvoiceViewSet, basename='api_invoice')
router.register(r'installments', InstallmentViewSet, basename='api_installment')
router.register(r'payments', InstallmentPaymentViewSet, basename='api_payment')
router.register(r'penalties', LatePenaltyViewSet, basename='api_penalty')
router.register(r'attachments', ContractAttachmentViewSet, basename='api_contract_attachment')
router.register(r'plans', PaymentPlanTemplateViewSet, basename='api_plan')
router.register(r'templates', ContractTemplateViewSet, basename='api_contract_template')
router.register(r'generated', GeneratedContractViewSet, basename='api_generated_contract')

urlpatterns = [
    path('', include(router.urls)),
]

