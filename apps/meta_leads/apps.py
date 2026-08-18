from django.apps import AppConfig


class MetaLeadsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.meta_leads'
    verbose_name = 'إعلانات استمارات فيسبوك (Meta Leads)'

    def ready(self):
        try:
            from auditlog.registry import auditlog
            from .models import MetaLeadGenConfig, MetaLeadFormMapping
            auditlog.register(MetaLeadGenConfig)
            auditlog.register(MetaLeadFormMapping)
        except Exception:
            pass
