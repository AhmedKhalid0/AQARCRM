from django.contrib import admin
from .models import Cheque, ChequePortfolio, ChequeActionLog


class ChequeActionLogInLine(admin.TabularInline):
    model = ChequeActionLog
    extra = 0
    readonly_fields = ['action', 'performed_by', 'timestamp', 'notes']
    can_delete = False


@admin.register(Cheque)
class ChequeAdmin(admin.ModelAdmin):
    list_display = ['cheque_number', 'lead', 'invoice', 'bank_name', 'amount', 'due_date', 'status', 'portfolio']
    list_filter = ['status', 'bank_name', 'due_date', 'portfolio']
    search_fields = ['cheque_number', 'drawer_name', 'lead__full_name', 'invoice__invoice_number', 'bank_name']
    inlines = [ChequeActionLogInLine]
    date_hierarchy = 'due_date'


class ChequeInLine(admin.TabularInline):
    model = Cheque
    extra = 0
    fields = ['cheque_number', 'lead', 'amount', 'due_date', 'status']
    readonly_fields = ['cheque_number', 'lead', 'amount', 'due_date', 'status']
    show_change_link = True
    can_delete = False


@admin.register(ChequePortfolio)
class ChequePortfolioAdmin(admin.ModelAdmin):
    list_display = ['portfolio_number', 'depositing_bank', 'submission_date', 'cheques_count', 'total_amount', 'status']
    list_filter = ['status', 'depositing_bank', 'submission_date']
    search_fields = ['portfolio_number', 'depositing_bank', 'bank_account_number']
    inlines = [ChequeInLine]
    date_hierarchy = 'submission_date'


@admin.register(ChequeActionLog)
class ChequeActionLogAdmin(admin.ModelAdmin):
    list_display = ['cheque', 'action', 'performed_by', 'timestamp']
    list_filter = ['action', 'timestamp']
    search_fields = ['cheque__cheque_number', 'notes']
