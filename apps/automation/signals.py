import logging
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from apps.leads.models import Lead
from apps.payments.models import Invoice, Payment
from apps.automation.services.engine import AutomationEngine

logger = logging.getLogger(__name__)


# Track old stage on Lead for stage change detection
@receiver(pre_save, sender=Lead)
def lead_pre_save_stage_tracker(sender, instance, **kwargs):
    if instance.pk:
        try:
            old_lead = Lead.objects.get(pk=instance.pk)
            instance._old_stage_id = getattr(old_lead, 'current_stage_id', None)
        except Lead.DoesNotExist:
            instance._old_stage_id = None
    else:
        instance._old_stage_id = None


@receiver(post_save, sender=Lead)
def lead_automation_trigger(sender, instance, created, **kwargs):
    """إطلاق قواعد الأتمتة عند إنشاء عميل أو تغيير مرحلته"""
    try:
        if created:
            AutomationEngine.trigger_event('lead_created', instance)
        else:
            old_stage = getattr(instance, '_old_stage_id', None)
            new_stage = getattr(instance, 'current_stage_id', None)
            if old_stage is not None and old_stage != new_stage:
                AutomationEngine.trigger_event('lead_stage_changed', instance)
    except Exception as e:
        logger.exception(f"[Automation Signals] Error triggering lead rule: {e}")


@receiver(post_save, sender=Invoice)
def contract_automation_trigger(sender, instance, created, **kwargs):
    """إطلاق قواعد الأتمتة عند تسجيل وتوقيع عقد جديد"""
    if created:
        try:
            AutomationEngine.trigger_event('contract_created', instance)
        except Exception as e:
            logger.exception(f"[Automation Signals] Error triggering contract rule: {e}")


@receiver(post_save, sender=Payment)
def payment_automation_trigger(sender, instance, created, **kwargs):
    """إطلاق قواعد الأتمتة عند تحصيل دفعة أو سند قبض"""
    if created:
        try:
            AutomationEngine.trigger_event('payment_received', instance)
        except Exception as e:
            logger.exception(f"[Automation Signals] Error triggering payment rule: {e}")


# Optional VoIP call trigger
try:
    from apps.voip.models import VoIPCallLog
    @receiver(post_save, sender=VoIPCallLog)
    def voip_call_automation_trigger(sender, instance, created, **kwargs):
        if created:
            try:
                AutomationEngine.trigger_event('call_completed', instance)
            except Exception as e:
                logger.exception(f"[Automation Signals] Error triggering call rule: {e}")
except ImportError:
    pass
