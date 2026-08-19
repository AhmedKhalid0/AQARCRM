from django.contrib import admin
from .models import AIChatSession, AIChatMessage


class AIChatMessageInline(admin.TabularInline):
    model = AIChatMessage
    extra = 0
    readonly_fields = ('sender', 'content', 'sql_query', 'execution_time_ms', 'created_at')


@admin.register(AIChatSession)
class AIChatSessionAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'is_active', 'created_at', 'updated_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('title', 'user__username', 'user__first_name', 'user__last_name')
    inlines = [AIChatMessageInline]


@admin.register(AIChatMessage)
class AIChatMessageAdmin(admin.ModelAdmin):
    list_display = ('session', 'sender', 'content_preview', 'execution_time_ms', 'is_error', 'created_at')
    list_filter = ('sender', 'is_error', 'created_at')
    search_fields = ('content', 'sql_query', 'session__title')

    def content_preview(self, obj):
        return obj.content[:60]
    content_preview.short_description = 'محتوى الرسالة'
