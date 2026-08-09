from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.accounts'
    verbose_name = 'إدارة المستخدمين'

    def ready(self):
        from auditlog.registry import auditlog
        from .models import UserProfile, Role
        auditlog.register(UserProfile)
        auditlog.register(Role)
