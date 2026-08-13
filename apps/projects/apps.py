from django.apps import AppConfig


class ProjectsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.projects'
    verbose_name = 'إدارة المشاريع'

    def ready(self):
        from auditlog.registry import auditlog
        from .models import Project, Unit, UnitType, UnitStatus, UnitFeature, UnitAttachment
        auditlog.register(Project)
        auditlog.register(Unit)
        auditlog.register(UnitType)
        auditlog.register(UnitStatus)
        auditlog.register(UnitFeature)
        auditlog.register(UnitAttachment)
