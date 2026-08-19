"""
Tests for AQAR CRM Progressive Web App (PWA) configuration and endpoints.
"""
import json
import pytest
from django.urls import reverse
from django.test import Client

@pytest.mark.django_db
class TestPWAConfiguration:

    def test_pwa_manifest_endpoint(self, client: Client):
        """اختبار مسار manifest.json والتأكد من بيانات التطبيق والترويسات"""
        url = reverse('pwa_manifest')
        response = client.get(url)

        assert response.status_code == 200
        assert 'manifest+json' in response['Content-Type'] or 'application/json' in response['Content-Type']
        
        data = json.loads(response.content.decode('utf-8'))
        assert data['id'] == 'aqar-crm-pwa-app'
        assert data['short_name'] == 'عقار CRM'
        assert data['display'] == 'standalone'
        assert data['dir'] == 'rtl'
        assert len(data['icons']) >= 8
        assert len(data['shortcuts']) >= 4

    def test_pwa_service_worker_endpoint(self, client: Client):
        """اختبار مسار Service Worker والتأكد من إذن الـ Scope الكامل"""
        url = reverse('pwa_sw')
        response = client.get(url)

        assert response.status_code == 200
        assert 'javascript' in response['Content-Type']
        assert response.headers.get('Service-Worker-Allowed') == '/'
        
        content = response.content.decode('utf-8')
        assert 'CACHE_VERSION' in content
        assert 'offline' in content.lower()

    def test_pwa_offline_page_endpoint(self, client: Client):
        """اختبار شاشة عدم الاتصال بالإنترنت"""
        url = reverse('pwa_offline')
        response = client.get(url)

        assert response.status_code == 200
        content = response.content.decode('utf-8')
        assert 'غير متصل بالإنترنت' in content
        assert 'إعادة المحاولة' in content

    def test_base_template_contains_pwa_tags(self, client: Client):
        """اختبار احتواء القالب الأساسي على وسوم PWA وروابط التثبيت"""
        from django.contrib.auth.models import User
        from apps.accounts.models import Role, UserProfile

        user = User.objects.create_user(username='pwa_user', password='password123')
        role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير'})
        UserProfile.objects.create(user=user, role=role)

        client.force_login(user)
        response = client.get(reverse('dashboard'))

        assert response.status_code == 200
        content = response.content.decode('utf-8')
        assert 'rel="manifest"' in content
        assert '/manifest.json' in content
        assert 'apple-mobile-web-app-capable' in content
        assert 'pwa.js' in content
        assert 'installPWA' in content
