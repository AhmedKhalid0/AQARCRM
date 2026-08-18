import pytest
from decimal import Decimal
from django.urls import reverse
from django.utils import timezone
from apps.projects.tests.factories import UnitFactory, ProjectFactory
from apps.leads.tests.factories import LeadFactory
from apps.payments.quotation_service import (
    calculate_quotation_data,
    generate_quotation_token,
    decode_quotation_token,
)

@pytest.mark.django_db
class TestQuotationServiceAndViews:

    def test_calculate_quotation_data_basic(self):
        project = ProjectFactory()
        unit = UnitFactory(project=project, price=Decimal('10000000'))
        lead = LeadFactory()

        data = calculate_quotation_data(
            unit=unit,
            lead=lead,
            down_payment_pct=10,
            years=5,
            interval_months=3,
            discount_pct=5,
            maintenance_pct=8,
        )

        assert data['base_price'] == Decimal('10000000')
        assert data['discount_amount'] == Decimal('500000')
        assert data['net_price'] == Decimal('9500000')
        assert data['down_payment_amount'] == Decimal('950000')
        assert data['maintenance_amount'] == Decimal('760000')
        assert data['num_installments'] == 20  # (5 * 12) / 3
        assert len(data['schedule']) == 21  # down payment + 20 installments
        assert data['schedule'][0]['type'] == 'down_payment'
        assert data['schedule'][0]['amount'] == Decimal('950000')

    def test_generate_and_decode_quotation_token(self):
        unit = UnitFactory()
        lead = LeadFactory()
        params = {'dp': 15, 'y': 7, 'im': 3}

        token = generate_quotation_token(unit.pk, lead.pk, params)
        assert token is not None

        decoded = decode_quotation_token(token)
        assert decoded is not None
        assert decoded['u'] == unit.pk
        assert decoded['l'] == lead.pk
        assert decoded['p']['dp'] == 15

    def test_unit_quotation_builder_view(self, auth_sales_client, sales_user):
        unit = UnitFactory()
        url = reverse('unit_quotation_builder', kwargs={'unit_id': unit.pk})
        response = auth_sales_client.get(url)
        assert response.status_code == 200
        assert 'unit' in response.context

    def test_unit_quotation_sheet_view(self, auth_sales_client, sales_user):
        unit = UnitFactory(price=Decimal('5000000'))
        lead = LeadFactory()
        url = reverse('unit_quotation_sheet', kwargs={'unit_id': unit.pk})
        response = auth_sales_client.get(f"{url}?lead={lead.pk}&down_payment_pct=20&years=4&interval_months=6")
        assert response.status_code == 200
        assert 'quotation' in response.context
        assert response.context['quotation']['net_price'] == Decimal('5000000')
        assert response.context['quotation']['down_payment_amount'] == Decimal('1000000')
        assert 'share_url' in response.context
        assert 'whatsapp_message' in response.context

    def test_unit_quotation_public_view(self, client):
        unit = UnitFactory(price=Decimal('6000000'))
        token = generate_quotation_token(unit.pk, params={'dp': 10, 'y': 5, 'im': 3, 'dc': 0, 'm': 8, 'del': 0})
        url = reverse('unit_quotation_public', kwargs={'token': token})
        response = client.get(url)
        assert response.status_code == 200
        assert 'quotation' in response.context
        assert response.context['quotation']['base_price'] == Decimal('6000000')

    def test_unit_quotation_pdf_download_view(self, auth_sales_client, sales_user):
        unit = UnitFactory(price=Decimal('4000000'))
        url = reverse('unit_quotation_pdf', kwargs={'unit_id': unit.pk})
        response = auth_sales_client.get(f"{url}?down_payment_pct=10&years=3&interval_months=3")
        assert response.status_code in (200, 302)
        if response.status_code == 200:
            assert response['Content-Type'] == 'application/pdf'
