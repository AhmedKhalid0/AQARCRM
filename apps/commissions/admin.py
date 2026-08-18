from django.contrib import admin
from .models import CommissionPlan, CommissionTier, SalesTarget, DealCommission


class CommissionTierInline(admin.TabularInline):
    model = CommissionTier
    extra = 1


@admin.register(CommissionPlan)
class CommissionPlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'calculation_type', 'default_rate', 'fixed_amount', 'manager_override_rate', 'is_default', 'is_active')
    list_filter = ('calculation_type', 'is_default', 'is_active')
    search_fields = ('name',)
    inlines = [CommissionTierInline]


@admin.register(SalesTarget)
class SalesTargetAdmin(admin.ModelAdmin):
    list_display = ('user', 'period_type', 'start_date', 'end_date', 'target_amount', 'target_units_count', 'achievement_percentage', 'created_by')
    list_filter = ('period_type', 'start_date', 'end_date')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')


@admin.register(DealCommission)
class DealCommissionAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'agent', 'deal_amount', 'agent_commission_amount', 'total_commission', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('invoice__invoice_number', 'agent__username', 'agent__first_name', 'agent__last_name')
