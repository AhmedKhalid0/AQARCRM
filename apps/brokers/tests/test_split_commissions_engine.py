import pytest
from decimal import Decimal
from django.contrib.auth.models import User
from django.urls import reverse
from apps.accounts.models import UserProfile, Role
from apps.brokers.models import BrokerCompany, BrokerEmployee, BrokerCommission
from apps.brokers.services import (
    calculate_and_record_broker_commission,
    approve_broker_company_commission, pay_broker_company_commission,
    approve_broker_employee_commission, pay_broker_employee_commission
)
from apps.projects.models import Project, UnitType, Unit, UnitStatus
from apps.pipeline.models import Stage
from apps.leads.models import Lead
from apps.payments.models import Invoice


@pytest.fixture
def split_comm_setup(db):
    admin_role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير النظام'})
    admin_user = User.objects.create_superuser(username='crm_finance_mgr', password='password123', is_staff=True)
    admin_profile, _ = UserProfile.objects.get_or_create(user=admin_user, defaults={'role': admin_role})
    admin_profile.role = admin_role
    admin_profile.save()

    broker = BrokerCompany.objects.create(
        name='شركة أفق العقارات',
        contact_person='مروان قاسم',
        phone='01022334455',
        default_company_commission_rate=Decimal('2.00'),
        default_employee_commission_rate=Decimal('0.50')
    )

    agent_user = User.objects.create_user(username='agent_tarek', password='password123')
    agent = BrokerEmployee.objects.create(
        broker=broker,
        user=agent_user,
        full_name='طارق محمود',
        phone='01188776655',
        role='broker_agent',
        custom_agent_rate=Decimal('0.50'),
        is_active=True
    )

    project = Project.objects.create(name='كمبوند كابيتال هايتس')
    utype = UnitType.objects.create(name='Villa', name_ar='فيلا مستقلة')
    avail_status = UnitStatus.objects.create(name='Available', name_ar='متاحة')
    unit = Unit.objects.create(unit_number='V-100', project=project, unit_type=utype, status=avail_status, price=Decimal('10000000'), area=300)

    stage = Stage.objects.create(name='Won', name_ar='تم البيع', order=10)
    lead = Lead.objects.create(
        full_name='العميل حسام البدري',
        phone='01200001111',
        broker=broker,
        broker_employee=agent,
        current_stage=stage
    )

    return {
        'admin_user': admin_user,
        'broker': broker,
        'agent': agent,
        'unit': unit,
        'lead': lead,
    }


@pytest.mark.django_db
class TestSplitCommissionsEngine:
    def test_split_commission_calculation_on_invoice(self, split_comm_setup):
        lead = split_comm_setup['lead']
        unit = split_comm_setup['unit']
        broker = split_comm_setup['broker']
        agent = split_comm_setup['agent']

        # Create 10,000,000 EGP Invoice
        invoice = Invoice.objects.create(
            invoice_number='INV-SPLIT-001',
            lead=lead,
            unit=unit,
            unit_price=Decimal('10000000'),
            total_amount=Decimal('10000000'),
            status='active'
        )

        comm = BrokerCommission.objects.filter(invoice=invoice, broker=broker).first()
        assert comm is not None
        assert comm.broker_employee == agent
        assert comm.deal_amount == Decimal('10000000')

        # Company share: 2.0% of 10M = 200,000 EGP
        assert comm.company_commission_rate == Decimal('2.00')
        assert comm.company_commission_amount == Decimal('200000')
        assert comm.company_status == 'pending'

        # Employee share: 0.5% of 10M = 50,000 EGP
        assert comm.employee_commission_rate == Decimal('0.50')
        assert comm.employee_commission_amount == Decimal('50000')
        assert comm.employee_status == 'pending'

        # Total commission = 250,000 EGP
        assert comm.total_commission_amount == Decimal('250000')

    def test_independent_company_and_employee_disbursement(self, split_comm_setup):
        admin = split_comm_setup['admin_user']
        lead = split_comm_setup['lead']
        unit = split_comm_setup['unit']

        invoice = Invoice.objects.create(
            invoice_number='INV-SPLIT-002',
            lead=lead,
            unit=unit,
            unit_price=Decimal('4000000'),
            total_amount=Decimal('4000000'),
            status='active'
        )
        comm = BrokerCommission.objects.get(invoice=invoice)

        # 1. Approve & Pay Company Commission Only
        approve_broker_company_commission(comm, admin)
        assert comm.company_status == 'approved'
        assert comm.employee_status == 'pending'

        pay_broker_company_commission(comm, 'CHQ-COMP-9988', admin, 'شيك شركة أفق')
        assert comm.company_status == 'paid'
        assert comm.company_payment_reference == 'CHQ-COMP-9988'
        assert comm.employee_status == 'pending' # Still pending for employee

        # 2. Approve & Pay Employee Commission Separately
        approve_broker_employee_commission(comm, admin)
        assert comm.employee_status == 'approved'

        pay_broker_employee_commission(comm, 'TRF-EMP-5544', admin, 'حوالة بنكية للموظف طارق')
        assert comm.employee_status == 'paid'
        assert comm.employee_payment_reference == 'TRF-EMP-5544'

    def test_split_commission_view_actions(self, client, split_comm_setup):
        admin = split_comm_setup['admin_user']
        lead = split_comm_setup['lead']
        unit = split_comm_setup['unit']

        invoice = Invoice.objects.create(
            invoice_number='INV-SPLIT-003',
            lead=lead,
            unit=unit,
            unit_price=Decimal('6000000'),
            total_amount=Decimal('6000000'),
            status='active'
        )
        comm = BrokerCommission.objects.get(invoice=invoice)

        client.force_login(admin)
        # Post Pay for both company & employee via form
        res = client.post(reverse('pay_broker_commission', args=[comm.pk]), {
            'pay_target': 'both',
            'payment_reference': 'PAY-FULL-112233',
            'notes': 'صرف مستحقات الصفقة بالكامل'
        })
        assert res.status_code == 302
        comm.refresh_from_db()
        assert comm.company_status == 'paid'
        assert comm.company_payment_reference == 'PAY-FULL-112233'
        assert comm.employee_status == 'paid'
        assert comm.employee_payment_reference == 'PAY-FULL-112233'
