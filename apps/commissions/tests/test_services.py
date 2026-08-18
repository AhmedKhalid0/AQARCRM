import pytest
from decimal import Decimal
from django.utils import timezone
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.commissions.models import CommissionPlan, CommissionTier, SalesTarget, DealCommission
from apps.commissions.services import (
    calculate_and_record_deal_commission,
    get_commissions_dashboard_stats,
    get_sales_leaderboard,
    approve_deal_commission,
    pay_deal_commission
)
from apps.payments.models import Invoice
from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus


@pytest.mark.django_db
class TestCommissionServices:
    @pytest.fixture
    def setup_deal(self):
        agent_role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})
        manager_role, _ = Role.objects.get_or_create(name='sales_manager', defaults={'name_ar': 'مدير مبيعات'})

        agent = User.objects.create_user(username='agent1', first_name='Ahmed', password='pass')
        UserProfile.objects.get_or_create(user=agent, defaults={'role': agent_role})

        manager = User.objects.create_user(username='manager1', first_name='Mahmoud', password='pass')
        UserProfile.objects.get_or_create(user=manager, defaults={'role': manager_role})

        stage, _ = Stage.objects.get_or_create(name='Won', defaults={'name_ar': 'تم التعاقد', 'order': 10})
        lead = Lead.objects.create(full_name='Test Client', phone='0100000001', assigned_to=agent, current_stage=stage)
        project = Project.objects.create(name='Test Compound')
        unit_type = UnitType.objects.create(name='apartment_test_svc', name_ar='شقة')
        status = UnitStatus.objects.create(name='Available_svc', name_ar='متاح')
        unit = Unit.objects.create(
            project=project,
            unit_number='101',
            unit_type=unit_type,
            status=status,
            area=Decimal('150.00'),
            price=Decimal('2000000')
        )
        invoice = Invoice.objects.create(
            invoice_number='INV-TEST-001',
            lead=lead,
            unit=unit,
            unit_price=Decimal('2000000'),
            total_amount=Decimal('2000000'),
            status='active'
        )
        return {
            'agent': agent,
            'manager': manager,
            'invoice': invoice,
            'lead': lead,
        }

    def test_calculate_deal_commission(self, setup_deal):
        data = setup_deal
        invoice = data['invoice']
        plan = CommissionPlan.objects.create(
            name='Test 2%',
            calculation_type='percentage',
            default_rate=Decimal('2.00'),
            manager_override_rate=Decimal('0.50'),
            is_default=True
        )
        comm = calculate_and_record_deal_commission(invoice, plan=plan)
        assert comm is not None
        assert comm.deal_amount == Decimal('2000000')
        assert comm.agent_commission_rate == Decimal('2.00')
        assert comm.agent_commission_amount == Decimal('40000')  # 2% of 2,000,000
        assert comm.status == 'pending'

    def test_approve_and_pay_lifecycle(self, setup_deal):
        data = setup_deal
        invoice = data['invoice']
        plan = CommissionPlan.get_default_plan()
        comm = calculate_and_record_deal_commission(invoice, plan=plan)
        
        # Approve
        approve_deal_commission(comm, data['manager'])
        comm.refresh_from_db()
        assert comm.status == 'approved'
        assert comm.approved_by == data['manager']
        assert comm.approved_at is not None

        # Pay
        pay_deal_commission(comm, payment_ref='REC-12345', user=data['manager'])
        comm.refresh_from_db()
        assert comm.status == 'paid'
        assert comm.paid_by == data['manager']
        assert comm.payment_reference == 'REC-12345'
        assert comm.paid_at is not None

    def test_dashboard_stats_and_leaderboard(self, setup_deal):
        data = setup_deal
        stats = get_commissions_dashboard_stats()
        assert 'pending_amount' in stats
        assert 'approved_amount' in stats
        assert 'paid_amount' in stats

        leaderboard = get_sales_leaderboard()
        assert len(leaderboard) > 0
