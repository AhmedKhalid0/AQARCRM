"""Test factories for payments app."""
import factory
from decimal import Decimal
from datetime import date, timedelta

from apps.payments.models import (
    PaymentPlanTemplate, Invoice, Installment,
    PaymentStatus, PaymentType,
)
from apps.accounts.tests.factories import UserFactory


class PaymentPlanTemplateFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentPlanTemplate

    name = factory.Sequence(lambda n: f'Plan {n}')
    name_ar = factory.Sequence(lambda n: f'خطة {n}')
    down_payment_type = 'percentage'
    down_payment_value = Decimal('20')
    num_installments = 12
    installment_interval_months = 3
    is_active = True


class InvoiceFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Invoice

    invoice_number = factory.Sequence(lambda n: f'INV-{n:05d}')
    unit_price = Decimal('1000000')
    discount_type = 'fixed'
    discount_value = Decimal('0')
    total_amount = Decimal('1000000')
    paid_amount = Decimal('0')
    status = 'active'


class InstallmentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Installment

    installment_number = factory.Sequence(lambda n: n)
    label = factory.Sequence(lambda n: f'قسط {n}')
    amount = Decimal('50000')
    paid_amount = Decimal('0')
    due_date = factory.LazyFunction(lambda: date.today() + timedelta(days=30))
    status = 'pending'
