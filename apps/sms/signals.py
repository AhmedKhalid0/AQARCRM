import logging
from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.payments.models import Invoice, Installment
from apps.leads.models import Lead
from .automation_services import SMSAutomationService

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Invoice)
def handle_invoice_contract_welcome_sms(sender, instance, created, **kwargs):
    """إطلاق ترحيب التعاقد وشراء الوحدة تلقائياً"""
    try:
        if created or instance.status == 'active':
            SMSAutomationService.trigger_contract_welcome(instance)
    except Exception as e:
        logger.error(f"Error in handle_invoice_contract_welcome_sms: {e}")


@receiver(post_save, sender=Installment)
def handle_installment_payment_received_sms(sender, instance, created, **kwargs):
    """إطلاق تأكيد وشكر استلام سداد القسط/الدفعة تلقائياً"""
    try:
        if instance.status == 'paid' and (instance.paid_amount and instance.paid_amount > 0):
            SMSAutomationService.trigger_payment_received(instance)
    except Exception as e:
        logger.error(f"Error in handle_installment_payment_received_sms: {e}")


@receiver(post_save, sender=Lead)
def handle_new_lead_welcome_sms(sender, instance, created, **kwargs):
    """إطلاق ترحيب العميل الجديد فور تسجيله"""
    try:
        if created:
            SMSAutomationService.trigger_lead_welcome(instance)
    except Exception as e:
        logger.error(f"Error in handle_new_lead_welcome_sms: {e}")
