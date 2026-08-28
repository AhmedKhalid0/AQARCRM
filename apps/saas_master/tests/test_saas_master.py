"""
Tests for SaaS Master Multi-Tenant Orchestrator
"""
import pytest
from django.urls import reverse
from django.core.cache import cache
from apps.saas_master.models import Tenant, TenantBackup
from apps.settings_app.models import SubscriptionPlan


@pytest.mark.django_db
class TestTenantModels:

    def setup_method(self):
        cache.clear()
        self.plan = SubscriptionPlan.objects.create(
            name_ar="الباقة الاحترافية",
            code="pro",
            price=5500,
            ai_monthly_token_quota=2000000
        )
        self.tenant = Tenant.objects.create(
            name_ar="شركة الأهرام للتطوير العقاري",
            name_en="Al Ahram Real Estate",
            slug="ahram",
            primary_domain="ahram.aqarcrm.com",
            plan=self.plan,
            plan_code="pro",
            status="active",
            db_name="aqar_ahram",
            admin_email="admin@ahram.com",
            ai_monthly_token_quota=2000000,
            ai_tokens_used_this_month=500000,
            ai_extra_tokens_balance=100000
        )

    def test_tenant_properties(self):
        assert self.tenant.is_active is True
        assert self.tenant.total_ai_token_limit == 2100000
        assert self.tenant.ai_tokens_remaining == 1600000
        assert self.tenant.ai_usage_percent == round((500000 / 2100000) * 100, 1)
        assert self.tenant.status_color == 'success'

    def test_tenant_backup_model(self):
        backup = TenantBackup.objects.create(
            tenant=self.tenant,
            filename="aqar_ahram_backup_20260824.sql.gz",
            filepath="/backups/ahram/aqar_ahram_backup_20260824.sql.gz",
            file_size_mb=4.50,
            backup_type='manual'
        )
        assert backup.file_size_mb == 4.50
        assert "aqar_ahram" in str(backup)


@pytest.mark.django_db
class TestSaaSMasterViews:

    def setup_method(self):
        cache.clear()
        self.plan = SubscriptionPlan.objects.create(
            name_ar="الباقة المميزة",
            code="enterprise",
            price=12000,
            ai_monthly_token_quota=10000000
        )
        self.tenant = Tenant.objects.create(
            name_ar="شركة الفهد العقارية",
            slug="alfahd",
            primary_domain="alfahd.aqarcrm.com",
            plan=self.plan,
            plan_code="enterprise",
            status="active",
            db_name="aqar_alfahd",
            admin_email="admin@alfahd.com"
        )

    def test_master_dashboard_view(self, auth_client):
        response = auth_client.get(reverse('saas_master:dashboard'))
        assert response.status_code == 200
        content = response.content.decode('utf-8')
        assert "اللوحة المركزية لإدارة الشركات" in content
        assert "شركة الفهد العقارية" in content
        assert "alfahd.aqarcrm.com" in content

    def test_tenant_edit_view(self, auth_client):
        response = auth_client.get(reverse('saas_master:tenant_edit', args=[self.tenant.pk]))
        assert response.status_code == 200
        assert "شركة الفهد العقارية" in response.content.decode('utf-8')

        # POST update
        data = {
            'name_ar': 'شركة الفهد للتطوير والاستثمار',
            'primary_domain': 'alfahd.aqarcrm.com',
            'plan': self.plan.pk,
            'plan_code': 'enterprise',
            'status': 'trial',
            'admin_email': 'admin@alfahd.com',
            'ai_monthly_token_quota': 12000000,
            'ai_extra_tokens_balance': 500000,
            'storage_quota_gb': 20,
            'storage_type': 'system_shared',
            'start_date': '2026-08-24',
        }
        post_response = auth_client.post(reverse('saas_master:tenant_edit', args=[self.tenant.pk]), data)
        assert post_response.status_code == 302

        self.tenant.refresh_from_db()
        assert self.tenant.name_ar == 'شركة الفهد للتطوير والاستثمار'
        assert self.tenant.status == 'trial'
        assert self.tenant.ai_monthly_token_quota == 12000000

    def test_tenant_recharge_view(self, auth_client):
        response = auth_client.post(reverse('saas_master:tenant_recharge', args=[self.tenant.pk]), {'amount': 750000})
        assert response.status_code == 302

        self.tenant.refresh_from_db()
        assert self.tenant.ai_extra_tokens_balance == 750000
