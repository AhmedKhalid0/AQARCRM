import pytest
from django.urls import reverse
from django.contrib.auth.models import User
from apps.notifications.models import Notification
from apps.leads.models import Lead
from apps.activities.models import Activity, ActivityType
from apps.pipeline.models import Stage, LeadStageHistory
from apps.payments.models import Invoice
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.client_requests.models import ClientRequest, RequestStatus
from decimal import Decimal


@pytest.mark.django_db
class TestNotificationsSystem:
    """Comprehensive test suite for notifications, signals, views, and context processor."""

    def test_notification_model_creation(self, admin_user):
        notif = Notification.objects.create(
            user=admin_user,
            notification_type='system',
            title='تنبيه نظام',
            message='رسالة تجريبية',
            url='/test/'
        )
        assert notif.pk is not None
        assert not notif.is_read
        assert str(notif) == f'{notif.title} → {admin_user}'

    def test_lead_assignment_signal(self, sales_user, admin_user):
        """Creating a lead assigned to sales_user should trigger a notification."""
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        lead = Lead.objects.create(
            full_name='عميل تجريبي',
            phone='01011112222',
            assigned_to=sales_user,
            current_stage=stage,
            created_by=admin_user
        )
        notif = Notification.objects.filter(user=sales_user, notification_type='lead_assigned').first()
        assert notif is not None
        assert 'عميل تجريبي' in notif.message
        assert notif.url == f'/leads/{lead.pk}/'

    def test_lead_reassignment_signal(self, sales_user, admin_user):
        """Reassigning a lead should notify both new and old agents."""
        stage = Stage.objects.create(name='New2', name_ar='جديد', order=1)
        lead = Lead.objects.create(
            full_name='عميل محول',
            phone='01022223333',
            assigned_to=sales_user,
            current_stage=stage,
            created_by=admin_user
        )
        # Reassign to admin_user
        lead.assigned_to = admin_user
        lead.save()

        # Check new agent notification
        notif_new = Notification.objects.filter(user=admin_user, notification_type='lead_reassigned').first()
        assert notif_new is not None
        assert 'عميل محول إليك' in notif_new.title

        # Check old agent notification
        notif_old = Notification.objects.filter(user=sales_user, notification_type='lead_reassigned').first()
        assert notif_old is not None
        assert 'تم نقل عميل' in notif_old.title

    def test_stage_change_signal(self, sales_user, admin_user):
        """Moving a lead stage by another user notifies the assigned agent."""
        s1 = Stage.objects.create(name='S1', name_ar='مرحلة 1', order=1)
        s2 = Stage.objects.create(name='S2', name_ar='مرحلة 2', order=2)
        lead = Lead.objects.create(
            full_name='عميل مرحلة',
            phone='01033334444',
            assigned_to=sales_user,
            current_stage=s1,
            created_by=sales_user
        )
        LeadStageHistory.objects.create(
            lead=lead,
            from_stage=s1,
            to_stage=s2,
            changed_by=admin_user
        )
        notif = Notification.objects.filter(user=sales_user, notification_type='stage_changed').first()
        assert notif is not None
        assert 'مرحلة 2' in notif.message

    def test_activity_assignment_signal(self, sales_user, admin_user):
        """Creating an activity assigned to sales_user by admin notifies sales_user."""
        stage = Stage.objects.create(name='ActStage', name_ar='مرحلة', order=1)
        lead = Lead.objects.create(full_name='عميل نشاط', phone='01099998888', current_stage=stage, created_by=admin_user)
        act_type = ActivityType.objects.create(name='Call', name_ar='مكالمة', icon='bi-telephone')
        Activity.objects.create(
            lead=lead,
            title='مكالمة متابعة مهمة',
            activity_type=act_type,
            scheduled_at='2026-08-20 10:00:00+00:00',
            assigned_to=sales_user,
            created_by=admin_user
        )
        notif = Notification.objects.filter(user=sales_user, notification_type='activity_assigned').first()
        assert notif is not None
        assert 'مكالمة متابعة مهمة' in notif.message

    def test_invoice_creation_signal(self, sales_user, admin_user):
        """Creating a contract notifies the lead's assigned agent."""
        stage = Stage.objects.create(name='Won', name_ar='مباع', order=10, is_won=True)
        lead = Lead.objects.create(
            full_name='عميل عقد',
            phone='01044445555',
            assigned_to=sales_user,
            current_stage=stage,
            created_by=sales_user
        )
        project = Project.objects.create(name='مشروع العقد', location='القاهرة')
        ut = UnitType.objects.create(name='Apt', name_ar='شقة')
        us = UnitStatus.objects.create(name='available', name_ar='متاح')
        unit = Unit.objects.create(project=project, unit_number='C-101', unit_type=ut, status=us, area=120, price=1000000)

        Invoice.objects.create(
            invoice_number='CON-88888',
            lead=lead,
            unit=unit,
            unit_price=Decimal('1000000'),
            total_amount=Decimal('1000000'),
            created_by=admin_user
        )
        notif = Notification.objects.filter(user=sales_user, notification_type='system', title='عقد جديد').first()
        assert notif is not None
        assert 'CON-88888' in notif.message

    def test_notification_list_view_and_filters(self, auth_client, admin_user):
        Notification.objects.create(user=admin_user, notification_type='system', title='N1', message='M1', is_read=False)
        Notification.objects.create(user=admin_user, notification_type='system', title='N2', message='M2', is_read=True)

        # All
        r_all = auth_client.get(reverse('notification_list'))
        assert r_all.status_code == 200
        assert r_all.context['unread_count'] == 1
        assert r_all.context['read_count'] == 1
        assert r_all.context['all_count'] == 2

        # Unread filter
        r_unread = auth_client.get(f"{reverse('notification_list')}?status=unread")
        assert r_unread.status_code == 200
        assert len(r_unread.context['notifications']) == 1

        # Read filter
        r_read = auth_client.get(f"{reverse('notification_list')}?status=read")
        assert r_read.status_code == 200
        assert len(r_read.context['notifications']) == 1

    def test_mark_notification_read_view(self, auth_client, admin_user):
        notif = Notification.objects.create(
            user=admin_user,
            notification_type='system',
            title='تنبيه',
            message='رسالة',
            url='/leads/',
            is_read=False
        )
        response = auth_client.get(reverse('notification_read', kwargs={'pk': notif.pk}))
        assert response.status_code == 302
        assert response.url == '/leads/'

        notif.refresh_from_db()
        assert notif.is_read is True

    def test_mark_all_read_view(self, auth_client, admin_user):
        Notification.objects.create(user=admin_user, notification_type='system', title='N1', message='M1', is_read=False)
        Notification.objects.create(user=admin_user, notification_type='system', title='N2', message='M2', is_read=False)

        response = auth_client.post(reverse('notification_mark_all_read'))
        assert response.status_code == 302

        assert Notification.objects.filter(user=admin_user, is_read=False).count() == 0

    def test_delete_notification_view(self, auth_client, admin_user):
        notif = Notification.objects.create(user=admin_user, notification_type='system', title='N_Del', message='M_Del')
        response = auth_client.post(reverse('notification_delete', kwargs={'pk': notif.pk}))
        assert response.status_code == 302
        assert not Notification.objects.filter(pk=notif.pk).exists()

    def test_clear_read_notifications_view(self, auth_client, admin_user):
        Notification.objects.create(user=admin_user, notification_type='system', title='N_Read', message='M_Read', is_read=True)
        Notification.objects.create(user=admin_user, notification_type='system', title='N_Unread', message='M_Unread', is_read=False)

        response = auth_client.post(reverse('notification_clear_read'))
        assert response.status_code == 302

        assert Notification.objects.filter(user=admin_user, is_read=True).count() == 0
        assert Notification.objects.filter(user=admin_user, is_read=False).count() == 1

    def test_unread_notifications_context_processor(self, auth_client, admin_user):
        Notification.objects.create(user=admin_user, notification_type='system', title='Unread1', message='M1', is_read=False)
        response = auth_client.get(reverse('dashboard'))
        assert response.status_code == 200
        assert response.context['unread_notifications_count'] >= 1
        assert len(response.context['recent_notifications']) >= 1
