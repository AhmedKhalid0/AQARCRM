from django.contrib import admin
from .models import VoIPConfig, UserVoIPExtension, CallRecord


@admin.register(VoIPConfig)
class VoIPConfigAdmin(admin.ModelAdmin):
    list_display = ['provider', 'company_caller_id', 'is_active', 'inbound_routing_strategy', 'auto_ai_analysis']
    fieldsets = (
        ('الحالة والمزود العام', {
            'fields': ('is_active', 'provider', 'company_caller_id')
        }),
        ('إعدادات السنترال المحلي (Asterisk / FreePBX / Grandstream)', {
            'fields': ('server_host', 'server_port', 'ami_port', 'ami_username', 'ami_secret', 'webrtc_wss_url', 'context_name')
        }),
        ('إعدادات السنترال السحابي (Twilio / Zadarma)', {
            'fields': ('account_sid', 'auth_token', 'from_number')
        }),
        ('توجيه المكالمات وساعات العمل', {
            'fields': ('inbound_routing_strategy', 'working_hours_start', 'working_hours_end', 'work_days', 'after_hours_action', 'after_hours_forward_number', 'after_hours_message_ar')
        }),
        ('المكالمات الفائتة والأتمتة', {
            'fields': ('auto_create_lead_on_unknown', 'auto_whatsapp_on_missed', 'missed_call_whatsapp_template', 'missed_call_sla_minutes')
        }),
        ('الذكاء الاصطناعي الصوتي', {
            'fields': ('auto_ai_analysis', 'ai_api_key')
        }),
    )


@admin.register(UserVoIPExtension)
class UserVoIPExtensionAdmin(admin.ModelAdmin):
    list_display = ['extension_number', 'user', 'forward_to_mobile', 'is_webrtc_enabled', 'is_available_for_calls']
    list_filter = ['is_webrtc_enabled', 'is_available_for_calls']
    search_fields = ['extension_number', 'user__username', 'user__first_name', 'user__last_name']


@admin.register(CallRecord)
class CallRecordAdmin(admin.ModelAdmin):
    list_display = ['call_id', 'direction', 'caller_number', 'destination_number', 'agent', 'lead', 'call_status', 'duration_seconds', 'start_time', 'sentiment']
    list_filter = ['direction', 'call_status', 'sentiment', 'is_callback_completed', 'start_time']
    search_fields = ['call_id', 'caller_number', 'destination_number', 'lead__full_name', 'agent__username']
    readonly_fields = ['call_id', 'start_time', 'end_time', 'duration_seconds', 'ai_analyzed_at']
