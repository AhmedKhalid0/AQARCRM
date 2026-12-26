"""
Comprehensive Security Hardening Tests:
- CRIT-3: Broker Account Takeover / Privilege Escalation & Weak Default Passwords
- CRIT-4: Broker Isolation across all REST APIs & Internal CRM Views, RBAC & BOLA Scoping
- CRIT-6: Client Portal OTP Short-Phone Bypass, Rate Limiting, Brute-Force Lockout & Session Fixation
- Accounts: Open Redirect in login_view, Privilege Escalation in dashboard_view, me_view NameError
- Payments: InvalidOperation handling in InstallmentViewSet.pay
"""
import pytest
from decimal import Decimal
from django.core.cache import cache
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, UserProfile
from apps.brokers.forms import BrokerCompanyForm, BrokerEmployeeForm
from apps.brokers.models import BrokerCompany, BrokerEmployee, BrokerCommission, BrokerUnitHold
from apps.cheques.models import Cheque
from apps.client_portal.models import ClientAccount, ClientOTP
from apps.client_portal.services import ClientAuthService
from apps.client_requests.models import ClientRequest, RequestStatus
from apps.commissions.models import CommissionPlan, DealCommission
from apps.leads.models import Lead, LeadSource
from apps.payments.models import Invoice, Installment, PaymentPlanTemplate, ContractTemplate
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.sms.models import SMSTemplate


@pytest.fixture(autouse=True)
def reset_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def security_env(db):
    """Build complete multi-role CRM + Broker + Financial + Client Portal environment."""
    admin_role, _ = Role.objects.get_or_create(
        name='admin', defaults={'name_ar': 'مدير النظام', 'permissions': {'full_access': True}}
    )
    manager_role, _ = Role.objects.get_or_create(
        name='sales_manager', defaults={'name_ar': 'مدير مبيعات'}
    )
    accountant_role, _ = Role.objects.get_or_create(
        name='accountant', defaults={'name_ar': 'محاسب'}
    )
    agent_role, _ = Role.objects.get_or_create(
        name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'}
    )
    cs_role, _ = Role.objects.get_or_create(
        name='customer_service', defaults={'name_ar': 'خدمة عملاء'}
    )

    admin_user = User.objects.create_superuser(
        username='sec_admin', email='sec_admin@aqarcrm.local', password='AdminPassword123!'
    )
    UserProfile.objects.create(user=admin_user, role=admin_role)

    manager_user = User.objects.create_user(
        username='sec_manager', email='sec_manager@aqarcrm.local', password='ManagerPassword123!'
    )
    UserProfile.objects.create(user=manager_user, role=manager_role)

    accountant_user = User.objects.create_user(
        username='sec_accountant', email='sec_accountant@aqarcrm.local', password='AccountantPassword123!'
    )
    UserProfile.objects.create(user=accountant_user, role=accountant_role)

    agent1 = User.objects.create_user(
        username='sec_agent1', email='sec_agent1@aqarcrm.local', password='AgentPassword123!'
    )
    UserProfile.objects.create(user=agent1, role=agent_role)

    agent2 = User.objects.create_user(
        username='sec_agent2', email='sec_agent2@aqarcrm.local', password='AgentPassword123!'
    )
    UserProfile.objects.create(user=agent2, role=agent_role)

    cs_user = User.objects.create_user(
        username='sec_cs', email='sec_cs@aqarcrm.local', password='CsPassword123!'
    )
    UserProfile.objects.create(user=cs_user, role=cs_role)

    # Projects & Units
    allowed_project = Project.objects.create(name='مشروع مصرح للبروكر', is_active=True)
    restricted_project = Project.objects.create(name='مشروع غير مصرح للبروكر', is_active=True)
    utype = UnitType.objects.create(name='SecApartment', name_ar='شقة')
    avail_status = UnitStatus.objects.create(name='Available', name_ar='متاحة')

    unit_allowed = Unit.objects.create(
        project=allowed_project, unit_number='SEC-A1', unit_type=utype,
        status=avail_status, area=150, price=Decimal('2000000')
    )
    unit_restricted = Unit.objects.create(
        project=restricted_project, unit_number='SEC-R1', unit_type=utype,
        status=avail_status, area=200, price=Decimal('3000000')
    )

    # External Broker Company + Admin & Agent
    broker = BrokerCompany.objects.create(
        name='شركة وساطة خارجية',
        contact_person='وسيط خارجي',
        phone='01077778888',
        can_hold_units=True,
        default_hold_duration_hours=48,
        max_active_holds_per_agent=3,
        created_by=admin_user,
    )
    broker.allowed_projects.add(allowed_project)

    broker_admin_user = User.objects.create_user(
        username='sec_broker_admin', email='badmin@broker.local', password='BrokerPassword123!'
    )
    broker_admin_emp = BrokerEmployee.objects.create(
        broker=broker, user=broker_admin_user, full_name='مدير البروكر',
        phone='01077778888', role='broker_admin', is_active=True
    )

    broker_agent_user = User.objects.create_user(
        username='sec_broker_agent', email='bagent@broker.local', password='BrokerPassword123!'
    )
    broker_agent_emp = BrokerEmployee.objects.create(
        broker=broker, user=broker_agent_user, full_name='مندوب البروكر',
        phone='01077779999', role='broker_agent', is_active=True
    )

    # Leads, Invoices, Installments, Cheques, Commissions, Requests
    stage = Stage.objects.create(name='SecWon', name_ar='ناجح', order=1, is_won=True)
    source = LeadSource.objects.create(name='SecDirect', name_ar='مباشر')

    lead1 = Lead.objects.create(
        full_name='عميل البائع الأول', phone='01012345671',
        current_stage=stage, source=source, assigned_to=agent1, created_by=agent1
    )
    lead2 = Lead.objects.create(
        full_name='عميل البائع الثاني', phone='01098765432',
        current_stage=stage, source=source, assigned_to=agent2, created_by=agent2
    )

    plan = PaymentPlanTemplate.objects.create(
        project=allowed_project, name='SecPlan', name_ar='خطة',
        down_payment_value=200000, down_payment_type='fixed', num_installments=4
    )

    inv1 = Invoice.objects.create(
        invoice_number='SEC-INV-001', lead=lead1, unit=unit_allowed,
        unit_price=Decimal('2000000'), total_amount=Decimal('2000000'),
        paid_amount=Decimal('200000'), status='active', payment_plan=plan, created_by=agent1
    )
    inv2 = Invoice.objects.create(
        invoice_number='SEC-INV-002', lead=lead2, unit=unit_restricted,
        unit_price=Decimal('3000000'), total_amount=Decimal('3000000'),
        paid_amount=Decimal('300000'), status='active', payment_plan=plan, created_by=agent2
    )

    inst1 = Installment.objects.create(
        invoice=inv1, installment_number=1, label='قسط 1',
        amount=Decimal('100000'), due_date=timezone.now().date(), status='pending'
    )
    inst2 = Installment.objects.create(
        invoice=inv2, installment_number=1, label='قسط 1',
        amount=Decimal('150000'), due_date=timezone.now().date(), status='pending'
    )

    chq1 = Cheque.objects.create(
        cheque_number='SEC-CHQ-1', invoice=inv1, installment=inst1, lead=lead1,
        bank_name='CIB', drawer_name=lead1.full_name, amount=Decimal('100000'),
        due_date=timezone.now().date(), status='in_safe', created_by=admin_user
    )
    chq2 = Cheque.objects.create(
        cheque_number='SEC-CHQ-2', invoice=inv2, installment=inst2, lead=lead2,
        bank_name='NBE', drawer_name=lead2.full_name, amount=Decimal('150000'),
        due_date=timezone.now().date(), status='in_safe', created_by=admin_user
    )

    comm_plan = CommissionPlan.objects.create(name='SecCommPlan', default_rate=Decimal('1.50'), is_default=True)
    comm1 = DealCommission.objects.create(
        invoice=inv1, agent=agent1, plan=comm_plan, deal_amount=Decimal('2000000'),
        agent_commission_rate=Decimal('1.50'), agent_commission_amount=Decimal('30000'),
        total_commission=Decimal('30000'), status='pending'
    )
    comm2 = DealCommission.objects.create(
        invoice=inv2, agent=agent2, plan=comm_plan, deal_amount=Decimal('3000000'),
        agent_commission_rate=Decimal('1.50'), agent_commission_amount=Decimal('45000'),
        total_commission=Decimal('45000'), status='pending'
    )

    req_status = RequestStatus.objects.create(name='SecOpen', name_ar='مفتوح')
    req1 = ClientRequest.objects.create(
        lead=lead1, description='طلب 1', status=req_status, created_by=agent1
    )
    req2 = ClientRequest.objects.create(
        lead=lead2, description='طلب 2', status=req_status, created_by=agent2
    )

    hold = BrokerUnitHold.objects.create(
        unit=unit_allowed, broker=broker, broker_employee=broker_agent_emp,
        lead=lead1, client_name='عميل حجز', client_phone='01012345671',
        hold_duration_hours=48,
        hold_expires_at=timezone.now() + timezone.timedelta(hours=48),
        status='active'
    )

    SMSTemplate.objects.create(title='SecTpl', category='general', message_body='Hi {full_name}')

    return {
        'admin': admin_user,
        'manager': manager_user,
        'accountant': accountant_user,
        'agent1': agent1,
        'agent2': agent2,
        'cs_user': cs_user,
        'broker': broker,
        'broker_admin_user': broker_admin_user,
        'broker_agent_user': broker_agent_user,
        'allowed_project': allowed_project,
        'restricted_project': restricted_project,
        'unit_allowed': unit_allowed,
        'unit_restricted': unit_restricted,
        'lead1': lead1,
        'lead2': lead2,
        'inv1': inv1,
        'inv2': inv2,
        'inst1': inst1,
        'inst2': inst2,
        'chq1': chq1,
        'chq2': chq2,
        'comm1': comm1,
        'comm2': comm2,
        'req1': req1,
        'req2': req2,
        'hold': hold,
    }


@pytest.mark.django_db
class TestBrokerIsolationAcrossAPIsAndCRM:
    """External Broker Portal users MUST receive 403 on ALL internal CRM APIs and views."""

    @pytest.mark.parametrize('method,url', [
        ('get', '/api/v1/contracts/invoices/'),
        ('get', '/api/v1/contracts/installments/'),
        ('get', '/api/v1/contracts/payments/'),
        ('get', '/api/v1/contracts/penalties/'),
        ('get', '/api/v1/contracts/templates/'),
        ('get', '/api/v1/contracts/generated/'),
        ('get', '/api/v1/contracts/plans/'),
        ('get', '/api/v1/cheques/cheques/'),
        ('get', '/api/v1/cheques/portfolios/'),
        ('get', '/api/v1/commissions/deals/'),
        ('get', '/api/v1/commissions/plans/'),
        ('get', '/api/v1/commissions/targets/'),
        ('get', '/api/v1/brokers/companies/'),
        ('get', '/api/v1/brokers/commissions/'),
        ('get', '/api/v1/reports/kpis/'),
        ('get', '/api/v1/reports/cash-flow-summary/'),
        ('post', '/api/v1/sms/send/'),
        ('get', '/api/v1/sms/templates/'),
        ('get', '/api/v1/sms/campaigns/'),
        ('get', '/api/v1/sms/logs/'),
        ('get', '/api/v1/requests/requests/'),
        ('get', '/api/v1/requests/statuses/'),
        ('get', '/api/v1/leads/leads/'),
        ('get', '/api/v1/projects/'),
        ('get', '/api/v1/projects/units/'),
        ('get', '/api/v1/activities/activities/'),
        ('get', '/api/v1/pipeline/stages/'),
        ('get', '/api/v1/notifications/notifications/'),
        ('get', '/api/v1/auth/me/'),
        ('post', '/api/v1/auth/change-password/'),
    ])
    def test_broker_user_gets_403_on_all_internal_rest_apis(self, security_env, method, url):
        api_client = APIClient()
        api_client.force_authenticate(user=security_env['broker_agent_user'])

        resp = getattr(api_client, method)(url, data={})
        assert resp.status_code == status.HTTP_403_FORBIDDEN, f"Broker was NOT blocked (got {resp.status_code}) on {method.upper()} {url}"

    def test_broker_user_gets_403_on_internal_crm_web_views(self, client, security_env):
        client.force_login(security_env['broker_admin_user'])

        assert client.get('/portal/crm/tickets/').status_code == 403
        assert client.get('/portal/crm/milestones/').status_code == 403
        assert client.get('/portal/crm/handovers/').status_code == 403
        assert client.get('/brokers/holds/').status_code == 403
        assert client.post(
            reverse('broker_unit_hold_action', kwargs={'pk': security_env['hold'].pk}),
            {'action': 'release'}
        ).status_code == 403
        assert client.get('/brokers/').status_code == 403
        assert client.get(reverse('user_list')).status_code == 403

    def test_broker_portal_unit_hold_blocks_disallowed_project(self, client, security_env):
        client.force_login(security_env['broker_agent_user'])
        restricted_unit = security_env['unit_restricted']

        resp = client.post(
            reverse('broker_portal_unit_hold', kwargs={'pk': restricted_unit.pk}),
            {'client_name': 'محاولة اختراق', 'client_phone': '01099990000'}
        )
        assert resp.status_code == 403
        restricted_unit.refresh_from_db()
        assert restricted_unit.status.name == 'Available'


@pytest.mark.django_db
class TestBrokerAccountTakeoverPrevention:
    """CRIT-3: Prevent broker admin from hijacking existing CRM/superuser accounts."""

    def test_broker_employee_form_rejects_existing_admin_username(self, security_env):
        admin_user = security_env['admin']
        original_password_hash = admin_user.password

        # Exact match
        form = BrokerEmployeeForm(data={
            'full_name': 'Attacker',
            'phone': '01000001111',
            'email': 'attacker@evil.local',
            'role': 'broker_agent',
            'username': admin_user.username,
            'password': 'HijackedPassword999!',
            'is_active': True,
        })
        assert not form.is_valid()
        assert 'username' in form.errors

        # Case-insensitive match
        form_ci = BrokerEmployeeForm(data={
            'full_name': 'Attacker CI',
            'phone': '01000001112',
            'email': 'attacker2@evil.local',
            'role': 'broker_agent',
            'username': admin_user.username.upper(),
            'password': 'HijackedPassword999!',
            'is_active': True,
        })
        assert not form_ci.is_valid()
        assert 'username' in form_ci.errors

        admin_user.refresh_from_db()
        assert admin_user.password == original_password_hash
        assert not hasattr(admin_user, 'broker_employee_profile')

    def test_broker_portal_employees_post_cannot_hijack_admin(self, client, security_env):
        admin_user = security_env['admin']
        client.force_login(security_env['broker_admin_user'])

        resp = client.post(reverse('broker_portal_employees'), {
            'full_name': 'Evil Employee',
            'phone': '01011119999',
            'email': 'evil@broker.local',
            'role': 'broker_agent',
            'username': admin_user.username,
            'password': 'NewPassword123!',
            'is_active': True,
        })
        assert resp.status_code == 200
        assert not BrokerEmployee.objects.filter(user=admin_user).exists()
        admin_user.refresh_from_db()
        assert admin_user.check_password('AdminPassword123!')

    def test_broker_forms_do_not_use_hardcoded_weak_default_passwords(self, security_env):
        emp_form = BrokerEmployeeForm(data={
            'full_name': 'Random Pass Emp',
            'phone': '01044445555',
            'email': 'randemp@broker.local',
            'role': 'broker_agent',
            'username': 'rand_emp_user_01',
            'password': '',
            'is_active': True,
        })
        assert emp_form.is_valid(), emp_form.errors
        emp = emp_form.save(broker=security_env['broker'])
        assert emp.user is not None
        assert not emp.user.check_password('broker123456')

        comp_form = BrokerCompanyForm(data={
            'name': 'شركة بكلمة مرور عشوائية',
            'contact_person': 'مسؤول',
            'phone': '01066667777',
            'portal_username': 'rand_broker_admin_01',
            'portal_password': '',
            'is_active': True,
        })
        assert comp_form.is_valid(), comp_form.errors
        company = comp_form.save()
        admin_emp = company.employees.filter(role='broker_admin').first()
        assert admin_emp is not None and admin_emp.user is not None
        assert not admin_emp.user.check_password('Broker@123456')


@pytest.mark.django_db
class TestSalesAgentRBACAndBOLA:
    """CRIT-4: Enforce RBAC on privileged mutations and object-level isolation for sales_agent."""

    def test_sales_agent_cannot_perform_privileged_financial_or_admin_actions(self, security_env):
        api_client = APIClient()
        api_client.force_authenticate(user=security_env['agent1'])

        # Commissions approve & pay -> 403
        assert api_client.post(f"/api/v1/commissions/deals/{security_env['comm1'].id}/approve/").status_code == 403
        assert api_client.post(f"/api/v1/commissions/deals/{security_env['comm1'].id}/pay/", {'payment_reference': 'X'}).status_code == 403

        # Cheques collect & bounce -> 403
        assert api_client.post(f"/api/v1/cheques/cheques/{security_env['chq1'].id}/collect/").status_code == 403
        assert api_client.post(f"/api/v1/cheques/cheques/{security_env['chq1'].id}/bounce/").status_code == 403

        # Installment pay -> 403
        assert api_client.post(
            f"/api/v1/contracts/installments/{security_env['inst1'].id}/pay/",
            {'amount': 10000}
        ).status_code == 403

        # Invoice delete -> 403
        assert api_client.delete(f"/api/v1/contracts/invoices/{security_env['inv1'].id}/").status_code == 403

        # LatePenalty create -> 403
        assert api_client.post('/api/v1/contracts/penalties/', {
            'installment': security_env['inst1'].id, 'amount': 500
        }).status_code == 403

        # ContractTemplate write -> 403
        assert api_client.post('/api/v1/contracts/templates/', {'name': 'Evil'}).status_code == 403

        # Reports KPIs & Cash Flow -> 403
        assert api_client.get('/api/v1/reports/kpis/').status_code == 403
        assert api_client.get('/api/v1/reports/cash-flow-summary/').status_code == 403

        # SMS send & templates -> 403
        assert api_client.post('/api/v1/sms/send/', {'phone': '01012345671', 'message': 'spam'}).status_code == 403
        assert api_client.get('/api/v1/sms/templates/').status_code == 403

        # Brokers API -> 403
        assert api_client.get('/api/v1/brokers/companies/').status_code == 403
        assert api_client.get('/api/v1/brokers/commissions/').status_code == 403

    def test_sales_agent_cannot_view_other_agents_records_via_api(self, security_env):
        api_client = APIClient()
        api_client.force_authenticate(user=security_env['agent1'])

        # Invoices scoped to agent1 only
        inv_list = api_client.get('/api/v1/contracts/invoices/')
        assert inv_list.status_code == 200
        inv_ids = [item['id'] for item in inv_list.data['results']]
        assert security_env['inv1'].id in inv_ids
        assert security_env['inv2'].id not in inv_ids

        # Direct BOLA lookup of agent2's invoice & statement -> 404
        assert api_client.get(f"/api/v1/contracts/invoices/{security_env['inv2'].id}/").status_code == 404
        assert api_client.get(f"/api/v1/contracts/invoices/{security_env['inv2'].id}/statement/").status_code == 404

        # Installments scoped
        inst_list = api_client.get('/api/v1/contracts/installments/')
        assert inst_list.status_code == 200
        inst_ids = [item['id'] for item in inst_list.data['results']]
        assert security_env['inst1'].id in inst_ids
        assert security_env['inst2'].id not in inst_ids

        # Cheques scoped
        chq_list = api_client.get('/api/v1/cheques/cheques/')
        assert chq_list.status_code == 200
        chq_ids = [item['id'] for item in chq_list.data['results']]
        assert security_env['chq1'].id in chq_ids
        assert security_env['chq2'].id not in chq_ids

        # DealCommissions scoped
        comm_list = api_client.get('/api/v1/commissions/deals/')
        assert comm_list.status_code == 200
        comm_ids = [item['id'] for item in comm_list.data['results']]
        assert security_env['comm1'].id in comm_ids
        assert security_env['comm2'].id not in comm_ids

        # ClientRequests scoped
        req_list = api_client.get('/api/v1/requests/requests/')
        assert req_list.status_code == 200
        req_ids = [item['id'] for item in req_list.data['results']]
        assert security_env['req1'].id in req_ids
        assert security_env['req2'].id not in req_ids

    def test_sales_agent_blocked_from_broker_hold_action_and_portal_crm(self, client, security_env):
        client.force_login(security_env['agent1'])

        # Broker hold action requires admin/sales_manager -> 403
        resp = client.post(
            reverse('broker_unit_hold_action', kwargs={'pk': security_env['hold'].pk}),
            {'action': 'release'}
        )
        assert resp.status_code == 403

        # Post-sales CRM tickets require admin/sales_manager/customer_service -> 403
        assert client.get('/portal/crm/tickets/').status_code == 403

        # Customer service user CAN access post-sales CRM tickets -> 200
        client.force_login(security_env['cs_user'])
        assert client.get('/portal/crm/tickets/').status_code == 200

    def test_installment_pay_invalid_decimal_returns_400_cleanly(self, security_env):
        api_client = APIClient()
        api_client.force_authenticate(user=security_env['accountant'])

        resp = api_client.post(
            f"/api/v1/contracts/installments/{security_env['inst1'].id}/pay/",
            {'amount': 'not-a-number', 'payment_method': 'cash'}
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestAccountsSecurityFixes:
    """Open Redirect, Dashboard Privilege Escalation, and me_view email NameError fixes."""

    def test_login_view_rejects_external_open_redirect(self, client, security_env):
        agent = security_env['agent1']

        # GET ?next=https://evil.example.com
        resp = client.post(f"{reverse('login')}?next=https://evil.example.com", {
            'username': agent.username,
            'password': 'AgentPassword123!',
        })
        assert resp.status_code == 302
        assert resp.url == '/'

        client.logout()

        # Protocol-relative //evil.example.com in POST next
        resp2 = client.post(reverse('login'), {
            'username': agent.username,
            'password': 'AgentPassword123!',
            'next': '//evil.example.com/phish',
        })
        assert resp2.status_code == 302
        assert resp2.url == '/'

        client.logout()

        # Valid local path is preserved
        resp3 = client.post(f"{reverse('login')}?next=/leads/", {
            'username': agent.username,
            'password': 'AgentPassword123!',
        })
        assert resp3.status_code == 302
        assert resp3.url == '/leads/'

    def test_dashboard_does_not_escalate_profileless_user_to_admin(self, client, security_env):
        orphan_user = User.objects.create_user(
            username='orphan_internal', password='OrphanPassword123!'
        )
        client.force_login(orphan_user)

        resp = client.get(reverse('dashboard'))
        assert resp.status_code == 200
        orphan_user.refresh_from_db()
        assert hasattr(orphan_user, 'profile')
        assert orphan_user.profile.role.name == 'sales_agent'
        assert not orphan_user.profile.is_admin

    def test_dashboard_denies_profileless_user_when_only_privileged_roles_exist(self, client, db):
        Role.objects.all().delete()
        Role.objects.create(name='admin', name_ar='مدير النظام', permissions={'full_access': True})
        Role.objects.create(name='sales_manager', name_ar='مدير مبيعات')

        orphan_user = User.objects.create_user(
            username='orphan_no_safe_role', password='OrphanPassword123!'
        )
        client.force_login(orphan_user)

        resp = client.get(reverse('dashboard'))
        assert resp.status_code == 302
        assert resp.url == reverse('login')
        assert not UserProfile.objects.filter(user=orphan_user).exists()

    def test_me_view_email_update_works_without_name_error(self, security_env):
        api_client = APIClient()
        agent1 = security_env['agent1']
        agent2 = security_env['agent2']
        api_client.force_authenticate(user=agent1)

        # Updating own email to a unique value succeeds (previously crashed with NameError: User)
        resp = api_client.patch('/api/v1/auth/me/', {'email': 'agent1.updated@aqarcrm.local'}, format='json')
        assert resp.status_code == status.HTTP_200_OK
        agent1.refresh_from_db()
        assert agent1.email == 'agent1.updated@aqarcrm.local'

        # Duplicate email belonging to another user returns 400
        dup_resp = api_client.patch('/api/v1/auth/me/', {'email': agent2.email}, format='json')
        assert dup_resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestClientPortalOTPSecurity:
    """CRIT-6: Short-phone rejection, OTP rate limiting, brute-force lockout, and session rotation."""

    def test_short_phone_rejected_no_substring_collision(self, client, security_env):
        # lead1 phone ends with '1' (01012345671)
        assert ClientAuthService.find_lead_by_phone('1') is None
        assert ClientAuthService.find_lead_by_phone('12') is None
        assert ClientAuthService.find_lead_by_phone('12345678') is None

        otp, err = ClientAuthService.send_login_otp('1')
        assert otp is None
        assert err is not None

        # Portal login form also rejects short phone
        resp = client.post(reverse('client_portal:portal_login'), {'phone': '1'})
        assert resp.status_code == 200
        assert 'pending_otp_phone' not in client.session

    def test_otp_send_rate_limit_enforced(self, security_env):
        phone = security_env['lead1'].phone

        for i in range(5):
            otp, err = ClientAuthService.send_login_otp(phone, ip_address='10.0.0.50')
            assert otp is not None and err is None, f"Request #{i+1} unexpectedly failed: {err}"

        # 6th request within 15 minutes MUST be blocked
        otp6, err6 = ClientAuthService.send_login_otp(phone, ip_address='10.0.0.50')
        assert otp6 is None
        assert err6 is not None

    def test_otp_brute_force_lockout_and_invalidation(self, security_env):
        phone = security_env['lead2'].phone
        otp, err = ClientAuthService.send_login_otp(phone, ip_address='10.0.0.60')
        assert err is None and otp is not None

        wrong_code = '999999' if otp.code != '999999' else '888888'
        for _ in range(5):
            acc, verr = ClientAuthService.verify_otp(phone, wrong_code, ip_address='10.0.0.60')
            assert acc is None and verr is not None

        # Even submitting the real OTP code after 5 failures MUST fail (locked out & invalidated)
        acc_after, verr_after = ClientAuthService.verify_otp(phone, otp.code, ip_address='10.0.0.60')
        assert acc_after is None
        assert verr_after is not None

        otp.refresh_from_db()
        assert otp.is_used is True

    def test_client_portal_login_cycles_session_key(self, client, security_env):
        phone = security_env['lead1'].phone

        # Step 1: Request OTP via portal login view to establish pre-auth session
        login_resp = client.post(reverse('client_portal:portal_login'), {'phone': phone})
        assert login_resp.status_code == 302
        pre_login_session_key = client.session.session_key
        assert pre_login_session_key is not None

        otp = ClientOTP.objects.filter(phone=phone, is_used=False).order_by('-created_at').first()
        assert otp is not None

        # Step 2: Verify OTP via portal verify view -> must cycle session key
        verify_resp = client.post(reverse('client_portal:portal_verify_otp'), {
            'phone': phone,
            'code': otp.code,
        })
        assert verify_resp.status_code == 302
        post_login_session_key = client.session.session_key
        assert post_login_session_key is not None
        assert post_login_session_key != pre_login_session_key
        assert client.session.get('client_account_id') is not None
