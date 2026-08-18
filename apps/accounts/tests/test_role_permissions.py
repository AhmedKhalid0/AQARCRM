import pytest
from decimal import Decimal
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.leads.models import Lead
from apps.leads.views import _get_lead_queryset
from apps.activities.models import Activity, ActivityType
from apps.activities.views import _get_activity_queryset
from apps.client_requests.models import ClientRequest, RequestStatus
from apps.client_requests.views import _get_request_queryset
from apps.payments.models import Invoice
from apps.payments.views import _get_invoice_queryset
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus


@pytest.fixture
def test_roles(db):
    admin_role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير النظام', 'permissions': {'full_access': True}})
    manager_role, _ = Role.objects.get_or_create(name='sales_manager', defaults={'name_ar': 'مدير مبيعات'})
    agent_role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})
    return {
        'admin': admin_role,
        'manager': manager_role,
        'agent': agent_role,
    }


@pytest.fixture
def sales_agent_1(db, test_roles):
    u = User.objects.create_user(username='agent1', password='pass123', first_name='أحمد', last_name='البائع 1')
    UserProfile.objects.create(user=u, role=test_roles['agent'])
    return u


@pytest.fixture
def sales_agent_2(db, test_roles):
    u = User.objects.create_user(username='agent2', password='pass123', first_name='محمود', last_name='البائع 2')
    UserProfile.objects.create(user=u, role=test_roles['agent'])
    return u


@pytest.fixture
def sales_manager_user(db, test_roles):
    u = User.objects.create_user(username='manager1', password='pass123', first_name='خالد', last_name='مدير المبيعات')
    UserProfile.objects.create(user=u, role=test_roles['manager'])
    return u


@pytest.mark.django_db
class TestRolePermissionsAndScoping:
    """Rigorous verification of data isolation and role boundaries."""

    def test_lead_scoping_for_sales_agents_and_manager(self, sales_agent_1, sales_agent_2, sales_manager_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)

        # L1: Assigned to agent1
        l1 = Lead.objects.create(full_name='عميل 1 (لأحمد)', phone='01011111111', assigned_to=sales_agent_1, current_stage=stage, created_by=sales_manager_user)
        # L2: Created by agent1, not yet assigned
        l2 = Lead.objects.create(full_name='عميل 2 (أنشأه أحمد)', phone='01022222222', assigned_to=None, current_stage=stage, created_by=sales_agent_1)
        # L3: Assigned to agent2
        l3 = Lead.objects.create(full_name='عميل 3 (لمحمود)', phone='01033333333', assigned_to=sales_agent_2, current_stage=stage, created_by=sales_manager_user)

        # Agent 1 sees L1 and L2, but NOT L3
        agent1_leads = list(_get_lead_queryset(sales_agent_1))
        assert l1 in agent1_leads
        assert l2 in agent1_leads
        assert l3 not in agent1_leads

        # Agent 2 sees L3, but NOT L1 or L2
        agent2_leads = list(_get_lead_queryset(sales_agent_2))
        assert l3 in agent2_leads
        assert l1 not in agent2_leads
        assert l2 not in agent2_leads

        # Manager sees ALL leads
        manager_leads = list(_get_lead_queryset(sales_manager_user))
        assert l1 in manager_leads
        assert l2 in manager_leads
        assert l3 in manager_leads

    def test_lead_detail_view_access_isolation(self, client, sales_agent_1, sales_agent_2, sales_manager_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        l1 = Lead.objects.create(full_name='عميل أحمد', phone='01011111111', assigned_to=sales_agent_1, current_stage=stage, created_by=sales_agent_1)
        l2 = Lead.objects.create(full_name='عميل محمود', phone='01022222222', assigned_to=sales_agent_2, current_stage=stage, created_by=sales_agent_2)

        # Login as Agent 1
        client.force_login(sales_agent_1)

        # Can view own lead
        r1 = client.get(reverse('lead_detail', kwargs={'pk': l1.pk}))
        assert r1.status_code == 200

        # Cannot view Agent 2's lead (404 isolation)
        r2 = client.get(reverse('lead_detail', kwargs={'pk': l2.pk}))
        assert r2.status_code == 404

        # Manager can view both
        client.force_login(sales_manager_user)
        r_mgr1 = client.get(reverse('lead_detail', kwargs={'pk': l1.pk}))
        r_mgr2 = client.get(reverse('lead_detail', kwargs={'pk': l2.pk}))
        assert r_mgr1.status_code == 200
        assert r_mgr2.status_code == 200

    def test_reassignment_permission_boundary(self, client, sales_agent_1, sales_agent_2, sales_manager_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        lead = Lead.objects.create(full_name='عميل للتجربة', phone='01011111111', assigned_to=sales_agent_1, current_stage=stage)

        # Agent cannot reassign lead (403)
        client.force_login(sales_agent_1)
        r_agent = client.post(reverse('assign_lead', kwargs={'pk': lead.pk}), {'agent_id': sales_agent_2.pk})
        assert r_agent.status_code == 403

        # Manager CAN reassign lead
        client.force_login(sales_manager_user)
        r_mgr = client.post(reverse('assign_lead', kwargs={'pk': lead.pk}), {'agent_id': sales_agent_2.pk})
        assert r_mgr.status_code in (200, 302)
        lead.refresh_from_db()
        assert lead.assigned_to == sales_agent_2

    def test_activities_and_requests_scoping(self, sales_agent_1, sales_agent_2, sales_manager_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        l1 = Lead.objects.create(full_name='عميل 1', phone='01011111111', assigned_to=sales_agent_1, current_stage=stage)
        l2 = Lead.objects.create(full_name='عميل 2', phone='01022222222', assigned_to=sales_agent_2, current_stage=stage)

        act_type = ActivityType.objects.create(name='Call', name_ar='مكالمة')
        a1 = Activity.objects.create(lead=l1, activity_type=act_type, title='متابعة 1', assigned_to=sales_agent_1, created_by=sales_agent_1)
        a2 = Activity.objects.create(lead=l2, activity_type=act_type, title='متابعة 2', assigned_to=sales_agent_2, created_by=sales_agent_2)

        req_status = RequestStatus.objects.create(name='new', name_ar='جديد', order=1)
        r1 = ClientRequest.objects.create(lead=l1, status=req_status, created_by=sales_agent_1)
        r2 = ClientRequest.objects.create(lead=l2, status=req_status, created_by=sales_agent_2)

        # Agent 1 activities & requests
        assert a1 in _get_activity_queryset(sales_agent_1)
        assert a2 not in _get_activity_queryset(sales_agent_1)
        assert r1 in _get_request_queryset(sales_agent_1)
        assert r2 not in _get_request_queryset(sales_agent_1)

        # Manager sees all
        assert a1 in _get_activity_queryset(sales_manager_user)
        assert a2 in _get_activity_queryset(sales_manager_user)
        assert r1 in _get_request_queryset(sales_manager_user)
        assert r2 in _get_request_queryset(sales_manager_user)

    def test_dashboard_kpis_isolated_per_agent(self, client, sales_agent_1, sales_agent_2, sales_manager_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        l1 = Lead.objects.create(full_name='عميل 1', phone='01011111111', assigned_to=sales_agent_1, current_stage=stage)
        l2 = Lead.objects.create(full_name='عميل 2', phone='01022222222', assigned_to=sales_agent_2, current_stage=stage)

        project = Project.objects.create(name='مشروع النرجس', location='التجمع')
        ut = UnitType.objects.create(name='Villa', name_ar='فيلا')
        us = UnitStatus.objects.create(name='available', name_ar='متاح')
        u1 = Unit.objects.create(project=project, unit_number='V-1', unit_type=ut, status=us, area=300, price=5000000)
        u2 = Unit.objects.create(project=project, unit_number='V-2', unit_type=ut, status=us, area=300, price=8000000)

        # Contract 1: 5M for agent 1
        Invoice.objects.create(invoice_number='CON-A1', lead=l1, unit=u1, unit_price=Decimal('5000000'), total_amount=Decimal('5000000'), paid_amount=Decimal('1000000'), status='active', created_by=sales_agent_1)
        # Contract 2: 8M for agent 2
        Invoice.objects.create(invoice_number='CON-A2', lead=l2, unit=u2, unit_price=Decimal('8000000'), total_amount=Decimal('8000000'), paid_amount=Decimal('2000000'), status='active', created_by=sales_agent_2)

        # Agent 1 Dashboard check
        client.force_login(sales_agent_1)
        res_a1 = client.get(reverse('dashboard'))
        assert res_a1.status_code == 200
        assert res_a1.context['total_leads'] == 1
        assert res_a1.context['sales_volume'] == Decimal('5000000')
        assert res_a1.context['collected_amount'] == Decimal('1000000')

        # Manager Dashboard check (aggregates both)
        client.force_login(sales_manager_user)
        res_mgr = client.get(reverse('dashboard'))
        assert res_mgr.status_code == 200
        assert res_mgr.context['total_leads'] == 2
        assert res_mgr.context['sales_volume'] == Decimal('13000000')
        assert res_mgr.context['collected_amount'] == Decimal('3000000')

    def test_reports_and_settings_access_controls(self, client, sales_agent_1, sales_manager_user, test_roles):
        admin_u = User.objects.create_user(username='admin_boss', password='password', first_name='أدمن')
        UserProfile.objects.create(user=admin_u, role=test_roles['admin'])

        # Sales Agent accessing Reports -> unauthorized page rendered
        client.force_login(sales_agent_1)
        r_rep = client.get(reverse('reports_dashboard'))
        assert r_rep.status_code == 200
        assert 'غير مصرح' in r_rep.content.decode('utf-8') or 'unauthorized' in r_rep.content.decode('utf-8') or 'ليس لديك صلاحية' in r_rep.content.decode('utf-8')

        # Sales Agent accessing Settings -> 403 Forbidden
        r_set = client.get(reverse('settings_dashboard'))
        assert r_set.status_code in (403, 302)

        # Manager accessing Reports -> Allowed (200)
        client.force_login(sales_manager_user)
        r_mgr_rep = client.get(reverse('reports_dashboard'))
        assert r_mgr_rep.status_code == 200
        assert 'لوحة التقارير' in r_mgr_rep.content.decode('utf-8') or 'إحصائيات' in r_mgr_rep.content.decode('utf-8')

        # Admin accessing Settings -> Allowed (200)
        client.force_login(admin_u)
        r_adm_set = client.get(reverse('settings_dashboard'))
        assert r_adm_set.status_code == 200
