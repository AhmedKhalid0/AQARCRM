"""
Payments API Views — REST ViewSets for Contracts, Installments, Payments & Penalties.
"""
from decimal import Decimal, InvalidOperation
from django.db.models import Q
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from apps.accounts.permissions import (
    IsInternalCRMUser, HasModulePermission, is_finance_full_scope
)
from .models import (
    PaymentPlanTemplate, Invoice, Installment, InstallmentPayment,
    LatePenalty, ContractAttachment, ContractTemplate, GeneratedContract
)
from .serializers import (
    PaymentPlanTemplateSerializer, InvoiceSerializer,
    InstallmentSerializer, InstallmentPaymentSerializer,
    LatePenaltySerializer, ContractAttachmentSerializer,
    ContractTemplateSerializer, GeneratedContractSerializer
)

FINANCE_MANAGER_ROLES = ['admin', 'sales_manager', 'accountant']


class InvoiceViewSet(viewsets.ModelViewSet):
    """عقود البيع والفواتير العقارية"""
    queryset = Invoice.objects.select_related(
        'lead', 'unit', 'unit__project', 'payment_plan', 'created_by'
    ).prefetch_related('installments', 'installments__payment_records', 'attachments').all()
    serializer_class = InvoiceSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'lead', 'unit', 'contract_date']
    search_fields = ['invoice_number', 'lead__full_name', 'lead__phone', 'unit__unit_number']
    ordering_fields = ['contract_date', 'total_amount', 'created_at']

    def get_permissions(self):
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasModulePermission('finance', 'edit_contract', allowed_roles=FINANCE_MANAGER_ROLES)]
        if self.action == 'create':
            return [IsInternalCRMUser(), HasModulePermission('finance', 'create_contract', allowed_roles=FINANCE_MANAGER_ROLES)]
        return [IsInternalCRMUser(), HasModulePermission('finance', 'view', allowed_roles=FINANCE_MANAGER_ROLES)]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Invoice.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return Invoice.objects.none()
        if is_finance_full_scope(user):
            return qs
        return qs.filter(
            Q(lead__assigned_to=user) | Q(lead__created_by=user) | Q(created_by=user)
        )

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['get'])
    def statement(self, request, pk=None):
        """كشف حساب تفصيلي للعقد والأقساط"""
        invoice = self.get_object()
        installments = invoice.installments.all()
        return Response({
            'invoice_number': invoice.invoice_number,
            'lead': invoice.lead.full_name,
            'unit': invoice.unit.unit_number,
            'project': invoice.unit.project.name,
            'total_amount': invoice.total_amount,
            'paid_amount': invoice.paid_amount,
            'remaining_amount': invoice.remaining_amount,
            'is_fully_paid': invoice.is_fully_paid,
            'installments': InstallmentSerializer(installments, many=True).data
        })


class InstallmentViewSet(viewsets.ModelViewSet):
    """أقساط العقود وجداول السداد"""
    queryset = Installment.objects.select_related(
        'invoice', 'invoice__lead', 'invoice__unit'
    ).prefetch_related('payment_records', 'penalties').all()
    serializer_class = InstallmentSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['invoice', 'status', 'due_date']
    search_fields = ['label', 'invoice__invoice_number', 'invoice__lead__full_name']
    ordering_fields = ['due_date', 'amount', 'installment_number']

    def get_permissions(self):
        if self.action in ['pay', 'create', 'update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasModulePermission('finance', 'collect_installment', allowed_roles=FINANCE_MANAGER_ROLES)]
        return [IsInternalCRMUser(), HasModulePermission('finance', 'view', allowed_roles=FINANCE_MANAGER_ROLES)]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Installment.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return Installment.objects.none()
        if is_finance_full_scope(user):
            return qs
        return qs.filter(
            Q(invoice__lead__assigned_to=user)
            | Q(invoice__lead__created_by=user)
            | Q(invoice__created_by=user)
        )

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        """تسجيل دفعة سداد للقسط"""
        installment = self.get_object()
        raw_amount = request.data.get('amount')
        payment_method = request.data.get('payment_method', 'cash')
        notes = request.data.get('notes', '')

        try:
            amount = Decimal(str(raw_amount))
        except (ValueError, TypeError, InvalidOperation):
            return Response({'error': 'يرجى إدخال مبلغ سداد صحيح.'}, status=status.HTTP_400_BAD_REQUEST)

        if amount <= Decimal('0'):
            return Response({'error': 'يرجى إدخال مبلغ سداد صحيح.'}, status=status.HTTP_400_BAD_REQUEST)

        if amount > installment.total_remaining:
            return Response({'error': f'المبلغ المدخل ({amount}) أكبر من المتبقي من القسط ({installment.total_remaining}).'}, status=status.HTTP_400_BAD_REQUEST)

        # Create payment record
        payment = InstallmentPayment.objects.create(
            installment=installment,
            amount=amount,
            payment_method=payment_method,
            payment_date=timezone.now().date(),
            notes=notes,
            created_by=request.user
        )

        installment.paid_amount = (installment.paid_amount or Decimal('0')) + amount
        installment.update_status()

        # Update invoice
        invoice = installment.invoice
        invoice.recalculate_paid()

        return Response({
            'message': 'تم تسجيل السداد بنجاح.',
            'payment': InstallmentPaymentSerializer(payment).data,
            'installment_status': installment.status,
            'remaining_installment': float(installment.total_remaining),
        })


class InstallmentPaymentViewSet(viewsets.ReadOnlyModelViewSet):
    """سندات ودفعات التحصيل"""
    queryset = InstallmentPayment.objects.select_related(
        'installment', 'installment__invoice', 'created_by'
    ).all()
    serializer_class = InstallmentPaymentSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['installment', 'payment_method', 'payment_date']
    search_fields = ['receipt_number', 'notes']

    def get_permissions(self):
        return [IsInternalCRMUser(), HasModulePermission('finance', 'view', allowed_roles=FINANCE_MANAGER_ROLES)]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return InstallmentPayment.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return InstallmentPayment.objects.none()
        if is_finance_full_scope(user):
            return qs
        return qs.filter(
            Q(installment__invoice__lead__assigned_to=user)
            | Q(installment__invoice__lead__created_by=user)
            | Q(installment__invoice__created_by=user)
            | Q(created_by=user)
        )


class LatePenaltyViewSet(viewsets.ModelViewSet):
    """غرامات التأخير للأقساط"""
    queryset = LatePenalty.objects.select_related('installment', 'waived_by').all()
    serializer_class = LatePenaltySerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['installment', 'is_paid', 'is_waived']

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasModulePermission('finance', 'collect_installment', allowed_roles=FINANCE_MANAGER_ROLES)]
        return [IsInternalCRMUser(), HasModulePermission('finance', 'view', allowed_roles=FINANCE_MANAGER_ROLES)]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return LatePenalty.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return LatePenalty.objects.none()
        if is_finance_full_scope(user):
            return qs
        return qs.filter(
            Q(installment__invoice__lead__assigned_to=user)
            | Q(installment__invoice__lead__created_by=user)
            | Q(installment__invoice__created_by=user)
        )


class ContractAttachmentViewSet(viewsets.ModelViewSet):
    """مرفقات ووثائق العقود"""
    queryset = ContractAttachment.objects.select_related('invoice', 'uploaded_by').all()
    serializer_class = ContractAttachmentSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['invoice']
    search_fields = ['title']

    def get_permissions(self):
        if self.action == 'destroy':
            return [IsInternalCRMUser(), HasModulePermission('finance', 'edit_contract', allowed_roles=FINANCE_MANAGER_ROLES)]
        return [IsInternalCRMUser(), HasModulePermission('finance', 'view', allowed_roles=FINANCE_MANAGER_ROLES)]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return ContractAttachment.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return ContractAttachment.objects.none()
        if is_finance_full_scope(user):
            return qs
        return qs.filter(
            Q(invoice__lead__assigned_to=user)
            | Q(invoice__lead__created_by=user)
            | Q(invoice__created_by=user)
            | Q(uploaded_by=user)
        )

    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)


class PaymentPlanTemplateViewSet(viewsets.ReadOnlyModelViewSet):
    """قوالب خطط السداد"""
    queryset = PaymentPlanTemplate.objects.select_related('project').filter(is_active=True)
    serializer_class = PaymentPlanTemplateSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['project', 'down_payment_type', 'interest_type']
    search_fields = ['name', 'name_ar']


class ContractTemplateViewSet(viewsets.ModelViewSet):
    """قوالب ونماذج عقود البيع الرسمية (PAY-01)"""
    queryset = ContractTemplate.objects.select_related('project', 'created_by').prefetch_related('clauses').all()
    serializer_class = ContractTemplateSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['template_type', 'project', 'is_default', 'is_active']
    search_fields = ['name', 'title', 'preamble']

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasModulePermission('finance', 'edit_contract', allowed_roles=FINANCE_MANAGER_ROLES)]
        return [IsInternalCRMUser()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class GeneratedContractViewSet(viewsets.ReadOnlyModelViewSet):
    """أرشيف العقود المولدة للعملاء (PAY-01)"""
    queryset = GeneratedContract.objects.select_related('invoice', 'template', 'generated_by').all()
    serializer_class = GeneratedContractSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['invoice', 'template', 'status']
    search_fields = ['contract_title', 'invoice__invoice_number']

    def get_permissions(self):
        return [IsInternalCRMUser(), HasModulePermission('finance', 'view', allowed_roles=FINANCE_MANAGER_ROLES)]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return GeneratedContract.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return GeneratedContract.objects.none()
        if is_finance_full_scope(user):
            return qs
        return qs.filter(
            Q(invoice__lead__assigned_to=user)
            | Q(invoice__lead__created_by=user)
            | Q(invoice__created_by=user)
        )

