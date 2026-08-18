from django.apps import AppConfig
class ActivitiesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.activities'
    verbose_name = 'الأنشطة'
    def ready(self):
        from auditlog.registry import auditlog
        from .models import Activity, ActivityType, WhatsAppTemplate
        auditlog.register(Activity)
        auditlog.register(ActivityType)
        auditlog.register(WhatsAppTemplate)
