"""
Automation Services — Sync SystemSettings with django-celery-beat Database PeriodicTasks.
"""
import logging
from django_celery_beat.models import PeriodicTask, CrontabSchedule, IntervalSchedule
from apps.settings_app.models import SystemSettings

logger = logging.getLogger(__name__)


# Registry of known AQAR CRM Periodic Tasks
TASK_REGISTRY = {
    'stale_leads': {
        'name': 'فحص وتنبيه العملاء الراكدين (Stale Leads)',
        'task': 'apps.leads.tasks.check_stale_leads_task',
        'desc': 'يفحص العملاء غير المتابعين ويرسل تنبيهات للبائع والمدير',
        'default_type': 'crontab',
        'default_hour': 8,
        'default_minute': 0,
        'setting_key': 'auto_stale_lead_alert_enabled',
    },
    'overdue_installments': {
        'name': 'تحديث الأقساط المتأخرة آلياً (Overdue Installments)',
        'task': 'apps.payments.tasks.check_overdue_installments_task',
        'desc': 'يحول الأقساط المستحقة الفائتة إلى متأخرة وينبه الإدارة المالية',
        'default_type': 'crontab',
        'default_hour': 0,
        'default_minute': 5,
        'setting_key': 'auto_overdue_installment_enabled',
    },
    'installment_reminders': {
        'name': 'تذكير العملاء بالأقساط القادمة المستحقة',
        'task': 'apps.payments.tasks.send_upcoming_installment_reminders_task',
        'desc': 'يرسل رسائل واتساب للعملاء بقرب موعد استحقاق القسط',
        'default_type': 'crontab',
        'default_hour': 9,
        'default_minute': 0,
        'setting_key': 'auto_installment_reminder_client_enabled',
    },
    'activity_reminders': {
        'name': 'تذكير بمواعيد وزيارات العملاء القادمة',
        'task': 'apps.activities.tasks.send_activity_reminders_task',
        'desc': 'يرسل تنبيهات مسبقة بالموعد للموظف و/أو العميل',
        'default_type': 'interval',
        'every': 15,
        'period': IntervalSchedule.MINUTES,
        'setting_key': 'auto_activity_reminder_agent_enabled',
    },
    'maturing_cheques': {
        'name': 'تنبيه الشيكات المقتربة من تاريخ الاستحقاق',
        'task': 'apps.cheques.tasks.check_maturing_cheques_task',
        'desc': 'ينبه الخزينة والمحاسبين بالشيكات المطلوب صرفها أو إيداعها',
        'default_type': 'crontab',
        'default_hour': 8,
        'default_minute': 30,
        'setting_key': 'auto_cheque_maturity_alert_enabled',
    },
    'client_request_matching': {
        'name': 'مطابقة طلبات العملاء مع المخزون العقاري',
        'task': 'apps.client_requests.tasks.match_client_requests_with_units_task',
        'desc': 'يطابق طلبات الشراء مع الوحدات المتاحة الجديدة فورياً',
        'default_type': 'crontab',
        'default_hour': 10,
        'default_minute': 0,
        'setting_key': 'auto_match_client_requests_enabled',
    },
    'notifications_cleanup': {
        'name': 'تنظيف وأرشفة الإشعارات القديمة المقروءة',
        'task': 'apps.notifications.tasks.cleanup_old_notifications_task',
        'desc': 'يحذف الإشعارات المقروءة القديمة أسبوعياً لمنع تضخم البيانات',
        'default_type': 'crontab',
        'default_hour': 2,
        'default_minute': 0,
        'day_of_week': '0',
        'setting_key': 'auto_notification_cleanup_enabled',
    },
    'overdue_activities': {
        'name': 'تحديث الأنشطة الفائتة إلى متأخرة',
        'task': 'apps.activities.tasks.mark_overdue_activities_task',
        'desc': 'يحصر الأنشطة والمكالمات الفائتة غير المكتملة',
        'default_type': 'crontab',
        'default_hour': 23,
        'default_minute': 55,
        'setting_key': None,
    },
    'monthly_ai_quota_reset': {
        'name': 'تصفير كوتا توكنز الذكاء الاصطناعي الشهرية',
        'task': 'apps.settings_app.tasks.reset_monthly_ai_token_quota_task',
        'desc': 'تصفير عداد استهلاك التوكنز في بداية كل شهر ميلادي',
        'default_type': 'crontab',
        'default_hour': 0,
        'default_minute': 1,
        'day_of_month': '1',
        'setting_key': 'ai_assistant_enabled',
    }
}


def sync_periodic_tasks_with_settings(settings=None):
    """مزامنة إعدادات النظام مع جداول Celery Beat في قاعدة البيانات."""
    if settings is None:
        settings = SystemSettings.get_settings()

    created_or_updated = 0

    for key, info in TASK_REGISTRY.items():
        is_enabled = True
        if info['setting_key']:
            is_enabled = getattr(settings, info['setting_key'], True)

        # Create schedule
        if info['default_type'] == 'crontab':
            day_of_week = info.get('day_of_week', '*')
            schedule, _ = CrontabSchedule.objects.get_or_create(
                minute=str(info['default_minute']),
                hour=str(info['default_hour']),
                day_of_week=day_of_week,
                day_of_month='*',
                month_of_year='*'
            )
            interval = None
        else:
            schedule = None
            interval, _ = IntervalSchedule.objects.get_or_create(
                every=info['every'],
                period=info['period']
            )

        task_obj, created = PeriodicTask.objects.update_or_create(
            name=f"AQAR_{key}",
            defaults={
                'task': info['task'],
                'crontab': schedule,
                'interval': interval,
                'enabled': is_enabled,
                'description': info['desc'],
            }
        )
        created_or_updated += 1

    logger.info(f"Synced {created_or_updated} periodic tasks with Celery Beat database.")
    return created_or_updated


def get_all_periodic_tasks_status():
    """استرجاع موقف وحالة كافة المهام المجدولة للعرض في شاشة الإعدادات."""
    sync_periodic_tasks_with_settings()
    settings = SystemSettings.get_settings()

    tasks_status = []
    for key, info in TASK_REGISTRY.items():
        task_name = f"AQAR_{key}"
        pt = PeriodicTask.objects.filter(name=task_name).first()

        is_enabled = pt.enabled if pt else False
        if info['setting_key']:
            is_enabled = getattr(settings, info['setting_key'], is_enabled)

        schedule_str = "يومياً"
        if pt and pt.crontab:
            schedule_str = f"يومياً في الساعة {int(pt.crontab.hour):02d}:{int(pt.crontab.minute):02d}"
            if pt.crontab.day_of_week != '*':
                schedule_str = f"أسبوعياً (الأحد) {int(pt.crontab.hour):02d}:{int(pt.crontab.minute):02d}"
        elif pt and pt.interval:
            schedule_str = f"كل {pt.interval.every} {pt.interval.period}"

        last_run = pt.last_run_at if pt else None

        tasks_status.append({
            'key': key,
            'title': info['name'],
            'task_path': info['task'],
            'description': info['desc'],
            'enabled': is_enabled,
            'schedule_display': schedule_str,
            'last_run_at': last_run,
            'total_run_count': pt.total_run_count if pt else 0,
            'setting_key': info['setting_key'],
        })

    return tasks_status
