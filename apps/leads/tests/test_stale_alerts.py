import pytest
from datetime import timedelta
from django.utils import timezone
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.leads.models import Lead
from apps.activities.models import Activity, ActivityType
from apps.pipeline.models import Stage
from apps.settings_app.models import SystemSettings
from apps.leads.services import get_stale_leads_queryset


@pytest.fixture
def sales_agent(db):
    role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})
    user, _ = User.objects.get_or_create(username='agent_stale', defaults={'first_name': 'بائع متابعة', 'is_active': True})
    UserProfile.objects.update_or_create(user=user, defaults={'role': role})
    return user


@pytest.fixture
def activity_type(db):
    act_t, _ = ActivityType.objects.get_or_create(name='Call', defaults={'name_ar': 'مكالمة هاتفية'})
    return act_t


@pytest.mark.django_db
class TestStaleLeadsAlerts:
    """Comprehensive tests for stale/inactive leads detection, filters, and dashboard alerts."""

    def test_lead_without_activities_older_than_cutoff_is_stale(self, admin_user):
        settings = SystemSettings.get_settings()
        settings.stale_lead_days = 5
        settings.save()

        stage = Stage.objects.create(name='New', name_ar='جديد', order=1, is_active=True)
        now = timezone.now()

        # Lead created 8 days ago
        old_lead = Lead.objects.create(
            full_name='عميل قديم مهمل',
            phone='01011111111',
            current_stage=stage,
            created_by=admin_user,
        )
        Lead.objects.filter(pk=old_lead.pk).update(created_at=now - timedelta(days=8))
        old_lead.refresh_from_db()

        # Lead created 2 days ago
        fresh_lead = Lead.objects.create(
            full_name='عميل جديد نشط',
            phone='01022222222',
            current_stage=stage,
            created_by=admin_user,
        )

        stale_qs = get_stale_leads_queryset(Lead.objects.all(), days=5)
        assert stale_qs.count() == 1
        assert stale_qs.first() == old_lead

    def test_lead_with_recent_activity_is_not_stale(self, admin_user, activity_type):
        stage = Stage.objects.create(name='Contacted', name_ar='تم التواصل', order=2, is_active=True)
        now = timezone.now()

        lead = Lead.objects.create(
            full_name='عميل تمت متابعته',
            phone='01033333333',
            current_stage=stage,
            created_by=admin_user,
        )
        Lead.objects.filter(pk=lead.pk).update(created_at=now - timedelta(days=12))

        # Recent activity scheduled today
        Activity.objects.create(
            lead=lead,
            activity_type=activity_type,
            title='مكالمة متابعة حديثة',
            scheduled_at=now,
            assigned_to=admin_user,
            created_by=admin_user,
        )

        stale_qs = get_stale_leads_queryset(Lead.objects.all(), days=5)
        assert not stale_qs.filter(pk=lead.pk).exists()

    def test_lead_with_old_activity_is_stale(self, admin_user, activity_type):
        stage = Stage.objects.create(name='Meeting', name_ar='مقابلة', order=3, is_active=True)
        now = timezone.now()

        lead = Lead.objects.create(
            full_name='عميل توقفت متابعته',
            phone='01044444444',
            current_stage=stage,
            created_by=admin_user,
        )
        Lead.objects.filter(pk=lead.pk).update(created_at=now - timedelta(days=20))

        # Old activity 10 days ago
        act = Activity.objects.create(
            lead=lead,
            activity_type=activity_type,
            title='مكالمة قديمة',
            scheduled_at=now - timedelta(days=10),
            assigned_to=admin_user,
            created_by=admin_user,
        )

        stale_qs = get_stale_leads_queryset(Lead.objects.all(), days=5)
        assert stale_qs.filter(pk=lead.pk).exists()

    def test_won_and_lost_leads_are_never_stale(self, admin_user):
        won_stage = Stage.objects.create(name='Won', name_ar='تم التعاقد', is_won=True, order=10, is_active=True)
        lost_stage = Stage.objects.create(name='Lost', name_ar='خسارة', is_lost=True, order=11, is_active=True)
        now = timezone.now()

        won_lead = Lead.objects.create(
            full_name='عميل تم التعاقد معه',
            phone='01055555555',
            current_stage=won_stage,
            created_by=admin_user,
        )
        Lead.objects.filter(pk=won_lead.pk).update(created_at=now - timedelta(days=30))

        lost_lead = Lead.objects.create(
            full_name='عميل غير مهتم',
            phone='01066666666',
            current_stage=lost_stage,
            created_by=admin_user,
        )
        Lead.objects.filter(pk=lost_lead.pk).update(created_at=now - timedelta(days=30))

        stale_qs = get_stale_leads_queryset(Lead.objects.all(), days=5)
        assert not stale_qs.filter(pk__in=[won_lead.pk, lost_lead.pk]).exists()

    def test_lead_list_stale_filter_view(self, auth_client, admin_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1, is_active=True)
        now = timezone.now()

        old_lead = Lead.objects.create(
            full_name='عميل بحاجة لتدخل',
            phone='01077777777',
            current_stage=stage,
            created_by=admin_user,
        )
        Lead.objects.filter(pk=old_lead.pk).update(created_at=now - timedelta(days=9))

        fresh_lead = Lead.objects.create(
            full_name='عميل جديد',
            phone='01088888888',
            current_stage=stage,
            created_by=admin_user,
        )

        response = auth_client.get(reverse('lead_list'), {'filter': 'stale'})
        assert response.status_code == 200
        assert response.context['is_stale_filter'] is True
        assert response.context['stale_count'] >= 1
        leads_in_page = list(response.context['leads'])
        assert old_lead in leads_in_page
        assert fresh_lead not in leads_in_page

    def test_dashboard_stale_alert_context(self, auth_client, admin_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1, is_active=True)
        now = timezone.now()

        stale_lead = Lead.objects.create(
            full_name='عميل داشبورد مهمل',
            phone='01099999991',
            current_stage=stage,
            created_by=admin_user,
        )
        Lead.objects.filter(pk=stale_lead.pk).update(created_at=now - timedelta(days=10))

        response = auth_client.get(reverse('dashboard'))
        assert response.status_code == 200
        assert response.context['stale_leads_count'] >= 1
        assert response.context['stale_alert_enabled'] is True
        assert response.context['stale_days'] == 5
