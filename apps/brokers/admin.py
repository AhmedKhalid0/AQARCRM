from django.contrib import admin
from .models import BrokerCompany, BrokerEmployee, BrokerCommission, BrokerUnitHold


class BrokerEmployeeInline(admin.TabularInline):
    model = BrokerEmployee
    extra = 1
    fields = ('full_name', 'phone', 'email', 'role', 'is_active')


@admin.register(BrokerCompany)
class BrokerCompanyAdmin(admin.ModelAdmin):
    list_display = ('name', 'contact_person', 'phone', 'default_company_commission_rate', 'default_employee_commission_rate', 'is_active', 'created_at')
    list_filter = ('is_active', 'can_hold_units', 'created_at')
    search_fields = ('name', 'contact_person', 'phone', 'email')
    readonly_fields = ('access_token', 'created_at', 'updated_at')
    inlines = [BrokerEmployeeInline]
    filter_horizontal = ('allowed_projects',)


@admin.register(BrokerEmployee)
class BrokerEmployeeAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'broker', 'role', 'phone', 'email', 'is_active', 'created_at')
    list_filter = ('role', 'is_active', 'broker', 'created_at')
    search_fields = ('full_name', 'phone', 'email', 'broker__name')


@admin.register(BrokerCommission)
class BrokerCommissionAdmin(admin.ModelAdmin):
    list_display = (
        'broker', 'broker_employee', 'invoice', 'deal_amount',
        'company_commission_amount', 'company_status',
        'employee_commission_amount', 'employee_status',
        'total_commission_amount', 'created_at'
    )
    list_filter = ('company_status', 'employee_status', 'created_at')
    search_fields = ('broker__name', 'broker_employee__full_name', 'invoice__invoice_number')


@admin.register(BrokerUnitHold)
class BrokerUnitHoldAdmin(admin.ModelAdmin):
    list_display = ('unit', 'broker', 'broker_employee', 'client_name', 'client_phone', 'status', 'hold_start', 'hold_expires_at')
    list_filter = ('status', 'hold_start', 'hold_expires_at')
    search_fields = ('unit__unit_number', 'broker__name', 'broker_employee__full_name', 'client_name', 'client_phone')
