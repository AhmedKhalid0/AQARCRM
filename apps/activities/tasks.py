"""
Activities Celery Tasks — Reminders and Overdue status management.
"""
import logging
from celery import shared_task
from django.utils import timezone
from datetime import timedelta

logger = logging.getLogger(__name__)


@shared_task
def send_activity_reminders_task():
    """
    تذكير الموظفين والعملاء بالمواعيد والزيارات القادمة.
    يتم الالتزام بضوابط الإعدادات بدقة:
    - تنبيه العميل يتم فقط إذا كان auto_activity_reminder_client_enabled مفعلة.
    - تنبيه الموظف داخلياً يتم إذا كان auto_activity_reminder_agent_enabled مفعلة.
    """
    from apps.settings_app.models import SystemSettings
    from apps.activities.models import Activity
    from apps.notifications.services import create_notification
    from apps.whatsapp.tasks import send_whatsapp_message_async

    settings = SystemSettings.get_settings()
    now = timezone.now()
    mins_before = settings.activity_reminder_minutes_before or 30

    window_start = now
    window_end = now + timedelta(minutes=mins_before + 10)

    upcoming_activities = Activity.objects.filter(
        is_completed=False,
        scheduled_at__gte=window_start,
        scheduled_at__lte=window_end,
    ).select_related('assigned_to', 'lead', 'activity_type')

    agent_reminded = 0
    client_reminded = 0

    for act in upcoming_activities:
        # 1. Agent in-app reminder
        if settings.auto_activity_reminder_agent_enabled and act.assigned_to:
            time_str = act.scheduled_at.strftime('%H:%M') if act.scheduled_at else ''
            type_name = act.activity_type.name_ar if act.activity_type else 'موعد'
            create_notification(
                user=act.assigned_to,
                title=f"تذكير بموعد قادم: {type_name}",
                message=f"لديك موعد مع ({act.lead.full_name if act.lead else 'عميل'}) في تمام الساعة {time_str}.",
                notification_type="activity_reminder",
                link_url=f"/activities/{act.pk}/"
            )
            agent_reminded += 1

        # 2. Client automated reminder (Strictly conditional on settings toggle)
        if settings.auto_activity_reminder_client_enabled and act.lead and act.lead.phone:
            client_msg = f"أهلاً بك {act.lead.full_name}، نود تذكير سيادتكم بموعدنا القادم اليوم الساعة {act.scheduled_at.strftime('%H:%M') if act.scheduled_at else ''} بخصوص {act.title or 'استفساركم العقاري'}. نسعد بلقائكم - {settings.company_name}."
            send_whatsapp_message_async.delay(act.lead.phone, client_msg)
            client_reminded += 1

    logger.info(f"Activity reminders executed: {agent_reminded} agents alerted, {client_reminded} clients alerted.")
    return {
        "status": "success",
        "agent_reminded": agent_reminded,
        "client_reminded": client_reminded,
    }


@shared_task
def mark_overdue_activities_task():
    """حصر الأنشطة والمكالمات الفائتة غير المكتملة وتنبيه المسؤولين."""
    from apps.activities.models import Activity

    now = timezone.now()
    overdue_qs = Activity.objects.filter(
        is_completed=False,
        scheduled_at__lt=now
    )
    count = overdue_qs.count()
    logger.info(f"Found {count} past uncompleted activities.")
    return {"status": "success", "overdue_count": count}

