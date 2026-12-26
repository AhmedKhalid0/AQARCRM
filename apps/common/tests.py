"""
Tests for Cloudflare R2 Dynamic Storage Backend, Quota Verification, and Role-Gated Media Access.
"""
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from django.urls import reverse
from django.core.exceptions import SuspiciousFileOperation
from django.contrib.auth.models import User
from apps.common.storage import CloudflareR2Storage, StorageQuotaExceededError
from apps.saas_master.models import Tenant
from apps.accounts.models import UserProfile, Role
from apps.brokers.models import BrokerCompany, BrokerEmployee


@pytest.mark.django_db
class TestCloudflareR2Storage:

    def setup_method(self):
        self.tenant = Tenant.objects.create(
            name_ar="شركة النور العقارية",
            slug="alnoor",
            primary_domain="alnoor.aqarcrm.com",
            db_name="aqar_alnoor",
            admin_email="admin@alnoor.com",
            storage_quota_gb=5,
            storage_used_bytes=100 * 1024 * 1024,  # 100 MB used
            storage_files_count=10,
            storage_type='system_shared'
        )
        self.storage = CloudflareR2Storage()

    def test_storage_properties(self):
        assert self.tenant.storage_quota_bytes == 5 * 1024 * 1024 * 1024
        assert self.tenant.storage_used_mb == 100.0
        assert self.tenant.storage_used_gb == 0.098
        assert self.tenant.storage_usage_percent == round((100 * 1024 * 1024 / (5 * 1024 * 1024 * 1024)) * 100, 1)
        assert self.tenant.has_storage_quota_available(1024) is True

    def test_quota_exceeded_check(self):
        # Set used bytes to quota limit
        self.tenant.storage_used_bytes = 5 * 1024 * 1024 * 1024
        self.tenant.save()

        assert self.tenant.has_storage_quota_available(1024 * 1024) is False

    def test_isolated_key_prefix(self):
        key = self.storage.get_isolated_key("contracts/2026/contract_1.pdf", tenant=self.tenant)
        assert key == "tenants/alnoor/contracts/2026/contract_1.pdf"

        # If already isolated
        key2 = self.storage.get_isolated_key("tenants/alnoor/contracts/2026/contract_1.pdf", tenant=self.tenant)
        assert key2 == "tenants/alnoor/contracts/2026/contract_1.pdf"

    def test_isolated_key_rejects_path_traversal(self):
        with pytest.raises(SuspiciousFileOperation):
            self.storage.get_isolated_key("../../.env", tenant=self.tenant)
        with pytest.raises(SuspiciousFileOperation):
            self.storage.get_isolated_key("contracts/../../../etc/passwd", tenant=self.tenant)
        with pytest.raises(SuspiciousFileOperation):
            self.storage.get_isolated_key("contracts/doc.pdf\x00.png", tenant=self.tenant)

    def test_byos_custom_credentials(self):
        self.tenant.storage_type = 'custom_company_r2'
        self.tenant.r2_account_id = 'cf_account_123'
        self.tenant.r2_access_key_id = 'r2_key_abc'
        self.tenant.r2_secret_access_key = 'r2_secret_xyz'
        self.tenant.r2_bucket_name = 'alnoor-private-bucket'
        self.tenant.save()

        creds = self.storage.get_credentials(self.tenant)
        assert creds['is_custom'] is True
        assert creds['bucket_name'] == 'alnoor-private-bucket'
        assert creds['endpoint_url'] == 'https://cf_account_123.r2.cloudflarestorage.com'

    @patch('apps.common.storage.CloudflareR2Storage.get_client')
    @patch('apps.common.storage.CloudflareR2Storage.is_r2_active', return_value=True)
    def test_presigned_url_generation(self, mock_active, mock_get_client):
        mock_s3 = MagicMock()
        mock_s3.generate_presigned_url.return_value = 'https://r2.cloudflarestorage.com/aqar-media/file.pdf?sig=123'
        mock_get_client.return_value = mock_s3

        url = self.storage.generate_presigned_url("contracts/contract.pdf", tenant=self.tenant)
        assert "sig=123" in url
        mock_s3.generate_presigned_url.assert_called_once()

    def test_url_method_returns_secure_media_path(self):
        with patch.object(self.storage, 'is_r2_active', return_value=True):
            url = self.storage.url("contracts/2026/contract_55.pdf")
            assert url == "/media/secure/contracts/2026/contract_55.pdf"


@pytest.mark.django_db
class TestSecureMediaView:

    def setup_method(self):
        self.admin_user = User.objects.create_superuser('admin_sec', 'admin_sec@example.com', 'pass123')
        self.regular_user = User.objects.create_user('emp_sec', 'emp_sec@example.com', 'pass123')
        role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})
        UserProfile.objects.create(user=self.regular_user, role=role)

        # Create an external broker user (even if given an admin profile, must still be blocked!)
        self.broker_user = User.objects.create_user('broker_sec', 'broker_sec@example.com', 'pass123')
        admin_role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير النظام'})
        UserProfile.objects.create(user=self.broker_user, role=admin_role)
        self.broker_company = BrokerCompany.objects.create(
            name='External Brokers Co',
            contact_person='Agent',
            phone='01000000001',
        )
        BrokerEmployee.objects.create(
            broker=self.broker_company,
            user=self.broker_user,
            full_name='External Broker Agent',
            phone='01000000002',
        )

        self.tenant = Tenant.objects.create(
            name_ar="شركة النور",
            slug="alnoor",
            primary_domain="alnoor.example.com",
            db_name="aqar_alnoor",
            admin_email="admin@alnoor.example.com",
        )

    def test_anonymous_user_redirected(self, client):
        response = client.get('/media/secure/contracts/2026/contract_1.pdf')
        assert response.status_code == 302
        assert '/login/' in response.url

    def test_admin_user_access(self, client):
        client.force_login(self.admin_user)
        with patch('apps.common.storage.CloudflareR2Storage.is_r2_active', return_value=True), \
             patch('apps.common.storage.CloudflareR2Storage.generate_presigned_url', return_value='https://r2.presigned.url/doc.pdf'):
            response = client.get('/media/secure/contracts/2026/contract_1.pdf')
            assert response.status_code == 302
            assert response.url == 'https://r2.presigned.url/doc.pdf'

    @pytest.mark.parametrize('malicious_path', [
        '../../.env',
        '..%2F..%2F.env',
        'contracts/../../../.env',
        '..\\..\\.env',
        'profiles/avatar.png%00.jpg',
        '/etc/passwd',
        'C:/Windows/win.ini',
    ])
    def test_path_traversal_blocked(self, client, malicious_path):
        client.force_login(self.admin_user)
        response = client.get(f'/media/secure/{malicious_path}')
        assert response.status_code in (403, 404)

    def test_local_fallback_serves_valid_file_and_blocks_missing(self, client, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            settings.MEDIA_ROOT = str(tmp_path)
            valid_dir = tmp_path / 'profiles'
            valid_dir.mkdir(parents=True, exist_ok=True)
            valid_file = valid_dir / 'avatar.txt'
            valid_file.write_text('hello-avatar', encoding='utf-8')

            client.force_login(self.regular_user)
            with patch('apps.common.storage.CloudflareR2Storage.is_r2_active', return_value=False):
                ok_resp = client.get('/media/secure/profiles/avatar.txt')
                assert ok_resp.status_code == 200
                body = b''.join(ok_resp.streaming_content)
                ok_resp.close()
                assert body == b'hello-avatar'

                missing_resp = client.get('/media/secure/profiles/does_not_exist.txt')
                assert missing_resp.status_code == 404

    def test_cross_tenant_blocked_fail_closed_when_tenant_is_none(self, client):
        """Even when get_current_tenant() returns None, non-superusers MUST get 403 on tenants/<slug>/..."""
        client.force_login(self.regular_user)
        with patch('apps.common.views.get_current_tenant', return_value=None), \
             patch('apps.common.storage.CloudflareR2Storage.is_r2_active', return_value=True), \
             patch('apps.common.storage.CloudflareR2Storage.generate_presigned_url', return_value='https://r2.presigned.url/leak.pdf'):
            response = client.get('/media/secure/tenants/other_co/profiles/avatar.png')
            assert response.status_code == 403

    def test_cross_tenant_blocked_for_different_tenant(self, client):
        client.force_login(self.regular_user)
        with patch('apps.common.views.get_current_tenant', return_value=self.tenant), \
             patch('apps.common.storage.CloudflareR2Storage.is_r2_active', return_value=True), \
             patch('apps.common.storage.CloudflareR2Storage.generate_presigned_url', return_value='https://r2.presigned.url/doc.pdf'):
            # Different tenant -> 403
            resp_other = client.get('/media/secure/tenants/other_co/profiles/avatar.png')
            assert resp_other.status_code == 403

            # Same tenant public profile -> allowed
            resp_same = client.get('/media/secure/tenants/alnoor/profiles/avatar.png')
            assert resp_same.status_code == 302

    def test_superuser_can_access_tenant_file(self, client):
        client.force_login(self.admin_user)
        with patch('apps.common.views.get_current_tenant', return_value=None), \
             patch('apps.common.storage.CloudflareR2Storage.is_r2_active', return_value=True), \
             patch('apps.common.storage.CloudflareR2Storage.generate_presigned_url', return_value='https://r2.presigned.url/admin.pdf'):
            response = client.get('/media/secure/tenants/other_co/contracts/c1.pdf')
            assert response.status_code == 302

    @pytest.mark.parametrize('restricted_path', [
        'contracts/2026/contract_1.pdf',
        'generated_pdfs/offer_12.pdf',
        'voip_recordings/call_99.mp3',
        'recordings/call_100.wav',
        'cheques/slip_5.png',
        'lead_documents/national_id.pdf',
        'projects/images/contracts/bypass_attempt.pdf',
    ])
    def test_external_broker_blocked_from_sensitive_documents(self, client, restricted_path):
        client.force_login(self.broker_user)
        with patch('apps.common.storage.CloudflareR2Storage.is_r2_active', return_value=True), \
             patch('apps.common.storage.CloudflareR2Storage.generate_presigned_url', return_value='https://r2.presigned.url/secret.pdf'):
            response = client.get(f'/media/secure/{restricted_path}')
            assert response.status_code == 403

    def test_external_broker_allowed_project_images(self, client):
        client.force_login(self.broker_user)
        with patch('apps.common.storage.CloudflareR2Storage.is_r2_active', return_value=True), \
             patch('apps.common.storage.CloudflareR2Storage.generate_presigned_url', return_value='https://r2.presigned.url/proj.jpg'):
            response = client.get('/media/secure/projects/images/unit_1.jpg')
            assert response.status_code == 302


@pytest.mark.django_db
class TestTenantStorageQuotaViews:

    def setup_method(self):
        self.admin_user = User.objects.create_superuser('saas_admin', 'saas_admin@example.com', 'pass123')
        self.tenant = Tenant.objects.create(
            name_ar="شركة النيل",
            slug="nile",
            primary_domain="nile.aqarcrm.com",
            db_name="aqar_nile",
            admin_email="admin@nile.com",
            storage_quota_gb=10
        )

    def test_update_storage_quota_view(self, client):
        client.force_login(self.admin_user)
        response = client.post(
            reverse('saas_master:tenant_update_storage', args=[self.tenant.pk]),
            {'storage_quota_gb': 50}
        )
        assert response.status_code == 302
        self.tenant.refresh_from_db()
        assert self.tenant.storage_quota_gb == 50
