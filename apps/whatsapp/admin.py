from django.contrib import admin
from .models import WhatsAppConfig, WhatsAppConversation, WhatsAppMessage, WhatsAppWebhookLog


@admin.register(WhatsAppConfig)
class WhatsAppConfigAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'phone_number_id', 'is_active', 'auto_create_lead', 'auto_reply_enabled', 'updated_at']


class WhatsAppMessageInline(admin.TabularInline):
    model = WhatsAppMessage
    extra = 0
    readonly_fields = ['message_id', 'direction', 'message_type', 'text', 'status', 'created_at']
    can_delete = False


@admin.register(WhatsAppConversation)
class WhatsAppConversationAdmin(admin.ModelAdmin):
    list_display = ['phone', 'display_name', 'lead', 'assigned_to', 'last_message_at', 'unread_count', 'is_window_open']
    list_filter = ['assigned_to', 'is_archived']
    search_fields = ['phone', 'profile_name', 'lead__full_name', 'ad_title']
    inlines = [WhatsAppMessageInline]


@admin.register(WhatsAppMessage)
class WhatsAppMessageAdmin(admin.ModelAdmin):
    list_display = ['conversation', 'direction', 'message_type', 'status', 'sent_by', 'created_at']
    list_filter = ['direction', 'message_type', 'status']
    search_fields = ['conversation__phone', 'text', 'message_id']


@admin.register(WhatsAppWebhookLog)
class WhatsAppWebhookLogAdmin(admin.ModelAdmin):
    list_display = ['event_type', 'sender_phone', 'status', 'created_at']
    list_filter = ['event_type', 'status']
    readonly_fields = ['created_at']
