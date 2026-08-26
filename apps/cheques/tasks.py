"""
Cheques Celery Tasks — Maturing cheques alerts and reminders.
"""
import logging
from celery import shared_task
from django.utils import timezone
from datetime import timedelta

logger = logging.getLogger(__name__)


@shared_task
def check_maturing_cheques_task():
    """
    فحص الشيكات المستحقة للصرف أو الإيداع قريباً وتنبيه الخزينة والمحاسبين.
    """
    from apps.settings_app.models import SystemSettings
    from apps.cheques.models import Cheque
    from apps.notifications.services import create_notification
    from apps.accounts.models import UserProfile

    settings = SystemSettings.get_settings()
    if not settings.auto_cheque_maturity_alert_enabled:
        logger.info("Cheque maturity alerts are disabled.")
        return {"status": "disabled", "alert_count": 0}

    today = timezone.now().date()
    days_ahead = settings.cheque_alert_days_before or 3
    target_date = today + timedelta(days=days_ahead)

    maturing_cheques = Cheque.objects.filter(
        status__in=['in_safe', 'in_portfolio'],
        due_date__gte=today,
        due_date__lte=target_date
    ).select_related('lead', 'portfolio')

    count = maturing_cheques.count()
    if count > 0:
        accountants = UserProfile.objects.filter(
            is_active=True,
            role__name__in=['admin', 'sales_manager', 'accountant']
        ).select_related('user')

        for prof in accountants:
            create_notification(
                user=prof.user,
                title="تنبيه شيكات: شيكات تقترب من موعد الاستحقاق",
                message=f"يوجد {count} شيك بالخزينة/الحافظة يستحق الصرف خلال الـ {days_ahead} أيام القادمة.",
                notification_type="info",
                link_url="/cheques/list/"
            )

    logger.info(f"Maturing cheques check finished: {count} cheques alerted.")
    return {"status": "success", "alert_count": count}
