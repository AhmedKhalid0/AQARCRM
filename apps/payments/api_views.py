"""
Payments API Views — REST ViewSets for Contracts, Installments, Payments & Penalties.
"""
from rest_framework import viewsets, permissions, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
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


class InvoiceViewSet(viewsets.ModelViewSet):
    """عقود البيع والفواتير العقارية"""
    queryset = Invoice.objects.select_related(
        'lead', 'unit', 'unit__project', 'payment_plan', 'created_by'
    ).prefetch_related('installments', 'installments__payment_records', 'attachments').all()
    serializer_class = InvoiceSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'lead', 'unit', 'contract_date']
    search_fields = ['invoice_number', 'lead__full_name', 'lead__phone', 'unit__unit_number']
    ordering_fields = ['contract_date', 'total_amount', 'created_at']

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
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['invoice', 'status', 'due_date']
    search_fields = ['label', 'invoice__invoice_number', 'invoice__lead__full_name']
    ordering_fields = ['due_date', 'amount', 'installment_number']

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        """تسجيل دفعة سداد للقسط"""
        from decimal import Decimal
        installment = self.get_object()
        raw_amount = request.data.get('amount')
        payment_method = request.data.get('payment_method', 'cash')
        notes = request.data.get('notes', '')

        try:
            amount = Decimal(str(raw_amount))
        except (ValueError, TypeError, decimal.InvalidOperation if 'decimal' in globals() else Exception):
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
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['installment', 'payment_method', 'payment_date']
    search_fields = ['receipt_number', 'notes']


class LatePenaltyViewSet(viewsets.ModelViewSet):
    """غرامات التأخير للأقساط"""
    queryset = LatePenalty.objects.select_related('installment', 'waived_by').all()
    serializer_class = LatePenaltySerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['installment', 'is_paid', 'is_waived']


class ContractAttachmentViewSet(viewsets.ModelViewSet):
    """مرفقات ووثائق العقود"""
    queryset = ContractAttachment.objects.select_related('invoice', 'uploaded_by').all()
    serializer_class = ContractAttachmentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['invoice']
    search_fields = ['title']

    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)


class PaymentPlanTemplateViewSet(viewsets.ReadOnlyModelViewSet):
    """قوالب خطط السداد"""
    queryset = PaymentPlanTemplate.objects.select_related('project').filter(is_active=True)
    serializer_class = PaymentPlanTemplateSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['project', 'down_payment_type', 'interest_type']
    search_fields = ['name', 'name_ar']


class ContractTemplateViewSet(viewsets.ModelViewSet):
    """قوالب ونماذج عقود البيع الرسمية (PAY-01)"""
    queryset = ContractTemplate.objects.select_related('project', 'created_by').prefetch_related('clauses').all()
    serializer_class = ContractTemplateSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['template_type', 'project', 'is_default', 'is_active']
    search_fields = ['name', 'title', 'preamble']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class GeneratedContractViewSet(viewsets.ReadOnlyModelViewSet):
    """أرشيف العقود المولدة للعملاء (PAY-01)"""
    queryset = GeneratedContract.objects.select_related('invoice', 'template', 'generated_by').all()
    serializer_class = GeneratedContractSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['invoice', 'template', 'status']
    search_fields = ['contract_title', 'invoice__invoice_number']

