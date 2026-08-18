from django.apps import AppConfig

class LeadsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.leads'
    verbose_name = 'إدارة العملاء'

    def ready(self):
        import apps.leads.signals
        from auditlog.registry import auditlog
        from .models import Lead, LeadSource
        auditlog.register(Lead)
        auditlog.register(LeadSource)
