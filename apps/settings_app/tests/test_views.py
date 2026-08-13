import pytest
from django.urls import reverse
from apps.settings_app.models import SystemSettings
from apps.pipeline.tests.factories import StageFactory
from apps.projects.tests.factories import UnitTypeFactory
from apps.settings_app.tests.factories import LeadSourceFactory

@pytest.mark.django_db
class TestSettingsViews:
    def test_settings_dashboard_access_admin(self, auth_client):
        response = auth_client.get(reverse('settings_dashboard'))
        assert response.status_code == 200

    def test_settings_dashboard_access_sales_denied(self, auth_sales_client):
        response = auth_sales_client.get(reverse('settings_dashboard'))
        assert response.status_code == 302
        assert response.url == reverse('dashboard')

    def test_save_stage_create(self, auth_client):
        response = auth_client.post(reverse('settings_stage_add'), {
            'name': 'New Stage',
            'name_ar': 'مرحلة جديدة',
            'color': '#ffffff',
            'order': 10
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')

    def test_save_unit_type_create(self, auth_client):
        response = auth_client.post(reverse('settings_unittype_add'), {
            'name': 'villa',
            'name_ar': 'فيلا'
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')

    def test_save_lead_source_create(self, auth_client):
        response = auth_client.post(reverse('settings_leadsource_add'), {
            'name': 'website',
            'name_ar': 'موقع الكتروني'
        })
        assert response.status_code == 302
        assert response.url == reverse('settings_dashboard')
