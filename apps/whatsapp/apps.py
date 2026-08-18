from django.apps import AppConfig


class WhatsappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.whatsapp'
    verbose_name = 'واتساب سحابي والربط الإعلاني'

    def ready(self):
        try:
            from auditlog.registry import auditlog
            from .models import WhatsAppConfig, WhatsAppConversation, WhatsAppMessage
            auditlog.register(WhatsAppConfig)
            auditlog.register(WhatsAppConversation)
            auditlog.register(WhatsAppMessage)
        except Exception:
            pass
