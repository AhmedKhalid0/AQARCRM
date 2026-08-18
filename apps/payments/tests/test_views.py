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
