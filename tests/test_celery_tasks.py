"""
Unit and Integration Tests for Celery Background Tasks & Celery Beat in AQAR CRM.
"""
import pytest
from django.utils import timezone
from datetime import timedelta
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.pipeline.models import Stage
from apps.leads.models import Lead, LeadSource
from apps.activities.models import Activity
from apps.payments.models import Invoice, Installment
from apps.cheques.models import Cheque
from apps.notifications.models import Notification
from apps.settings_app.models import SystemSettings
from apps.settings_app.automation_services import (
    sync_periodic_tasks_with_settings,
    get_all_periodic_tasks_status,
    TASK_REGISTRY
)

# Tasks
from apps.leads.tasks import check_stale_leads_task, auto_assign_leads_round_robin_task
from apps.activities.tasks import send_activity_reminders_task, mark_overdue_activities_task
from apps.payments.tasks import check_overdue_installments_task, send_upcoming_installment_reminders_task
from apps.cheques.tasks import check_maturing_cheques_task
from apps.notifications.tasks import cleanup_old_notifications_task, broadcast_notification_task


@pytest.fixture
def admin_user(db):
    user = User.objects.create_user(username='admin_task_user', password='password123')
    role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير النظام'})
    UserProfile.objects.create(user=user, role=role)
    return user


@pytest.fixture
def sales_agent(db):
    user = User.objects.create_user(username='agent_task_user', password='password123')
    role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})
    UserProfile.objects.create(user=user, role=role)
    return user


@pytest.mark.django_db
class TestCeleryTasks:
    """Test background task execution and governance."""

    def test_sync_periodic_tasks_with_celery_beat(self):
        """Test syncing system settings with django-celery-beat database models."""
        count = sync_periodic_tasks_with_settings()
        assert count == len(TASK_REGISTRY)

        tasks_status = get_all_periodic_tasks_status()
        assert len(tasks_status) == len(TASK_REGISTRY)
        for t in tasks_status:
            assert 'key' in t
            assert 'title' in t
            assert 'enabled' in t

    def test_check_stale_leads_task_enabled_and_disabled(self, sales_agent):
        """Test check_stale_leads_task respects the enabled/disabled switch."""
        settings = SystemSettings.get_settings()
        settings.auto_stale_lead_alert_enabled = True
        settings.stale_lead_days = 5
        settings.save()

        stage = Stage.objects.create(name='New', name_ar='جديد', order=1, is_won=False, is_lost=False)
        source = LeadSource.objects.create(name='Website', name_ar='الموقع')

        # Create a lead with created_at in the past
        lead = Lead.objects.create(
            full_name='عميل قديم',
            phone='01012345678',
            current_stage=stage,
            source=source,
            assigned_to=sales_agent,
            is_active=True
        )
        # Hack created_at to 10 days ago
        Lead.objects.filter(pk=lead.pk).update(created_at=timezone.now() - timedelta(days=10))

        # Run task
        res = check_stale_leads_task()
        assert res['status'] == 'success'
        assert res['stale_count'] >= 1
        assert res['agents_notified'] >= 1

        # Test disabled
        settings.auto_stale_lead_alert_enabled = False
        settings.save()
        res_disabled = check_stale_leads_task()
        assert res_disabled['status'] == 'disabled'

    def test_check_overdue_installments_task(self, admin_user):
        """Test overdue installments are marked overdue when enabled."""
        from apps.projects.models import Project, Unit, UnitType, UnitStatus
        settings = SystemSettings.get_settings()
        settings.auto_overdue_installment_enabled = True
        settings.save()

        stage = Stage.objects.create(name='Won', name_ar='مغلق ناجح', order=2, is_won=True)
        source = LeadSource.objects.create(name='Referral', name_ar='ترشيح')
        lead = Lead.objects.create(full_name='مشتري متعاقد', phone='01198765432', current_stage=stage, source=source)

        proj = Project.objects.create(name='مشروع الروابي')
        utype, _ = UnitType.objects.get_or_create(name='Apartment', defaults={'name_ar': 'شقة'})
        ustatus, _ = UnitStatus.objects.get_or_create(name='Sold', defaults={'name_ar': 'مباع'})
        unit = Unit.objects.create(project=proj, unit_number='A-101', area=150, price=500000, unit_type=utype, status=ustatus)

        invoice = Invoice.objects.create(
            lead=lead,
            unit=unit,
            unit_price=500000,
            invoice_number='INV-TEST-CELERY',
            total_amount=500000,
            status='active'
        )

        past_due = timezone.now().date() - timedelta(days=15)
        inst = Installment.objects.create(
            invoice=invoice,
            installment_number=1,
            label='قسط سابق',
            amount=50000,
            due_date=past_due,
            status='pending'
        )

        res = check_overdue_installments_task()
        assert res['status'] == 'success'
        assert res['updated_count'] >= 1

        inst.refresh_from_db()
        assert inst.status == 'overdue'

    def test_send_activity_reminders_task_client_policy(self, sales_agent):
        """Test activity reminders only alert client if client toggle is True."""
        from apps.activities.models import ActivityType
        settings = SystemSettings.get_settings()
        settings.auto_activity_reminder_agent_enabled = True
        settings.auto_activity_reminder_client_enabled = False  # Disabled by default
        settings.activity_reminder_minutes_before = 30
        settings.save()

        stage = Stage.objects.create(name='Contacted', name_ar='تم التواصل', order=1)
        lead = Lead.objects.create(full_name='عميل معاينة', phone='01234567890', current_stage=stage)

        act_type, _ = ActivityType.objects.get_or_create(name='meeting', defaults={'name_ar': 'اجتماع'})

        now = timezone.now()
        act = Activity.objects.create(
            lead=lead,
            assigned_to=sales_agent,
            activity_type=act_type,
            title='معاينة موقع المشروع',
            scheduled_at=now + timedelta(minutes=20),
            is_completed=False
        )

        res = send_activity_reminders_task()
        assert res['status'] == 'success'
        assert res['agent_reminded'] >= 1
        assert res['client_reminded'] == 0  # Client message remained disabled!

    def test_cleanup_old_notifications_task(self, admin_user):
        """Test notification cleanup deletes read notifications older than threshold."""
        settings = SystemSettings.get_settings()
        settings.auto_notification_cleanup_enabled = True
        settings.notification_cleanup_days = 30
        settings.save()

        # Create old read notification
        old_notif = Notification.objects.create(
            user=admin_user,
            title='إشعار قديم',
            message='محتوى قديم',
            is_read=True
        )
        Notification.objects.filter(pk=old_notif.pk).update(created_at=timezone.now() - timedelta(days=45))

        # Create recent notification
        recent_notif = Notification.objects.create(
            user=admin_user,
            title='إشعار جديد',
            message='محتوى جديد',
            is_read=True
        )

        res = cleanup_old_notifications_task()
        assert res['status'] == 'success'
        assert res['deleted_count'] >= 1

        assert not Notification.objects.filter(pk=old_notif.pk).exists()
        assert Notification.objects.filter(pk=recent_notif.pk).exists()
