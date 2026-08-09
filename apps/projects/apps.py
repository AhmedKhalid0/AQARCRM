from django.apps import AppConfig


class ProjectsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.projects'
    verbose_name = 'إدارة المشاريع'

    def ready(self):
        from auditlog.registry import auditlog
        from .models import Project, Unit, UnitType, UnitStatus
        auditlog.register(Project)
        auditlog.register(Unit)
        auditlog.register(UnitType)
        auditlog.register(UnitStatus)
