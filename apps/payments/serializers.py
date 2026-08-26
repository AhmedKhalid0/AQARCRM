"""
Payments App Serializers — Contracts, Installments, Payments, Penalties & Attachments.
"""
from rest_framework import serializers
from .models import (
    PaymentPlanTemplate, Invoice, Installment, InstallmentPayment,
    ContractAttachment, LatePenalty, InvoiceLog,
    ContractTemplate, ContractClause, GeneratedContract
)


class PaymentPlanTemplateSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source='project.name', read_only=True)
    duration_years = serializers.ReadOnlyField()

    class Meta:
        model = PaymentPlanTemplate
        fields = '__all__'


class InstallmentPaymentSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)

    class Meta:
        model = InstallmentPayment
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at', 'receipt_number']


class LatePenaltySerializer(serializers.ModelSerializer):
    class Meta:
        model = LatePenalty
        fields = '__all__'
        read_only_fields = ['created_at']


class InstallmentSerializer(serializers.ModelSerializer):
    payment_records = InstallmentPaymentSerializer(many=True, read_only=True)
    penalties = LatePenaltySerializer(many=True, read_only=True)
    is_overdue = serializers.ReadOnlyField()
    total_remaining = serializers.ReadOnlyField()

    class Meta:
        model = Installment
        fields = '__all__'


class ContractAttachmentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source='uploaded_by.get_full_name', read_only=True)

    class Meta:
        model = ContractAttachment
        fields = '__all__'
        read_only_fields = ['uploaded_by', 'uploaded_at']


class InvoiceLogSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = InvoiceLog
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at']


class InvoiceSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source='lead.full_name', read_only=True)
    lead_phone = serializers.CharField(source='lead.phone', read_only=True)
    unit_number = serializers.CharField(source='unit.unit_number', read_only=True)
    project_name = serializers.CharField(source='unit.project.name', read_only=True)
    installments = InstallmentSerializer(many=True, read_only=True)
    attachments = ContractAttachmentSerializer(many=True, read_only=True)
    remaining_amount = serializers.ReadOnlyField()
    is_fully_paid = serializers.ReadOnlyField()

    class Meta:
        model = Invoice
        fields = '__all__'
        read_only_fields = ['invoice_number', 'created_by', 'created_at', 'updated_at']


class ContractClauseSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContractClause
        fields = '__all__'


class ContractTemplateSerializer(serializers.ModelSerializer):
    clauses = ContractClauseSerializer(many=True, read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)

    class Meta:
        model = ContractTemplate
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at', 'updated_at']


class GeneratedContractSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source='invoice.invoice_number', read_only=True)
    template_name = serializers.CharField(source='template.name', read_only=True)
    generated_by_name = serializers.CharField(source='generated_by.get_full_name', read_only=True)

    class Meta:
        model = GeneratedContract
        fields = '__all__'
        read_only_fields = ['generated_by', 'created_at', 'updated_at']

