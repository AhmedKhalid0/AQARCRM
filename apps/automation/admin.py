from django.contrib import admin
from .models import AutomationRule, AutomationTemplate, AutomationLog


@admin.register(AutomationTemplate)
class AutomationTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'module', 'trigger_type', 'usage_count', 'is_system']
    list_filter = ['category', 'module', 'trigger_type', 'is_system', 'channel_email', 'channel_whatsapp', 'channel_in_app', 'channel_sms']
    search_fields = ['name', 'description', 'message_template']


@admin.register(AutomationRule)
class AutomationRuleAdmin(admin.ModelAdmin):
    list_display = ['name', 'module', 'trigger_type', 'is_active', 'execution_count', 'last_run_at']
    list_filter = ['module', 'trigger_type', 'is_active', 'channel_email', 'channel_whatsapp', 'channel_in_app', 'channel_sms']
    search_fields = ['name', 'email_subject', 'message_template']


@admin.register(AutomationLog)
class AutomationLogAdmin(admin.ModelAdmin):
    list_display = ['rule', 'trigger_event', 'status', 'channels_used', 'created_at']
    list_filter = ['status', 'trigger_event', 'created_at']
    search_fields = ['rule__name', 'target_object_repr', 'rendered_message', 'recipients_summary']
    readonly_fields = ['created_at']

