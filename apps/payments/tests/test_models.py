"""Tests for Payment models — Invoice, Installment, PaymentPlanTemplate."""
import pytest
from decimal import Decimal
from datetime import date, timedelta

from apps.payments.models import (
    PaymentPlanTemplate, Invoice, Installment, InstallmentPayment,
)
from apps.leads.tests.factories import LeadFactory
from apps.projects.tests.factories import ProjectFactory, UnitFactory


@pytest.mark.django_db
class TestPaymentPlanTemplate:
    """Tests for PaymentPlanTemplate model."""

    def test_percentage_down_payment(self):
        project = ProjectFactory()
        plan = PaymentPlanTemplate.objects.create(
            project=project,
            name='Standard Plan',
            name_ar='خطة قياسية',
            down_payment_type='percentage',
            down_payment_value=Decimal('20'),
            num_installments=12,
            installment_interval_months=3,
        )
        # 20% of 1,000,000 = 200,000
        assert plan.calculate_down_payment(Decimal('1000000')) == 200000

    def test_fixed_down_payment(self):
        project = ProjectFactory()
        plan = PaymentPlanTemplate.objects.create(
            project=project,
            name='Fixed Plan',
            name_ar='خطة ثابتة',
            down_payment_type='fixed',
            down_payment_value=Decimal('150000'),
            num_installments=8,
            installment_interval_months=3,
        )
        # Fixed 150,000 regardless of total
        assert plan.calculate_down_payment(Decimal('1000000')) == 150000
        assert plan.calculate_down_payment(Decimal('500000')) == 150000

    def test_installment_amount_calculation(self):
        project = ProjectFactory()
        plan = PaymentPlanTemplate.objects.create(
            project=project,
            name='12-month Plan',
            name_ar='خطة 12 شهر',
            down_payment_type='percentage',
            down_payment_value=Decimal('20'),
            num_installments=12,
            installment_interval_months=3,
        )
        # Total: 1,000,000 | Down: 200,000 | Remaining: 800,000 | Per installment: 66,666
        installment = plan.calculate_installment_amount(Decimal('1000000'))
        assert installment == 66666  # int(800000/12) = 66666

    def test_str_representation(self):
        project = ProjectFactory(name='Palm Hills')
        plan = PaymentPlanTemplate.objects.create(
            project=project,
            name='Plan A',
            name_ar='خطة أ',
            down_payment_type='percentage',
            down_payment_value=Decimal('10'),
            num_installments=6,
        )
        assert 'Palm Hills' in str(plan)
        assert 'خطة أ' in str(plan)


@pytest.mark.django_db
class TestInvoice:
    """Tests for Invoice model."""

    def _create_invoice(self, **kwargs):
        lead = LeadFactory()
        unit = UnitFactory()
        defaults = {
            'invoice_number': Invoice.generate_invoice_number(),
            'lead': lead,
            'unit': unit,
            'unit_price': Decimal('1000000'),
            'discount_type': 'fixed',
            'discount_value': Decimal('0'),
            'total_amount': Decimal('1000000'),
            'paid_amount': Decimal('0'),
            'status': 'active',
        }
        defaults.update(kwargs)
        return Invoice.objects.create(**defaults)

    def test_invoice_creation(self):
        inv = self._create_invoice()
        assert inv.invoice_number.startswith('CON-')
        assert inv.status == 'active'
        assert inv.total_amount == Decimal('1000000')

    def test_remaining_amount(self):
        inv = self._create_invoice(
            total_amount=Decimal('1000000'),
            paid_amount=Decimal('300000'),
        )
        assert inv.remaining_amount == Decimal('700000')

    def test_is_fully_paid(self):
        inv = self._create_invoice(
            total_amount=Decimal('500000'),
            paid_amount=Decimal('500000'),
        )
        assert inv.is_fully_paid is True

    def test_is_not_fully_paid(self):
        inv = self._create_invoice(
            total_amount=Decimal('500000'),
            paid_amount=Decimal('300000'),
        )
        assert inv.is_fully_paid is False

    def test_discount_percentage(self):
        inv = self._create_invoice(
            unit_price=Decimal('1000000'),
            discount_type='percentage',
            discount_value=Decimal('10'),
        )
        assert inv.discount_amount == 100000

    def test_discount_fixed(self):
        inv = self._create_invoice(
            unit_price=Decimal('1000000'),
            discount_type='fixed',
            discount_value=Decimal('50000'),
        )
        assert inv.discount_amount == 50000

    def test_generate_invoice_number_sequential(self):
        inv1 = self._create_invoice()
        num1 = inv1.invoice_number
        num2 = Invoice.generate_invoice_number()
        # Should be sequential
        n1 = int(num1.replace('CON-', ''))
        n2 = int(num2.replace('CON-', ''))
        assert n2 == n1 + 1

    def test_recalculate_paid_from_installments(self):
        inv = self._create_invoice(
            total_amount=Decimal('1000000'),
            paid_amount=Decimal('0'),
        )
        # Create installments
        inst1 = Installment.objects.create(
            invoice=inv, installment_number=1, label='مقدم',
            amount=Decimal('200000'), paid_amount=Decimal('200000'),
            due_date=date.today(), status='paid',
        )
        inst2 = Installment.objects.create(
            invoice=inv, installment_number=2, label='قسط 1',
            amount=Decimal('100000'), paid_amount=Decimal('100000'),
            due_date=date.today() + timedelta(days=90), status='paid',
        )
        inv.recalculate_paid()
        inv.refresh_from_db()
        assert inv.paid_amount == Decimal('300000')

    def test_tolerance_auto_complete(self):
        """Test: if remaining ≤ 1 EGP, invoice auto-completes."""
        inv = self._create_invoice(
            total_amount=Decimal('100000'),
            paid_amount=Decimal('0'),
        )
        # Create installment paid 99999 (remaining = 1)
        Installment.objects.create(
            invoice=inv, installment_number=1, label='القسط الكامل',
            amount=Decimal('100000'), paid_amount=Decimal('99999'),
            due_date=date.today(), status='partial',
        )
        inv.recalculate_paid()
        inv.refresh_from_db()
        # Should auto-complete due to tolerance
        assert inv.paid_amount == Decimal('100000')
        assert inv.status == 'completed'

    def test_no_tolerance_for_larger_gap(self):
        """Test: remaining > 1 EGP does NOT auto-complete."""
        inv = self._create_invoice(
            total_amount=Decimal('100000'),
            paid_amount=Decimal('0'),
        )
        Installment.objects.create(
            invoice=inv, installment_number=1, label='القسط',
            amount=Decimal('100000'), paid_amount=Decimal('99998'),
            due_date=date.today(), status='partial',
        )
        inv.recalculate_paid()
        inv.refresh_from_db()
        assert inv.paid_amount == Decimal('99998')
        assert inv.status == 'active'  # NOT completed


@pytest.mark.django_db
class TestInstallment:
    """Tests for Installment model."""

    def _create_invoice_with_installments(self, num_installments=3):
        lead = LeadFactory()
        unit = UnitFactory()
        inv = Invoice.objects.create(
            invoice_number=Invoice.generate_invoice_number(),
            lead=lead, unit=unit,
            unit_price=Decimal('900000'),
            total_amount=Decimal('900000'),
            paid_amount=Decimal('0'),
            status='active',
        )
        installments = []
        amount_per = Decimal('300000')
        for i in range(num_installments):
            inst = Installment.objects.create(
                invoice=inv,
                installment_number=i + 1,
                label=f'قسط {i + 1}',
                amount=amount_per,
                paid_amount=Decimal('0'),
                due_date=date.today() + timedelta(days=90 * (i + 1)),
                status='pending',
            )
            installments.append(inst)
        return inv, installments

    def test_installment_creation(self):
        inv, installments = self._create_invoice_with_installments()
        assert len(installments) == 3
        assert inv.installments.count() == 3

    def test_installment_remaining(self):
        inv, installments = self._create_invoice_with_installments()
        inst = installments[0]
        assert inst.remaining == Decimal('300000')

    def test_partial_payment(self):
        inv, installments = self._create_invoice_with_installments()
        inst = installments[0]
        inst.paid_amount = Decimal('150000')
        inst.status = 'partial'
        inst.save()
        assert inst.remaining == Decimal('150000')

    def test_overdue_detection(self):
        inv, installments = self._create_invoice_with_installments()
        inst = installments[0]
        inst.due_date = date.today() - timedelta(days=10)
        inst.save()
        assert inst.is_overdue is True

    def test_not_overdue_if_paid(self):
        inv, installments = self._create_invoice_with_installments()
        inst = installments[0]
        inst.due_date = date.today() - timedelta(days=10)
        inst.status = 'paid'
        inst.paid_amount = inst.amount
        inst.save()
        assert inst.is_overdue is False
