#!/usr/bin/env python
"""
AQAR CRM - Tenant Subscription Status & Suspension Manager
Updates a tenant's subscription status to active/suspended/expired.
"""
import os
import sys
import argparse
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def set_tenant_status(slug, status='suspended', db_host='localhost', db_port=5432, db_user='postgres', db_password=''):
    slug = slug.strip().lower().replace('-', '_')
    db_name = f"aqar_{slug}"
    
    tenant_env = os.environ.copy()
    tenant_env['DJANGO_SETTINGS_MODULE'] = 'config.settings.production'
    tenant_env['DB_NAME'] = db_name
    tenant_env['DB_HOST'] = db_host
    tenant_env['DB_PORT'] = str(db_port)
    tenant_env['DB_USER'] = db_user
    tenant_env['DB_PASSWORD'] = db_password

    script = f"""
import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings.production'
django.setup()

from apps.settings_app.models import SystemSettings
settings = SystemSettings.get_settings()
settings.subscription_status = "{status}"
settings.save()
print(f"STATUS_UPDATED: {slug} -> {status}")
"""
    python_exec = sys.executable
    res = subprocess.run([python_exec, "-c", script.strip()], env=tenant_env, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"❌ Failed: {res.stderr}")
        raise RuntimeError(f"Failed to update tenant status: {res.stderr}")
    
    print(f"✅ Tenant '{slug}' status changed to '{status}'.")
    return True


def main():
    parser = argparse.ArgumentParser(description="AQAR CRM Tenant Suspension Tool")
    parser.add_argument("--slug", required=True, help="Tenant slug (e.g. alaraby)")
    parser.add_argument("--status", choices=["active", "suspended", "expired", "trial"], default="suspended")
    parser.add_argument("--db-host", default=os.getenv("DB_HOST", "localhost"))
    parser.add_argument("--db-port", type=int, default=int(os.getenv("DB_PORT", 5432)))
    parser.add_argument("--db-user", default=os.getenv("DB_USER", "postgres"))
    parser.add_argument("--db-password", default=os.getenv("DB_PASSWORD", ""))

    args = parser.parse_args()
    set_tenant_status(
        slug=args.slug,
        status=args.status,
        db_host=args.db_host,
        db_port=args.db_port,
        db_user=args.db_user,
        db_password=args.db_password
    )


if __name__ == "__main__":
    main()
