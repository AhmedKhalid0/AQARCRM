"""
Tests for SaaS Master Multi-Tenant Orchestrator & Security Hardening
"""
import gzip
import io
import json
import tempfile
from pathlib import Path
import pytest
from unittest.mock import patch, MagicMock
from django.contrib.auth.models import User
from django.urls import reverse
from django.core.cache import cache
from apps.accounts.models import Role, UserProfile
from apps.brokers.models import BrokerCompany, BrokerEmployee
from apps.saas_master.forms import TenantCreationForm, TenantUpdateForm
from apps.saas_master.models import Tenant, TenantBackup
from apps.settings_app.models import SubscriptionPlan
from scripts.provision_tenant import (
    provision_tenant,
    validate_slug,
    validate_domain,
    validate_plan_code,
)
from scripts.backup_tenant import backup_tenant, backup_database
from scripts.suspend_tenant import set_tenant_status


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
    """
    Tests SaaS Master dashboard and mutation views.
    SaaS Master requires platform superuser privileges (`is_superuser=True`)
    and blocks external broker accounts as well as regular tenant admins.
    """

    def setup_method(self):
        cache.clear()
        self.superuser = User.objects.create_superuser(
            'platform_root', 'root@example.com', 'SuperPass123!'
        )
        admin_role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير النظام'})
        UserProfile.objects.update_or_create(user=self.superuser, defaults={'role': admin_role})

        self.plan = SubscriptionPlan.objects.create(
            name_ar="الباقة المميزة",
            code="enterprise",
            price=12000,
            ai_monthly_token_quota=10000000
        )
        self.tenant = Tenant.objects.create(
            name_ar="شركة النيل العقارية",
            slug="niledev",
            primary_domain="niledev.aqarcrm.example.com",
            plan=self.plan,
            plan_code="enterprise",
            status="active",
            db_name="aqar_niledev",
            admin_email="admin@niledev.example.com"
        )

    def test_master_dashboard_view(self, client):
        client.force_login(self.superuser)
        response = client.get(reverse('saas_master:dashboard'))
        assert response.status_code == 200
        content = response.content.decode('utf-8')
        assert "اللوحة المركزية لإدارة الشركات" in content
        assert "شركة النيل العقارية" in content
        assert "niledev.aqarcrm.example.com" in content

    def test_non_superuser_tenant_admin_denied(self, auth_client):
        """Regular tenant admin (is_superuser=False) must be blocked from SaaS Master."""
        response = auth_client.get(reverse('saas_master:dashboard'))
        assert response.status_code == 302
        assert response.url == reverse('dashboard')

    def test_external_broker_user_denied(self, client):
        """External broker user must be blocked from SaaS Master even if superuser flag were set."""
        broker_user = User.objects.create_superuser('broker_root', 'broker@example.com', 'pass123')
        broker_company = BrokerCompany.objects.create(
            name='External Broker', contact_person='Rep', phone='01000000011'
        )
        BrokerEmployee.objects.create(
            broker=broker_company, user=broker_user, full_name='Rep', phone='01000000012'
        )
        client.force_login(broker_user)
        response = client.get(reverse('saas_master:dashboard'))
        assert response.status_code == 302
        assert response.url == reverse('dashboard')

    def test_tenant_edit_view(self, client):
        client.force_login(self.superuser)
        response = client.get(reverse('saas_master:tenant_edit', args=[self.tenant.pk]))
        assert response.status_code == 200
        assert "شركة النيل العقارية" in response.content.decode('utf-8')

        # POST update
        data = {
            'name_ar': 'شركة النيل للتطوير والاستثمار',
            'primary_domain': 'niledev.aqarcrm.example.com',
            'plan': self.plan.pk,
            'plan_code': 'enterprise',
            'status': 'trial',
            'admin_email': 'admin@niledev.example.com',
            'ai_monthly_token_quota': 12000000,
            'ai_extra_tokens_balance': 500000,
            'storage_quota_gb': 20,
            'storage_type': 'system_shared',
            'start_date': '2026-08-24',
        }
        post_response = client.post(reverse('saas_master:tenant_edit', args=[self.tenant.pk]), data)
        assert post_response.status_code == 302

        self.tenant.refresh_from_db()
        assert self.tenant.name_ar == 'شركة النيل للتطوير والاستثمار'
        assert self.tenant.status == 'trial'
        assert self.tenant.ai_monthly_token_quota == 12000000

    def test_tenant_recharge_view(self, client):
        client.force_login(self.superuser)
        response = client.post(reverse('saas_master:tenant_recharge', args=[self.tenant.pk]), {'amount': 750000})
        assert response.status_code == 302

        self.tenant.refresh_from_db()
        assert self.tenant.ai_extra_tokens_balance == 750000

    def test_toggle_status_and_backup_reject_get_requests(self, client):
        """State-changing toggle/backup endpoints must enforce @require_POST (405 on GET)."""
        client.force_login(self.superuser)
        toggle_resp = client.get(reverse('saas_master:tenant_toggle_status', args=[self.tenant.pk]))
        assert toggle_resp.status_code == 405

        backup_resp = client.get(reverse('saas_master:tenant_backup', args=[self.tenant.pk]))
        assert backup_resp.status_code == 405

    def test_toggle_status_and_backup_accept_post_requests(self, client):
        client.force_login(self.superuser)
        with patch('apps.saas_master.views.TenantProvisionerService.toggle_tenant_status') as mock_toggle:
            resp = client.post(reverse('saas_master:tenant_toggle_status', args=[self.tenant.pk]))
            assert resp.status_code == 302
            mock_toggle.assert_called_once_with(self.tenant, 'suspended')

        fake_backup = MagicMock(file_size_mb=1.25)
        with patch('apps.saas_master.views.TenantProvisionerService.create_tenant_backup', return_value=fake_backup) as mock_bkp:
            resp = client.post(reverse('saas_master:tenant_backup', args=[self.tenant.pk]))
            assert resp.status_code == 302
            mock_bkp.assert_called_once_with(self.tenant, backup_type='manual')


@pytest.mark.django_db
class TestSaaSMasterFormValidation:

    @pytest.mark.parametrize('bad_slug', [
        'bad;rm -rf /',
        '../etc',
        '1digitstart',
        'a',
        'has-hyphen',
        'UPPERCASE',
        'slug with spaces',
        'slug$(id)',
    ])
    def test_creation_form_rejects_malicious_slug(self, bad_slug):
        form = TenantCreationForm(data={
            'name_ar': 'شركة اختبار',
            'slug': bad_slug,
            'primary_domain': 'valid.example.com',
            'plan_code': 'pro',
            'admin_email': 'admin@example.com',
            'ai_monthly_token_quota': 1000000,
            'storage_quota_gb': 10,
        })
        assert not form.is_valid()
        assert 'slug' in form.errors

    @pytest.mark.parametrize('bad_domain', [
        'evil.com; id',
        'bad domain.com',
        '-leadingdash.com',
        'evil.com`whoami`',
        'evil.com\nserver_name pwn',
    ])
    def test_creation_form_rejects_malicious_domain(self, bad_domain):
        form = TenantCreationForm(data={
            'name_ar': 'شركة اختبار',
            'slug': 'valid_co',
            'primary_domain': bad_domain,
            'plan_code': 'pro',
            'admin_email': 'admin@example.com',
            'ai_monthly_token_quota': 1000000,
            'storage_quota_gb': 10,
        })
        assert not form.is_valid()
        assert 'primary_domain' in form.errors


class TestProvisioningScriptsSecurity:

    @pytest.mark.parametrize('bad_slug', [
        'bad;id', 'a', '1abc', 'foo-bar', 'foo bar', '../evil', 'a' * 42, 'valid\n'
    ])
    def test_validate_slug_rejects_invalid(self, bad_slug):
        with pytest.raises(ValueError):
            validate_slug(bad_slug)

    @pytest.mark.parametrize('bad_domain', [
        '', 'evil.com; rm -rf /', '-bad.com', 'bad-.com', 'space domain.com', 'evil.com\n'
    ])
    def test_validate_domain_rejects_invalid(self, bad_domain):
        with pytest.raises(ValueError):
            validate_domain(bad_domain)

    def test_validate_plan_code_rejects_invalid(self):
        with pytest.raises(ValueError):
            validate_plan_code('pro; id')
        assert validate_plan_code('pro') == 'pro'

    def test_provision_tenant_uses_shell_false_env_json_and_redacts_password(self, capsys):
        import types
        tricky_password = 'P@ss"\';$(whoami)#123'
        tricky_name = 'شركة "الاختبار"; $(id)'
        fake_proc = MagicMock(returncode=0, stdout='OK', stderr='')

        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_conn = MagicMock()
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

        fake_psycopg2 = types.ModuleType('psycopg2')
        fake_psycopg2.connect = MagicMock(return_value=mock_conn)
        fake_sql = types.ModuleType('psycopg2.sql')
        fake_sql.SQL = MagicMock(side_effect=lambda tmpl: MagicMock(format=lambda ident: f"{tmpl}:{ident}"))
        fake_sql.Identifier = MagicMock(side_effect=lambda name: f"IDENT({name})")
        fake_ext = types.ModuleType('psycopg2.extensions')
        fake_ext.ISOLATION_LEVEL_AUTOCOMMIT = 0
        fake_psycopg2.sql = fake_sql
        fake_psycopg2.extensions = fake_ext

        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.dict('sys.modules', {
                'psycopg2': fake_psycopg2,
                'psycopg2.sql': fake_sql,
                'psycopg2.extensions': fake_ext,
            }), \
                 patch('scripts.provision_tenant.subprocess.run', return_value=fake_proc) as mock_run, \
                 patch('scripts.provision_tenant.PROJECT_ROOT', Path(tmpdir)):
                res = provision_tenant(
                    slug='acme_corp',
                    name_ar=tricky_name,
                    domain='acme.example.com',
                    plan_code='pro',
                    admin_email='admin@acme.example.com',
                    admin_password=tricky_password,
                    issue_ssl=True,
                )

        assert res['status'] == 'ready'
        # Verify parameterized SQL check and sql.Identifier usage
        mock_cursor.execute.assert_any_call(
            "SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s",
            ("aqar_acme_corp",),
        )
        fake_sql.Identifier.assert_called_once_with("aqar_acme_corp")

        # Plaintext password must NEVER be printed to stdout
        captured = capsys.readouterr()
        assert tricky_password not in captured.out
        assert '***REDACTED***' in captured.out

        # Every subprocess call must use list args and shell=False
        assert mock_run.call_count >= 4
        init_call_found = False
        certbot_call_found = False
        for call_args in mock_run.call_args_list:
            cmd = call_args.args[0]
            kwargs = call_args.kwargs
            assert isinstance(cmd, list)
            assert kwargs.get('shell') is False
            if len(cmd) >= 3 and cmd[1] == '-c':
                init_call_found = True
                # Static script must not embed raw password or company name
                assert tricky_password not in cmd[2]
                assert tricky_name not in cmd[2]
                payload = json.loads(kwargs['env']['AQAR_INIT_PAYLOAD'])
                assert payload['admin_password'] == tricky_password
                assert payload['name_ar'] == tricky_name
            if cmd[0] == 'certbot':
                certbot_call_found = True
                assert cmd == [
                    'certbot', '--nginx', '-d', 'acme.example.com',
                    '--non-interactive', '--agree-tos', '--email', 'admin@acme.example.com',
                ]

        assert init_call_found
        assert certbot_call_found

    def test_backup_tenant_rejects_injection_and_streams_without_shell(self):
        with pytest.raises(ValueError):
            backup_tenant('acme; rm -rf /')
        with pytest.raises(ValueError):
            backup_database('aqar_acme; drop db', 'acme')

        mock_proc = MagicMock()
        mock_proc.stdout = io.BytesIO(b'-- PostgreSQL dump test content\n')
        mock_proc.wait.return_value = 0

        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('scripts.backup_tenant.subprocess.Popen', return_value=mock_proc) as mock_popen, \
                 patch('scripts.backup_tenant.upload_to_cloudflare_r2', return_value=False), \
                 patch('scripts.backup_tenant.sync_to_google_drive', return_value=False):
                result = backup_tenant('acme_corp', output_dir=tmpdir)

            assert result is not None
            assert mock_popen.call_args.kwargs.get('shell') is False
            assert mock_popen.call_args.args[0] == [
                'pg_dump', '-h', 'localhost', '-p', '5432', '-U', 'postgres', 'aqar_acme_corp'
            ]
            with gzip.open(result['filepath'], 'rb') as gz:
                assert gz.read() == b'-- PostgreSQL dump test content\n'

    def test_suspend_tenant_rejects_injection_and_uses_env_json(self):
        with pytest.raises(ValueError):
            set_tenant_status('acme"; import os; #', 'suspended')
        with pytest.raises(ValueError):
            set_tenant_status('acme_corp', 'suspended"; os.system("id")')

        fake_proc = MagicMock(returncode=0, stdout='STATUS_UPDATED', stderr='')
        with patch('scripts.suspend_tenant.subprocess.run', return_value=fake_proc) as mock_run:
            assert set_tenant_status('acme_corp', 'suspended') is True

        cmd = mock_run.call_args.args[0]
        kwargs = mock_run.call_args.kwargs
        assert isinstance(cmd, list)
        assert kwargs.get('shell') is False
        payload = json.loads(kwargs['env']['AQAR_STATUS_PAYLOAD'])
        assert payload == {'slug': 'acme_corp', 'status': 'suspended'}
