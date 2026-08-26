"""
WhatsApp Celery Tasks — Async Message Dispatching & Campaigns.
"""
import logging
from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_whatsapp_message_async(self, phone, message_text, template_id=None):
    """إرسال رسالة واتساب في الخلفية مع إعادة المحاولة التلقائية عند الخطأ."""
    from apps.whatsapp.services import WhatsAppService
    try:
        service = WhatsAppService()
        result = service.send_message(phone=phone, message=message_text, template_id=template_id)
        logger.info(f"WhatsApp async message dispatched to {phone}: {result}")
        return {"status": "success", "phone": phone, "result": result}
    except Exception as exc:
        logger.warning(f"Error sending WhatsApp to {phone}: {exc}, retrying...")
        raise self.retry(exc=exc)


@shared_task(bind=True)
def broadcast_whatsapp_campaign_task(self, lead_ids, message_text):
    """إرسال حملة واتساب جماعية على دفعات في الخلفية."""
    from apps.leads.models import Lead

    leads = Lead.objects.filter(pk__in=lead_ids).exclude(phone='').exclude(phone__isnull=True)
    sent_count = 0

    for lead in leads:
        personalized_msg = message_text.replace('{full_name}', lead.full_name or 'عميلنا العزيز')
        send_whatsapp_message_async.delay(lead.phone, personalized_msg)
        sent_count += 1

    logger.info(f"WhatsApp campaign scheduled for {sent_count} leads.")
    return {"status": "success", "queued_count": sent_count}
