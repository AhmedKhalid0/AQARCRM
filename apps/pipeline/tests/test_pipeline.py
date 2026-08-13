"""Tests for pipeline views — Kanban filter, lead detail popup API."""
import pytest
from decimal import Decimal

from django.urls import reverse
from apps.leads.tests.factories import LeadFactory
from apps.projects.tests.factories import ProjectFactory, UnitFactory


@pytest.mark.django_db
class TestPipelineView:
    """Tests for pipeline kanban/list view with filters."""

    def test_pipeline_requires_auth(self, client):
        url = reverse('pipeline')
        response = client.get(url)
        assert response.status_code == 302

    def test_pipeline_kanban_view(self, auth_client):
        url = reverse('pipeline')
        response = auth_client.get(url + '?view=kanban')
        assert response.status_code == 200
        assert 'kanbanBoard' in response.content.decode('utf-8')

    def test_pipeline_list_view(self, auth_client):
        url = reverse('pipeline')
        response = auth_client.get(url + '?view=list')
        assert response.status_code == 200
        content = response.content.decode('utf-8')
        assert 'قائمة' in content  # List view toggle text

    def test_pipeline_filter_by_source(self, auth_client):
        lead = LeadFactory()
        url = reverse('pipeline')
        response = auth_client.get(url + f'?source={lead.source_id}')
        assert response.status_code == 200

    def test_pipeline_filter_by_search(self, auth_client):
        lead = LeadFactory(full_name='أحمد خالد')
        url = reverse('pipeline')
        response = auth_client.get(url + '?search=أحمد')
        assert response.status_code == 200

    def test_pipeline_manager_sees_agent_filter(self, auth_client):
        """Admin users should see agent filter dropdown."""
        url = reverse('pipeline')
        response = auth_client.get(url)
        content = response.content.decode('utf-8')
        assert 'كل البائعين' in content


@pytest.mark.django_db
class TestLeadDetailAPI:
    """Tests for lead detail API (popup data)."""

    def test_api_returns_json(self, auth_client):
        lead = LeadFactory()
        url = reverse('lead_detail_api', kwargs={'pk': lead.pk})
        response = auth_client.get(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        assert response.status_code == 200
        data = response.json()
        assert data['full_name'] == lead.full_name
        assert data['phone'] == lead.phone
        assert 'stage' in data
        assert 'stage_color' in data

    def test_api_includes_activities(self, auth_client):
        lead = LeadFactory()
        url = reverse('lead_detail_api', kwargs={'pk': lead.pk})
        response = auth_client.get(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        data = response.json()
        assert 'activities' in data
        assert isinstance(data['activities'], list)

    def test_api_includes_invoices(self, auth_client):
        lead = LeadFactory()
        url = reverse('lead_detail_api', kwargs={'pk': lead.pk})
        response = auth_client.get(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        data = response.json()
        assert 'invoices' in data
        assert isinstance(data['invoices'], list)

    def test_api_includes_budget_data(self, auth_client):
        lead = LeadFactory(
            budget_min=500000, budget_max=1000000,
            monthly_income=Decimal('30000'),
        )
        url = reverse('lead_detail_api', kwargs={'pk': lead.pk})
        response = auth_client.get(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        data = response.json()
        assert data['budget_min'] == '500000.00'
        assert data['budget_max'] == '1000000.00'
        assert data['monthly_income'] == '30000'
