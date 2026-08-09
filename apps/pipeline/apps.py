from django.apps import AppConfig


class PipelineConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.pipeline'
    verbose_name = 'مسار المبيعات'

    def ready(self):
        from auditlog.registry import auditlog
        from .models import Stage
        auditlog.register(Stage)
