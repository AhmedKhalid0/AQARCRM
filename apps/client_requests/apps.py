from django.apps import AppConfig

class ClientRequestsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.client_requests'
    verbose_name = 'طلبات العملاء'

    def ready(self):
        from auditlog.registry import auditlog
        from .models import ClientRequest, RequestUnitProposal
        auditlog.register(ClientRequest)
        auditlog.register(RequestUnitProposal)
