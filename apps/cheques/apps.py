from django.apps import AppConfig


class ChequesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.cheques'
    verbose_name = 'إدارة الشيكات وحوافظ الإيداع'

    def ready(self):
        try:
            from auditlog.registry import auditlog
            from .models import Cheque, ChequePortfolio
            auditlog.register(Cheque)
            auditlog.register(ChequePortfolio)
        except Exception:
            pass
