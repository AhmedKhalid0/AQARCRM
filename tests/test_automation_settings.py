"""
Unit and Integration Tests for Automation Settings UI & Views.
"""
import pytest
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.settings_app.models import SystemSettings


@pytest.fixture
def admin_client(client, db):
    user = User.objects.create_user(username='admin_ui_tester', password='password123')
    role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير'})
    UserProfile.objects.create(user=user, role=role)
    client.force_login(user)
    return client


@pytest.mark.django_db
class TestAutomationSettingsViews:
    """Test settings views for automation governance."""

    def test_settings_dashboard_contains_automation_tab(self, admin_client):
        """Test settings dashboard includes the Celery & Automation tab."""
        response = admin_client.get(reverse('settings_dashboard'))
        assert response.status_code == 200
        assert 'periodic_tasks' in response.context
        assert 'automation_form' in response.context
        assert 'tab-automation' in response.content.decode('utf-8')

    def test_save_automation_settings_view(self, admin_client):
        """Test saving automation settings updates SystemSettings and Celery Beat."""
        data = {
            'auto_activity_reminder_client_enabled': 'on',
            'auto_activity_reminder_agent_enabled': 'on',
            'activity_reminder_minutes_before': '45',
            'auto_installment_reminder_client_enabled': 'on',
            'installment_reminder_days_before': '5',
            'auto_overdue_installment_enabled': 'on',
            'auto_cheque_maturity_alert_enabled': 'on',
            'cheque_alert_days_before': '4',
            'auto_stale_lead_alert_enabled': 'on',
            'stale_lead_days': '7',
            'auto_match_client_requests_enabled': 'on',
            'auto_notification_cleanup_enabled': 'on',
            'notification_cleanup_days': '90',
        }
        response = admin_client.post(reverse('settings_automation_save'), data)
        assert response.status_code == 302

        sys_settings = SystemSettings.get_settings()
        assert sys_settings.auto_activity_reminder_client_enabled is True
        assert sys_settings.activity_reminder_minutes_before == 45
        assert sys_settings.installment_reminder_days_before == 5
        assert sys_settings.notification_cleanup_days == 90

    def test_trigger_celery_task_ajax(self, admin_client):
        """Test instant task trigger AJAX endpoint."""
        response = admin_client.post(reverse('settings_automation_trigger', kwargs={'task_key': 'stale_leads'}))
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'success'
        assert 'task_key' in data
