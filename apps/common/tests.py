"""
Tests for Cloudflare R2 Dynamic Storage Backend, Quota Verification, and Role-Gated Media Access.
"""
import pytest
from io import BytesIO
from unittest.mock import patch, MagicMock
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth.models import User
from apps.common.storage import CloudflareR2Storage, StorageQuotaExceededError
from apps.saas_master.models import Tenant
from apps.accounts.models import UserProfile, Role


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
        role, _ = Role.objects.get_or_create(name='broker_agent', defaults={'name_ar': 'وكيل بروكر'})
        UserProfile.objects.create(user=self.regular_user, role=role)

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
