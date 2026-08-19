from django.apps import AppConfig


class SmsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.sms'
    verbose_name = 'بوابة الرسائل النصية القصيرة (SMS)'

    def ready(self):
        try:
            import apps.sms.signals  # noqa
        except Exception:
            pass

        try:
            from auditlog.registry import auditlog
            from .models import (
                SMSGatewayConfig, SMSTemplate, SMSMessageLog,
                SMSCampaign, SMSAutomationRule, SMSAutomationExecutionLog
            )
            auditlog.register(SMSGatewayConfig)
            auditlog.register(SMSTemplate)
            auditlog.register(SMSMessageLog)
            auditlog.register(SMSCampaign)
            auditlog.register(SMSAutomationRule)
        except Exception:
            pass
