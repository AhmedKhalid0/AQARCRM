from django.contrib import admin
from .models import BrokerCompany, BrokerCommission


@admin.register(BrokerCompany)
class BrokerCompanyAdmin(admin.ModelAdmin):
    list_display = ('name', 'contact_person', 'phone', 'default_commission_rate', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'contact_person', 'phone', 'email')
    readonly_fields = ('access_token', 'created_at', 'updated_at')


@admin.register(BrokerCommission)
class BrokerCommissionAdmin(admin.ModelAdmin):
    list_display = ('broker', 'invoice', 'deal_amount', 'commission_rate', 'commission_amount', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('broker__name', 'invoice__invoice_number')
