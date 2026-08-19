from django.contrib import admin
from .models import SMSGatewayConfig, SMSTemplate, SMSMessageLog, SMSCampaign


@admin.register(SMSGatewayConfig)
class SMSGatewayConfigAdmin(admin.ModelAdmin):
    list_display = ['provider', 'sender_id', 'is_active', 'cached_balance', 'balance_currency', 'updated_at']


@admin.register(SMSTemplate)
class SMSTemplateAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'is_active', 'created_by', 'created_at']
    list_filter = ['category', 'is_active']
    search_fields = ['title', 'message_body']


@admin.register(SMSMessageLog)
class SMSMessageLogAdmin(admin.ModelAdmin):
    list_display = ['recipient_phone', 'lead', 'provider', 'status', 'parts_count', 'sent_by', 'sent_at']
    list_filter = ['status', 'provider', 'sent_at']
    search_fields = ['recipient_phone', 'message_body', 'provider_message_id']
    readonly_fields = ['sent_at']


@admin.register(SMSCampaign)
class SMSCampaignAdmin(admin.ModelAdmin):
    list_display = ['title', 'total_recipients', 'sent_count', 'failed_count', 'created_by', 'created_at']
    list_filter = ['created_at']
    search_fields = ['title', 'target_description']
