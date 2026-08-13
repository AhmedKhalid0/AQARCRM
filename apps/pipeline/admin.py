from django.contrib import admin
from .models import Stage, LeadStageHistory

@admin.register(Stage)
class StageAdmin(admin.ModelAdmin):
    list_display = ['name_ar', 'name', 'color', 'order', 'is_default', 'is_won', 'is_lost', 'is_active']
    list_filter = ['is_active']
    ordering = ['order']

@admin.register(LeadStageHistory)
class LeadStageHistoryAdmin(admin.ModelAdmin):
    list_display = ['lead', 'from_stage', 'to_stage', 'changed_by', 'changed_at']
    list_filter = ['to_stage', 'changed_by']
