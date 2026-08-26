"""
Leads Celery Tasks — Background & Scheduled processing.
"""
import logging
from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from django.db.models import Max, Q

logger = logging.getLogger(__name__)


@shared_task
def check_stale_leads_task(days_threshold=None):
    """
    فحص وتنبيه العملاء الراكدين (الذين لم تتم معهم متابعة منذ فترة).
    يتم إرسال إشعار داخلي لمسؤول المبيعات ولمدير المبيعات.
    """
    from apps.settings_app.models import SystemSettings
    from apps.leads.models import Lead
    from apps.notifications.services import create_notification

    settings = SystemSettings.get_settings()
    if not settings.auto_stale_lead_alert_enabled:
        logger.info("Stale leads automated check is disabled in SystemSettings.")
        return {"status": "disabled", "stale_count": 0}

    days = days_threshold or settings.stale_lead_days or 5
    cutoff_date = timezone.now() - timedelta(days=days)

    open_leads = Lead.objects.filter(
        is_active=True,
        current_stage__is_won=False,
        current_stage__is_lost=False,
    ).annotate(
        last_activity_date=Max('activities__scheduled_at')
    ).filter(
        Q(last_activity_date__lt=cutoff_date) |
        (Q(last_activity_date__isnull=True) & Q(created_at__lt=cutoff_date))
    ).select_related('assigned_to', 'current_stage')

    stale_count = open_leads.count()
    notified_agents = set()

    for lead in open_leads[:50]:  # batch alerts
        if lead.assigned_to and lead.assigned_to_id not in notified_agents:
            create_notification(
                user=lead.assigned_to,
                title="تنبيه: عملاء بحاجة لمتابعة عاجلة",
                message=f"لديك عملاء لم يتم اتخاذ أي نشاط معهم منذ أكثر من {days} أيام (مثل: {lead.full_name}).",
                notification_type="lead_assigned",
                link_url=f"/leads/?stale=1"
            )
            notified_agents.add(lead.assigned_to_id)

    logger.info(f"Checked stale leads: {stale_count} leads identified, {len(notified_agents)} agents alerted.")
    return {"status": "success", "stale_count": stale_count, "agents_notified": len(notified_agents)}


@shared_task
def auto_assign_leads_round_robin_task():
    """توزيع العملاء غير المعينين بنظام التوزيع التدويري العادل."""
    from apps.settings_app.models import SystemSettings
    from apps.leads.distribution import distribute_unassigned_leads

    settings = SystemSettings.get_settings()
    if not settings.auto_distribute_leads:
        return {"status": "disabled"}

    count = distribute_unassigned_leads(strategy=settings.distribution_strategy)
    return {"status": "success", "distributed_count": count}


@shared_task
def bulk_import_leads_task(leads_data, created_by_user_id=None):
    """معالجة استيراد دفعات كبيرة من العملاء في الخلفية."""
    from apps.leads.models import Lead, LeadSource
    from apps.pipeline.models import Stage
    from django.contrib.auth.models import User

    created_by = User.objects.filter(pk=created_by_user_id).first() if created_by_user_id else None
    default_stage = Stage.objects.filter(is_default=True).first() or Stage.objects.order_by('order').first()
    default_source = LeadSource.objects.first()

    created_count = 0
    for row in leads_data:
        phone = str(row.get('phone', '')).strip()
        if not phone or Lead.objects.filter(phone=phone).exists():
            continue

        Lead.objects.create(
            full_name=row.get('full_name', 'عميل جديد'),
            phone=phone,
            email=row.get('email', ''),
            current_stage=default_stage,
            source=default_source,
            created_by=created_by,
            notes=row.get('notes', '')
        )
        created_count += 1

    return {"status": "success", "created_count": created_count}
