from django.contrib import admin
from .models import MetaLeadGenConfig, MetaLeadFormMapping, MetaLeadGenLog


@admin.register(MetaLeadGenConfig)
class MetaLeadGenConfigAdmin(admin.ModelAdmin):
    list_display = ['page_name', 'page_id', 'is_active', 'auto_distribute', 'updated_at']


@admin.register(MetaLeadFormMapping)
class MetaLeadFormMappingAdmin(admin.ModelAdmin):
    list_display = ['form_name', 'form_id', 'project', 'default_unit_type', 'is_active', 'created_at']
    list_filter = ['is_active', 'project']
    search_fields = ['form_name', 'form_id']


@admin.register(MetaLeadGenLog)
class MetaLeadGenLogAdmin(admin.ModelAdmin):
    list_display = ['full_name', 'phone', 'form_name', 'campaign_name', 'lead', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['full_name', 'phone', 'leadgen_id', 'form_id', 'campaign_name']
    readonly_fields = ['created_at']
