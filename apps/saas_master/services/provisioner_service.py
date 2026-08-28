"""
AQAR CRM - SaaS Master Provisioner Service
Handles programmatic creation, backup, and status management for tenants.
"""
import os
import sys
from pathlib import Path
from ..models import Tenant, TenantBackup
from scripts.provision_tenant import provision_tenant as raw_provision_tenant
from scripts.backup_tenant import backup_tenant as raw_backup_tenant
from scripts.suspend_tenant import set_tenant_status as raw_set_tenant_status


class TenantProvisionerService:

    @staticmethod
    def provision_new_tenant(name_ar, slug, primary_domain, plan_code='pro',
                             admin_email=None, admin_password=None, admin_name="مدير النظام",
                             custom_domain=None, name_en="", contact_person="",
                             contact_phone="", ai_monthly_quota=2000000, storage_quota_gb=10, notes="",
                             issue_ssl=False, plan=None):
        """
        Orchestrates full tenant provisioning: database, migrations, admin, and saves Tenant model.
        """
        slug = slug.strip().lower().replace('-', '_').replace(' ', '_')
        db_name = f"aqar_{slug}"

        # 1. Run physical provisioning (PostgreSQL DB, migrations, seed plans, admin, Nginx)
        db_host = os.getenv("DB_HOST", "localhost")
        db_port = int(os.getenv("DB_PORT", 5432))
        db_user = os.getenv("DB_USER", "postgres")
        db_password = os.getenv("DB_PASSWORD", "")

        provision_result = raw_provision_tenant(
            slug=slug,
            name_ar=name_ar,
            domain=primary_domain,
            plan_code=plan_code,
            admin_email=admin_email,
            admin_password=admin_password,
            admin_name=admin_name,
            db_host=db_host,
            db_port=db_port,
            db_user=db_user,
            db_password=db_password,
            issue_ssl=issue_ssl
        )

        # 2. Record Tenant in Master Catalog Database
        tenant, _ = Tenant.objects.update_or_create(
            slug=slug,
            defaults={
                'name_ar': name_ar,
                'name_en': name_en,
                'primary_domain': primary_domain,
                'custom_domain': custom_domain,
                'plan': plan,
                'plan_code': plan_code,
                'status': 'active',
                'db_name': db_name,
                'admin_email': provision_result['admin_email'],
                'contact_person': contact_person,
                'contact_phone': contact_phone,
                'ai_monthly_token_quota': ai_monthly_quota,
                'storage_quota_gb': storage_quota_gb or 10,
                'notes': notes,
            }
        )

        return tenant, provision_result

    @staticmethod
    def create_tenant_backup(tenant, backup_type='manual'):
        """Creates a standalone database backup for the given tenant."""
        db_host = os.getenv("DB_HOST", "localhost")
        db_port = int(os.getenv("DB_PORT", 5432))
        db_user = os.getenv("DB_USER", "postgres")
        db_password = os.getenv("DB_PASSWORD", "")

        res = raw_backup_tenant(
            slug=tenant.slug,
            db_host=db_host,
            db_port=db_port,
            db_user=db_user,
            db_password=db_password
        )

        backup_record = TenantBackup.objects.create(
            tenant=tenant,
            filename=res['filename'],
            filepath=res['filepath'],
            file_size_mb=res['size_mb'],
            backup_type=backup_type
        )
        return backup_record

    @staticmethod
    def toggle_tenant_status(tenant, new_status):
        """Suspends or activates a tenant."""
        db_host = os.getenv("DB_HOST", "localhost")
        db_port = int(os.getenv("DB_PORT", 5432))
        db_user = os.getenv("DB_USER", "postgres")
        db_password = os.getenv("DB_PASSWORD", "")

        raw_set_tenant_status(
            slug=tenant.slug,
            status=new_status,
            db_host=db_host,
            db_port=db_port,
            db_user=db_user,
            db_password=db_password
        )

        tenant.status = new_status
        tenant.save(update_fields=['status', 'updated_at'])
        return tenant
