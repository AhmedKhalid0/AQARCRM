"""
Comprehensive URL smoke test — tests every URL in the project.
Hits each URL with GET, checks for 200/302 (not 500).
Creates necessary test data, then tests all URLs.
"""
import pytest
from decimal import Decimal
from datetime import date, timedelta

from django.urls import reverse
from django.test import Client

from apps.accounts.tests.factories import UserFactory, RoleFactory
from apps.accounts.models import UserProfile
from apps.leads.tests.factories import LeadFactory
from apps.projects.tests.factories import (
    ProjectFactory, UnitFactory, UnitTypeFactory, UnitStatusFactory,
)
from apps.payments.models import Invoice, Installment, PaymentPlanTemplate
from apps.activities.models import ActivityType, Activity
from apps.pipeline.tests.factories import StageFactory
from apps.settings_app.tests.factories import LeadSourceFactory


@pytest.fixture
def test_data(db):
    """Create all necessary test data for URL smoke tests."""
    # Roles & Users
    admin_role = RoleFactory(name='admin', name_ar='مدير النظام')
    sales_role = RoleFactory(name='sales_agent', name_ar='مبيعات')

    admin = UserFactory(username='test_admin', first_name='Admin', last_name='User')
    UserProfile.objects.update_or_create(user=admin, defaults={'role': admin_role})

    sales = UserFactory(username='test_sales', first_name='Sales', last_name='Agent')
    UserProfile.objects.update_or_create(user=sales, defaults={'role': sales_role})

    # Pipeline
    stage = StageFactory(name='New', name_ar='جديد', order=1, color='#3b82f6')
    lost_stage = StageFactory(name='Lost', name_ar='خاسر', order=99, is_lost=True, color='#ef4444')
    source = LeadSourceFactory()

    # Project & Units
    project = ProjectFactory(name='مشروع تجريبي', created_by=admin)
    avail_status = UnitStatusFactory(name='Available', name_ar='متاح', color='#198754')
    sold_status = UnitStatusFactory(name='Sold', name_ar='مباع', color='#dc3545')
    unit_type = UnitTypeFactory(name='apartment', name_ar='شقة')

    unit = UnitFactory(
        project=project, unit_number='A-101',
        unit_type=unit_type, status=avail_status,
        price=1000000, area=120, bedrooms=3,
    )

    # Lead
    lead = LeadFactory(
        full_name='عميل تجريبي',
        phone='+201234567890',
        current_stage=stage,
        source=source,
        assigned_to=admin,
        created_by=admin,
        budget_min=500000,
        budget_max=1500000,
    )

    # Activity
    act_type = ActivityType.objects.create(name='Call', name_ar='مكالمة', is_active=True)
    from django.utils import timezone
    activity = Activity.objects.create(
        lead=lead, activity_type=act_type,
        title='مكالمة تجريبية',
        scheduled_at=timezone.now() + timedelta(days=1),
        created_by=admin, assigned_to=admin,
    )

    # Payment Plan
    plan = PaymentPlanTemplate.objects.create(
        project=project, name='Standard', name_ar='قياسي',
        down_payment_type='percentage', down_payment_value=Decimal('20'),
        num_installments=12, installment_interval_months=3,
    )

    # Invoice & Installments
    invoice = Invoice.objects.create(
        invoice_number='INV-00001',
        lead=lead, unit=unit,
        unit_price=Decimal('1000000'),
        total_amount=Decimal('1000000'),
        paid_amount=Decimal('0'),
        status='active',
        payment_plan=plan,
        created_by=admin,
    )
    installment = Installment.objects.create(
        invoice=invoice, installment_number=1,
        label='مقدم', amount=Decimal('200000'),
        due_date=date.today(), status='pending',
    )

    # Client request
    from apps.client_requests.models import ClientRequest, RequestStatus
    req_status = RequestStatus.objects.create(name='open', name_ar='مفتوح', color='#3b82f6')
    client_req = ClientRequest.objects.create(
        lead=lead, description='طلب تجريبي',
        status=req_status, created_by=admin,
    )

    return {
        'admin': admin,
        'sales': sales,
        'lead': lead,
        'project': project,
        'unit': unit,
        'invoice': invoice,
        'installment': installment,
        'stage': stage,
        'source': source,
        'plan': plan,
        'act_type': act_type,
        'activity': activity,
        'unit_type': unit_type,
        'avail_status': avail_status,
        'req_status': req_status,
        'client_req': client_req,
    }


@pytest.fixture
def admin_client(test_data):
    """Return a Django test client logged in as admin."""
    c = Client()
    c.force_login(test_data['admin'])
    return c


# ─── GET-only pages (no pk required) ─────────────────────────────────────────

SIMPLE_GET_URLS = [
    # Dashboard & Auth
    ('dashboard', {}),
    ('login', {}),

    # Leads
    ('lead_list', {}),
    ('lead_create', {}),
    ('lead_export', {}),
    ('import_leads', {}),

    # Pipeline
    ('pipeline', {}),

    # Projects
    ('project_list', {}),
    ('project_create', {}),
    ('unit_list', {}),
    ('price_calculator', {}),

    # Public (no auth)
    ('public_units', {}),

    # Payments
    ('invoice_list', {}),
    ('invoice_create', {}),
    ('installment_collection', {}),

    # Reports
    ('reports_dashboard', {}),
    ('reports_financial', {}),
    ('reports_pipeline', {}),
    ('reports_projects', {}),
    ('reports_sales', {}),
    ('reports_activities', {}),

    # Export reports
    ('reports_export', {}),
    ('export_pipeline', {}),
    ('export_projects', {}),
    ('export_sales', {}),
    ('export_activities', {}),

    # Notifications
    ('notification_list', {}),

    # Settings
    ('settings_dashboard', {}),
    ('user_list', {}),
    ('user_create', {}),

    # Note: Settings CRUD add/edit views are POST-only (return 405 on GET)
    # They are tested in TestPostOnlyViews below.

    # Requests
    ('request_list', {}),
    ('request_create', {}),

    # Audit
    ('audit_log', {}),
]


@pytest.mark.django_db
class TestSimpleGetURLs:
    """Test all simple GET URLs (no pk)."""

    @pytest.mark.parametrize('url_name,kwargs', SIMPLE_GET_URLS)
    def test_url_returns_ok(self, admin_client, test_data, url_name, kwargs):
        url = reverse(url_name, kwargs=kwargs) if kwargs else reverse(url_name)
        response = admin_client.get(url)
        assert response.status_code in (200, 302), \
            f'{url_name} ({url}) returned {response.status_code}'


# ─── Detail/edit pages (require pk) ──────────────────────────────────────────

@pytest.mark.django_db
class TestDetailURLs:
    """Test all detail/edit URLs with valid PKs."""

    def test_lead_detail(self, admin_client, test_data):
        url = reverse('lead_detail', kwargs={'pk': test_data['lead'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'lead_detail returned {r.status_code}'

    def test_lead_update(self, admin_client, test_data):
        url = reverse('lead_update', kwargs={'pk': test_data['lead'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'lead_update returned {r.status_code}'

    def test_project_detail(self, admin_client, test_data):
        url = reverse('project_detail', kwargs={'pk': test_data['project'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'project_detail returned {r.status_code}'

    def test_project_update(self, admin_client, test_data):
        url = reverse('project_update', kwargs={'pk': test_data['project'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'project_update returned {r.status_code}'

    def test_unit_detail(self, admin_client, test_data):
        url = reverse('unit_detail', kwargs={'pk': test_data['unit'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'unit_detail returned {r.status_code}'

    def test_unit_update(self, admin_client, test_data):
        url = reverse('unit_update', kwargs={'pk': test_data['unit'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'unit_update returned {r.status_code}'

    def test_unit_create_for_project(self, admin_client, test_data):
        url = reverse('unit_create', kwargs={'project_pk': test_data['project'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'unit_create returned {r.status_code}'

    def test_invoice_detail(self, admin_client, test_data):
        url = reverse('invoice_detail', kwargs={'pk': test_data['invoice'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'invoice_detail returned {r.status_code}'

    def test_invoice_cancel(self, admin_client, test_data):
        url = reverse('invoice_cancel', kwargs={'pk': test_data['invoice'].pk})
        r = admin_client.get(url)
        assert r.status_code in (200, 302, 405), f'invoice_cancel returned {r.status_code}'

    def test_invoice_settlement(self, admin_client, test_data):
        url = reverse('invoice_settlement', kwargs={'pk': test_data['invoice'].pk})
        r = admin_client.get(url)
        assert r.status_code in (200, 302, 405), f'invoice_settlement returned {r.status_code}'

    def test_invoice_transfer(self, admin_client, test_data):
        url = reverse('invoice_transfer', kwargs={'pk': test_data['invoice'].pk})
        r = admin_client.get(url)
        assert r.status_code in (200, 302, 405), f'invoice_transfer returned {r.status_code}'

    def test_record_payment(self, admin_client, test_data):
        url = reverse('record_payment', kwargs={'installment_pk': test_data['installment'].pk})
        r = admin_client.get(url)
        assert r.status_code in (200, 302, 405), f'record_payment returned {r.status_code}'

    def test_user_update(self, admin_client, test_data):
        url = reverse('user_update', kwargs={'pk': test_data['admin'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'user_update returned {r.status_code}'

    def test_request_update(self, admin_client, test_data):
        url = reverse('request_update', kwargs={'pk': test_data['client_req'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200, f'request_update returned {r.status_code}'

    # Note: Settings CRUD edit views are tested in TestPostOnlyViews below


# ─── POST-only views (should return 405 on GET) ──────────────────────────────

POST_ONLY_URLS = [
    'settings_leadsource_add',
    'settings_stage_add',
    'settings_unittype_add',
    'settings_unitstatus_add',
    'settings_requeststatus_add',
    'settings_paymentplan_add',
]


@pytest.mark.django_db
class TestPostOnlyViews:
    """Settings CRUD add/edit views are POST-only and should return 405 on GET."""

    @pytest.mark.parametrize('url_name', POST_ONLY_URLS)
    def test_add_views_reject_get(self, admin_client, test_data, url_name):
        url = reverse(url_name)
        r = admin_client.get(url)
        assert r.status_code == 405, f'{url_name} should be POST-only but returned {r.status_code}'

    def test_edit_views_reject_get(self, admin_client, test_data):
        edit_urls = [
            ('settings_stage_edit', {'pk': test_data['stage'].pk}),
            ('settings_leadsource_edit', {'pk': test_data['source'].pk}),
            ('settings_unittype_edit', {'pk': test_data['unit_type'].pk}),
            ('settings_unitstatus_edit', {'pk': test_data['avail_status'].pk}),
            ('settings_requeststatus_edit', {'pk': test_data['req_status'].pk}),
            ('settings_paymentplan_edit', {'pk': test_data['plan'].pk}),
        ]
        for url_name, kwargs in edit_urls:
            url = reverse(url_name, kwargs=kwargs)
            r = admin_client.get(url)
            assert r.status_code == 405, f'{url_name} should be POST-only but returned {r.status_code}'


# ─── API endpoints ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAPIEndpoints:
    """Test API endpoints."""

    def test_api_project_plans(self, admin_client, test_data):
        url = reverse('api_project_plans', kwargs={'project_id': test_data['project'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200

    def test_api_unit_info(self, admin_client, test_data):
        url = reverse('api_unit_info', kwargs={'unit_id': test_data['unit'].pk})
        r = admin_client.get(url)
        assert r.status_code == 200

    def test_lead_detail_api(self, admin_client, test_data):
        url = reverse('lead_detail_api', kwargs={'pk': test_data['lead'].pk})
        r = admin_client.get(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        assert r.status_code == 200
        data = r.json()
        assert 'full_name' in data

    def test_pipeline_kanban_filter(self, admin_client, test_data):
        url = reverse('pipeline') + '?view=kanban'
        r = admin_client.get(url)
        assert r.status_code == 200

    def test_pipeline_list_filter(self, admin_client, test_data):
        url = reverse('pipeline') + '?view=list'
        r = admin_client.get(url)
        assert r.status_code == 200

    def test_pipeline_filter_by_agent(self, admin_client, test_data):
        url = reverse('pipeline') + f'?agent={test_data["admin"].pk}'
        r = admin_client.get(url)
        assert r.status_code == 200

    def test_pipeline_filter_by_source(self, admin_client, test_data):
        url = reverse('pipeline') + f'?source={test_data["source"].pk}'
        r = admin_client.get(url)
        assert r.status_code == 200


# ─── Public pages (no auth) ──────────────────────────────────────────────────

@pytest.mark.django_db
class TestPublicPages:
    """Test public pages that don't need authentication."""

    def test_public_units_list(self, test_data):
        c = Client()
        r = c.get(reverse('public_units'))
        assert r.status_code == 200

    def test_login_page(self, test_data):
        c = Client()
        r = c.get(reverse('login'))
        assert r.status_code == 200

    def test_broker_public_portal(self, test_data):
        from apps.brokers.models import BrokerCompany
        broker = BrokerCompany.objects.create(name='Test Broker', contact_person='Person', phone='0100000000')
        c = Client()
        r = c.get(reverse('broker_public_portal', kwargs={'token': broker.access_token}))
        assert r.status_code == 200


@pytest.mark.django_db
class TestBrokerManagerURLs:
    """Test Broker URLs for admin/manager."""

    def test_broker_list(self, admin_client, test_data):
        r = admin_client.get(reverse('broker_list'))
        assert r.status_code == 200

    def test_broker_create(self, admin_client, test_data):
        r = admin_client.get(reverse('broker_create'))
        assert r.status_code == 200

    def test_broker_commission_list(self, admin_client, test_data):
        r = admin_client.get(reverse('broker_commission_list'))
        assert r.status_code == 200

    def test_broker_detail(self, admin_client, test_data):
        from apps.brokers.models import BrokerCompany
        broker = BrokerCompany.objects.create(name='Test Broker 2', contact_person='Person 2', phone='0110000000')
        r = admin_client.get(reverse('broker_detail', kwargs={'pk': broker.pk}))
        assert r.status_code == 200

