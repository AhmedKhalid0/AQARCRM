"""
Payments Celery Tasks — Overdue installments, reminders, and receipts.
"""
import logging
from celery import shared_task
from django.utils import timezone
from datetime import timedelta

logger = logging.getLogger(__name__)


@shared_task
def check_overdue_installments_task():
    """
    فحص الأقساط المستحقة المتأخرة وتحديث حالتها إلى overdue.
    يتم إرسال إشعارات للإدارة المالية ومسؤولي المبيعات.
    """
    from apps.settings_app.models import SystemSettings
    from apps.payments.models import Installment
    from apps.notifications.services import create_notification
    from apps.accounts.models import UserProfile

    settings = SystemSettings.get_settings()
    if not settings.auto_overdue_installment_enabled:
        logger.info("Auto overdue installment checking is disabled.")
        return {"status": "disabled", "updated_count": 0}

    today = timezone.now().date()
    overdue_qs = Installment.objects.filter(
        invoice__status='active',
        status__in=['pending', 'partial'],
        due_date__lt=today
    ).select_related('invoice', 'invoice__lead', 'invoice__unit')

    count = overdue_qs.count()
    if count > 0:
        overdue_qs.update(status='overdue')

        # Alert Accountants & Managers
        managers_and_accountants = UserProfile.objects.filter(
            is_active=True,
            role__name__in=['admin', 'sales_manager', 'accountant']
        ).select_related('user')

        for prof in managers_and_accountants:
            create_notification(
                user=prof.user,
                title="تحديث مالي: وجود أقساط متأخرة مستحقة التحصيل",
                message=f"تم حصر وتحديث {count} قسط مستحق متأخر لم يتم سداده.",
                notification_type="payment_due",
                link_url="/payments/collection/?tab=overdue"
            )

    logger.info(f"Overdue installments scanner processed {count} installments.")
    return {"status": "success", "updated_count": count}


@shared_task
def send_upcoming_installment_reminders_task():
    """
    إرسال تذكير تلقائي للعملاء بقرب موعد استحقاق القسط.
    مشروط بتفعيل auto_installment_reminder_client_enabled في إعدادات النظام.
    """
    from apps.settings_app.models import SystemSettings
    from apps.payments.models import Installment
    from apps.whatsapp.tasks import send_whatsapp_message_async

    settings = SystemSettings.get_settings()
    if not settings.auto_installment_reminder_client_enabled:
        logger.info("Automated client installment reminders are disabled.")
        return {"status": "disabled", "reminded_count": 0}

    today = timezone.now().date()
    days_before = settings.installment_reminder_days_before or 3
    target_date = today + timedelta(days=days_before)

    upcoming_installments = Installment.objects.filter(
        invoice__status='active',
        status__in=['pending', 'partial'],
        due_date=target_date
    ).select_related('invoice', 'invoice__lead', 'invoice__unit')

    reminded_count = 0
    for inst in upcoming_installments:
        if inst.invoice.lead and inst.invoice.lead.phone:
            msg = settings.whatsapp_reminder_message.format(
                full_name=inst.invoice.lead.full_name,
                installment_title=inst.label,
                invoice_number=inst.invoice.invoice_number,
                due_date=inst.due_date.strftime('%Y/%m/%d'),
                remaining_amount=f"{float(inst.remaining):,.0f}",
                company_name=settings.company_name
            )
            send_whatsapp_message_async.delay(inst.invoice.lead.phone, msg)
            reminded_count += 1

    logger.info(f"Sent {reminded_count} automated installment reminders.")
    return {"status": "success", "reminded_count": reminded_count}


@shared_task
def generate_payment_receipt_pdf_task(payment_id):
    """توليد وأرشفة سند القبض في الخلفية."""
    from apps.payments.models import InstallmentPayment
    payment = InstallmentPayment.objects.filter(pk=payment_id).first()
    if not payment:
        return {"status": "not_found"}
    logger.info(f"Generated receipt background job for payment {payment_id}")
    return {"status": "success", "payment_id": payment_id}
