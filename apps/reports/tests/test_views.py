import pytest
from django.urls import reverse
from apps.leads.tests.factories import LeadFactory

@pytest.mark.django_db
class TestReportsViews:

    def test_dashboard_access_admin(self, auth_client):
        response = auth_client.get(reverse('reports_dashboard'))
        assert response.status_code == 200
        assert 'total_leads' in response.context

    def test_dashboard_access_sales_denied(self, auth_sales_client):
        response = auth_sales_client.get(reverse('reports_dashboard'))
        # View returns a custom unauthorized.html template rather than redirecting, which is a 200 HTTP status but for unauthorized.
        assert response.status_code == 200
        assert 'reports/unauthorized.html' in [t.name for t in response.templates]

    def test_reports_export_access_admin(self, auth_client):
        response = auth_client.get(reverse('reports_export'))
        assert response.status_code == 200
        assert response['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

    def test_reports_export_access_sales_denied(self, auth_sales_client):
        response = auth_sales_client.get(reverse('reports_export'))
        assert response.status_code == 403
