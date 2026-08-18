"""Tests for Audit Log Views."""
import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from auditlog.models import LogEntry
from apps.projects.models import Project, Unit, UnitType, UnitStatus

User = get_user_model()


@pytest.mark.django_db
class TestAuditLogViews:
    def test_audit_log_requires_auth(self, client):
        url = reverse('audit_log')
        response = client.get(url)
        assert response.status_code == 302

    def test_audit_log_accessible_by_admin(self, client, admin_user):
        client.force_login(admin_user)
        url = reverse('audit_log')
        response = client.get(url)
        assert response.status_code == 200
        assert 'سجل التغييرات' in response.content.decode('utf-8')

    def test_audit_log_human_readable_rendering(self, client, admin_user):
        client.force_login(admin_user)
        
        # Create a log entry with dict changes
        from django.contrib.contenttypes.models import ContentType
        ct = ContentType.objects.get_for_model(User)
        entry = LogEntry.objects.create(
            actor=admin_user,
            content_type=ct,
            object_id=admin_user.id,
            object_repr=str(admin_user),
            action=1, # Update
            changes='{"first_name": ["قديم", "جديد"], "price": [1000000, 1500000]}'
        )

        url = reverse('audit_log')
        response = client.get(url)
        assert response.status_code == 200
        content = response.content.decode('utf-8')
        assert 'الاسم الأول' in content
        assert '1,500,000 ج.م' in content
