from django.apps import AppConfig


class AutomationConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.automation'
    verbose_name = 'الأتمتة وسير العمل'

    def ready(self):
        try:
            import apps.automation.signals  # noqa
        except ImportError:
            pass
