from django.contrib import admin
from .models import (
    Invoice, Installment, InstallmentPayment, PaymentPlanTemplate,
    LatePenalty, ContractAttachment, InvoiceLog,
    ContractTemplate, ContractClause, GeneratedContract,
)


class ContractClauseInline(admin.TabularInline):
    model = ContractClause
    extra = 1
    fields = ['order', 'clause_number_label', 'title', 'body', 'is_mandatory']


@admin.register(ContractTemplate)
class ContractTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'template_type', 'project', 'is_default', 'is_active', 'font_family', 'border_style', 'created_at']
    list_filter = ['template_type', 'is_default', 'is_active', 'font_family', 'border_style', 'project']
    search_fields = ['name', 'title', 'preamble']
    inlines = [ContractClauseInline]


@admin.register(ContractClause)
class ContractClauseAdmin(admin.ModelAdmin):
    list_display = ['clause_number_label', 'title', 'template', 'order', 'is_mandatory']
    list_filter = ['template', 'is_mandatory']
    search_fields = ['clause_number_label', 'title', 'body']


@admin.register(GeneratedContract)
class GeneratedContractAdmin(admin.ModelAdmin):
    list_display = ['contract_title', 'invoice', 'template', 'version', 'status', 'generated_by', 'created_at']
    list_filter = ['status', 'template', 'created_at']
    search_fields = ['contract_title', 'invoice__invoice_number', 'invoice__lead__full_name']


class InstallmentInline(admin.TabularInline):
    model = Installment
    extra = 0
    fields = ['installment_number', 'label', 'amount', 'due_date', 'status', 'paid_amount']


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'lead', 'unit', 'total_amount', 'paid_amount', 'status', 'contract_date']
    list_filter = ['status', 'contract_date']
    search_fields = ['invoice_number', 'lead__full_name', 'unit__unit_number']
    inlines = [InstallmentInline]


@admin.register(Installment)
class InstallmentAdmin(admin.ModelAdmin):
    list_display = ['invoice', 'installment_number', 'label', 'amount', 'due_date', 'status', 'paid_amount']
    list_filter = ['status', 'due_date']
    search_fields = ['invoice__invoice_number', 'label']


@admin.register(InstallmentPayment)
class InstallmentPaymentAdmin(admin.ModelAdmin):
    list_display = ['installment', 'amount', 'payment_date', 'payment_method', 'receipt_number']
    list_filter = ['payment_method', 'payment_date']
    search_fields = ['receipt_number', 'installment__invoice__invoice_number']


@admin.register(PaymentPlanTemplate)
class PaymentPlanTemplateAdmin(admin.ModelAdmin):
    list_display = ['name_ar', 'project', 'down_payment_type', 'down_payment_value', 'num_installments', 'is_active']
    list_filter = ['is_active', 'project']
    search_fields = ['name', 'name_ar']


@admin.register(LatePenalty)
class LatePenaltyAdmin(admin.ModelAdmin):
    list_display = ['installment', 'amount', 'is_paid', 'is_waived', 'created_at']
    list_filter = ['is_paid', 'is_waived', 'applied_date']
    search_fields = ['installment__invoice__invoice_number', 'reason']


@admin.register(ContractAttachment)
class ContractAttachmentAdmin(admin.ModelAdmin):
    list_display = ['title', 'invoice', 'uploaded_by', 'uploaded_at']


@admin.register(InvoiceLog)
class InvoiceLogAdmin(admin.ModelAdmin):
    list_display = ['invoice', 'action', 'created_by', 'created_at']
    list_filter = ['action', 'created_at']
