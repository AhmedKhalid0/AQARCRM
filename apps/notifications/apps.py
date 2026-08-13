from django.apps import AppConfig

class NotificationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.notifications'
    verbose_name = 'الإشعارات'

    def ready(self):
        import apps.notifications.signals
        from auditlog.registry import auditlog
        from .models import Notification
        auditlog.register(Notification)
