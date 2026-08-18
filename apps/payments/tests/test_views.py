"""Tests for payment views — invoice CRUD, installment collection, payment recording."""
import pytest
from decimal import Decimal
from datetime import date, timedelta

from django.urls import reverse
from apps.payments.models import Invoice, Installment, PaymentPlanTemplate
from apps.leads.tests.factories import LeadFactory
from apps.projects.tests.factories import ProjectFactory, UnitFactory, UnitStatusFactory


@pytest.mark.django_db
class TestInvoiceViews:
    """Tests for invoice creation and management views."""

    def test_invoice_list_requires_auth(self, client):
        url = reverse('invoice_list')
        response = client.get(url)
        assert response.status_code == 302  # Redirect to login

    def test_invoice_list_accessible(self, auth_client):
        url = reverse('invoice_list')
        response = auth_client.get(url)
        assert response.status_code == 200

    def test_invoice_create_page(self, auth_client):
        url = reverse('invoice_create')
        response = auth_client.get(url)
        assert response.status_code == 200

    def test_invoice_create_with_unit_param(self, auth_client):
        unit = UnitFactory()
        url = f"{reverse('invoice_create')}?unit={unit.pk}&price={unit.price}"
        response = auth_client.get(url)
        assert response.status_code == 200

    def test_api_unit_info_returns_payment_plans(self, auth_client):
        project = ProjectFactory()
        unit = UnitFactory(project=project, price=Decimal('2000000'))
        plan = PaymentPlanTemplate.objects.create(
            project=project,
            name='5-Year Plan',
            name_ar='خطة 5 سنوات',
            down_payment_type='percentage',
            down_payment_value=Decimal('10'),
            num_installments=20,
            installment_interval_months=3,
            interest_type='simple',
            interest_rate=Decimal('5.0'),
            is_active=True
        )
        url = reverse('api_unit_info', kwargs={'unit_id': unit.pk})
        response = auth_client.get(url)
        assert response.status_code == 200
        data = response.json()
        assert data['unit_price'] == 2000000.0
        assert data['project_id'] == project.pk
        assert len(data['payment_plans']) == 1
        assert data['payment_plans'][0]['name_ar'] == 'خطة 5 سنوات'
        assert data['payment_plans'][0]['interest_type'] == 'simple'
        assert data['payment_plans'][0]['interest_rate'] == 5.0

    def test_invoice_create_post_with_installments(self, auth_client, admin_user):
        lead = LeadFactory(assigned_to=admin_user, created_by=admin_user)
        unit = UnitFactory(price=Decimal('1000000'))
        url = reverse('invoice_create')
        contract_d = date.today() - timedelta(days=2)
        post_data = {
            'unit': unit.pk,
            'lead': lead.pk,
            'contract_date': str(contract_d),
            'unit_price': '1000000',
            'discount_type': 'percentage',
            'discount_value': '10',
            'total_amount': '900000',
            'status': 'draft',
            'payment_method_choice': 'template',
            'markup_type': 'simple',
            'markup_value': '0',
            'interest_rate': '0',
            'inst_label[]': ['مقدم تعاقد', 'قسط 1', 'قسط 2'],
            'inst_amount[]': ['90000', '405000', '405000'],
            'inst_date[]': [str(contract_d), str(contract_d + timedelta(days=90)), str(contract_d + timedelta(days=180))],
        }
        response = auth_client.post(url, data=post_data)
        assert response.status_code == 302
        invoice = Invoice.objects.filter(unit=unit, lead=lead).first()
        assert invoice is not None
        assert invoice.total_amount == Decimal('900000')
        assert invoice.contract_date == contract_d
        assert invoice.installments.count() == 3

    def test_invoice_detail_url_resolves(self, admin_user):
        lead = LeadFactory(assigned_to=admin_user, created_by=admin_user)
        unit = UnitFactory()
        inv = Invoice.objects.create(
            invoice_number='INV-99999',
            lead=lead, unit=unit,
            unit_price=Decimal('1000000'),
            total_amount=Decimal('1000000'),
            status='active',
            created_by=admin_user,
        )
        url = reverse('invoice_detail', kwargs={'pk': inv.pk})
        assert url == f'/contracts/{inv.pk}/'


@pytest.mark.django_db
class TestInstallmentCollection:
    """Tests for installment collection view."""

    def test_collection_page_accessible(self, auth_client):
        url = reverse('installment_collection')
        response = auth_client.get(url)
        assert response.status_code == 200

    def test_collection_returns_200_with_data(self, auth_client, admin_user):
        lead = LeadFactory(assigned_to=admin_user, created_by=admin_user)
        unit = UnitFactory()
        inv = Invoice.objects.create(
            invoice_number='INV-00100',
            lead=lead, unit=unit,
            unit_price=Decimal('600000'),
            total_amount=Decimal('600000'),
            status='active',
            created_by=admin_user,
        )
        Installment.objects.create(
            invoice=inv,
            installment_number=1,
            label='قسط 1',
            amount=Decimal('100000'),
            due_date=date.today() + timedelta(days=15),
            status='pending',
        )
        url = reverse('installment_collection')
        response = auth_client.get(url)
        assert response.status_code == 200


@pytest.mark.django_db
class TestPaymentURLs:
    """Tests to verify payment URL accessibility."""

    def test_invoice_list_url_resolves(self):
        url = reverse('invoice_list')
        assert url is not None

    def test_invoice_create_url_resolves(self):
        url = reverse('invoice_create')
        assert url is not None

    def test_installment_collection_url_resolves(self):
        url = reverse('installment_collection')
        assert url is not None
