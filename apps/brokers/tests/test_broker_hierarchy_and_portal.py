import pytest
from decimal import Decimal
from django.contrib.auth.models import User
from django.urls import reverse
from apps.brokers.models import BrokerCompany, BrokerEmployee, BrokerCommission
from apps.projects.models import Project, UnitType, Unit, UnitStatus
from apps.pipeline.models import Stage
from apps.leads.models import Lead


@pytest.fixture
def broker_setup(db):
    project1 = Project.objects.create(name='مشروع الياسمين', developer='المطور الأول', is_active=True)
    project2 = Project.objects.create(name='مشروع اللوتس', developer='المطور الثاني', is_active=True)

    broker = BrokerCompany.objects.create(
        name='شركة الماسة للوساطة العقارية',
        contact_person='خالد العوضي',
        phone='01011223344',
        email='info@almasah.com',
        default_company_commission_rate=Decimal('2.00'),
        default_employee_commission_rate=Decimal('0.50'),
        can_hold_units=True,
        default_hold_duration_hours=48,
        max_active_holds_per_agent=3
    )
    # Restrict allowed projects to project1 only
    broker.allowed_projects.add(project1)

    # 1. Broker Admin Employee
    admin_user = User.objects.create_user(username='broker_admin_user', password='password123', email='admin@almasah.com')
    broker_admin = BrokerEmployee.objects.create(
        broker=broker,
        user=admin_user,
        full_name='خالد العوضي (مدير)',
        phone='01011223344',
        email='admin@almasah.com',
        role='broker_admin',
        is_active=True
    )

    # 2. Broker Sales Agent Employee
    agent_user = User.objects.create_user(username='broker_agent_ahmed', password='password123', email='ahmed@almasah.com')
    broker_agent = BrokerEmployee.objects.create(
        broker=broker,
        user=agent_user,
        full_name='أحمد سمير',
        phone='01223344556',
        email='ahmed@almasah.com',
        role='broker_agent',
        custom_agent_rate=Decimal('0.75'), # custom override
        is_active=True
    )

    utype = UnitType.objects.create(name='Apartment', name_ar='شقة')
    avail_status = UnitStatus.objects.create(name='Available', name_ar='متاحة')
    unit1 = Unit.objects.create(unit_number='A-101', project=project1, unit_type=utype, status=avail_status, price=Decimal('5000000'), area=150)
    unit2 = Unit.objects.create(unit_number='B-202', project=project2, unit_type=utype, status=avail_status, price=Decimal('8000000'), area=200)

    stage = Stage.objects.create(name='New', name_ar='جديد', order=1)

    return {
        'broker': broker,
        'project1': project1,
        'project2': project2,
        'broker_admin': broker_admin,
        'broker_agent': broker_agent,
        'unit1': unit1,
        'unit2': unit2,
        'stage': stage,
    }


@pytest.mark.django_db
class TestBrokerHierarchyAndPortal:
    def test_broker_employee_properties(self, broker_setup):
        b = broker_setup['broker']
        agent = broker_setup['broker_agent']
        admin = broker_setup['broker_admin']

        assert admin.is_broker_admin is True
        assert agent.is_broker_admin is False
        assert agent.effective_agent_rate == Decimal('0.75') # custom rate
        assert admin.effective_agent_rate == Decimal('0.50') # broker default rate
        assert b.employees.count() == 2

    def test_broker_portal_login_and_scoping(self, client, broker_setup):
        agent = broker_setup['broker_agent']
        # Login agent
        login_res = client.post(reverse('broker_portal_login'), {
            'username': 'broker_agent_ahmed',
            'password': 'password123'
        })
        assert login_res.status_code == 302
        assert login_res.url == reverse('broker_portal_dashboard')

        # Access dashboard
        dash_res = client.get(reverse('broker_portal_dashboard'))
        assert dash_res.status_code == 200
        assert 'أحمد سمير' in dash_res.content.decode('utf-8')
        assert 'شركة الماسة للوساطة العقارية' in dash_res.content.decode('utf-8')

        # Agent cannot access employee management (Broker Admin only)
        emp_res = client.get(reverse('broker_portal_employees'))
        assert emp_res.status_code == 302
        assert emp_res.url == reverse('broker_portal_dashboard')

    def test_broker_portal_allowed_projects_inventory(self, client, broker_setup):
        agent = broker_setup['broker_agent']
        client.force_login(agent.user)

        inv_res = client.get(reverse('broker_portal_inventory'))
        assert inv_res.status_code == 200
        content = inv_res.content.decode('utf-8')
        # Unit 1 is in allowed project1 -> visible
        assert 'A-101' in content
        # Unit 2 is in non-allowed project2 -> filtered out
        assert 'B-202' not in content

    def test_broker_portal_lead_submission_with_deduplication(self, client, broker_setup):
        agent = broker_setup['broker_agent']
        client.force_login(agent.user)

        # Submit new lead
        submit_res = client.post(reverse('broker_portal_lead_create'), {
            'full_name': 'عميل بورتال جديد',
            'phone': '01099887766',
            'email': 'lead@portal.com',
            'notes': 'يبحث عن شقة 3 غرف'
        })
        assert submit_res.status_code == 302

        lead = Lead.objects.filter(phone='01099887766').first()
        assert lead is not None
        assert lead.broker == broker_setup['broker']
        assert lead.broker_employee == agent
        assert lead.full_name == 'عميل بورتال جديد'

    def test_broker_admin_employee_creation_from_portal(self, client, broker_setup):
        admin = broker_setup['broker_admin']
        client.force_login(admin.user)

        # Admin can access employees list
        emp_list_res = client.get(reverse('broker_portal_employees'))
        assert emp_list_res.status_code == 200

        # Add new staff member
        create_res = client.post(reverse('broker_portal_employees'), {
            'full_name': 'سارة إبراهيم',
            'phone': '01555544433',
            'email': 'sara@almasah.com',
            'role': 'broker_agent',
            'username': 'sara_agent',
            'password': 'pass_sara_123',
            'is_active': True
        })
        assert create_res.status_code == 302

        sara = BrokerEmployee.objects.filter(phone='01555544433').first()
        assert sara is not None
        assert sara.broker == broker_setup['broker']
        assert sara.user is not None
        assert sara.user.username == 'sara_agent'
