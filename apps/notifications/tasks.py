"""
Notifications Celery Tasks — Cleanup and Broadcasts.
"""
import logging
from celery import shared_task
from django.utils import timezone
from datetime import timedelta

logger = logging.getLogger(__name__)


@shared_task
def cleanup_old_notifications_task():
    """
    أرشفة وحذف الإشعارات المقروءة القديمة لمنع تضخم قاعدة البيانات.
    """
    from apps.settings_app.models import SystemSettings
    from apps.notifications.models import Notification

    settings = SystemSettings.get_settings()
    if not settings.auto_notification_cleanup_enabled:
        logger.info("Notification cleanup task is disabled.")
        return {"status": "disabled", "deleted_count": 0}

    days = settings.notification_cleanup_days or 60
    cutoff_date = timezone.now() - timedelta(days=days)

    deleted_count, _ = Notification.objects.filter(
        is_read=True,
        created_at__lt=cutoff_date
    ).delete()

    logger.info(f"Notification cleanup finished: {deleted_count} old notifications deleted.")
    return {"status": "success", "deleted_count": deleted_count}


@shared_task
def broadcast_notification_task(title, message, user_ids=None, role_names=None):
    """إرسال إشعار جماعي للمستخدمين في الخلفية."""
    from apps.notifications.services import create_notification
    from apps.accounts.models import UserProfile
    from django.contrib.auth.models import User

    users = []
    if user_ids:
        users = list(User.objects.filter(pk__in=user_ids))
    elif role_names:
        users = [p.user for p in UserProfile.objects.filter(is_active=True, role__name__in=role_names).select_related('user')]
    else:
        users = list(User.objects.filter(is_active=True))

    sent_count = 0
    for u in users:
        create_notification(user=u, title=title, message=message, notification_type="info")
        sent_count += 1

    return {"status": "success", "sent_count": sent_count}
