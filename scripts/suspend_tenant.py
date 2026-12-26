#!/usr/bin/env python
"""
AQAR CRM - Tenant Subscription Status & Suspension Manager
Updates a tenant's subscription status to active/suspended/expired/trial.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SLUG_REGEX = re.compile(r"\A[a-z][a-z0-9_]{1,40}\Z")
ALLOWED_STATUSES = frozenset({"active", "suspended", "expired", "trial"})
_SAFE_HOST_RE = re.compile(r"\A[a-zA-Z0-9._:-]{1,253}\Z")
_SAFE_DB_USER_RE = re.compile(r"\A[a-zA-Z0-9_.-]{1,63}\Z")

UPDATE_STATUS_SCRIPT = """
import json
import os
import django

os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings.production'
django.setup()

from apps.settings_app.models import SystemSettings

payload = json.loads(os.environ['AQAR_STATUS_PAYLOAD'])
settings_obj = SystemSettings.get_settings()
settings_obj.subscription_status = payload['status']
settings_obj.save()
print(f"STATUS_UPDATED: {payload['slug']} -> {payload['status']}")
""".strip()


def validate_slug(slug):
    if not isinstance(slug, str) or not SLUG_REGEX.fullmatch(slug):
        raise ValueError(
            f"Invalid tenant slug '{slug}'. Must match ^[a-z][a-z0-9_]{{1,40}}$."
        )
    return slug


def validate_status(status):
    if not isinstance(status, str) or status not in ALLOWED_STATUSES:
        raise ValueError(
            f"Invalid tenant status '{status}'. Must be one of: {sorted(ALLOWED_STATUSES)}."
        )
    return status


def set_tenant_status(slug, status='suspended', db_host='localhost', db_port=5432, db_user='postgres', db_password=''):
    slug = validate_slug(slug)
    status = validate_status(status)
    if (
        not isinstance(db_host, str)
        or not db_host
        or db_host.startswith("-")
        or not _SAFE_HOST_RE.fullmatch(db_host)
    ):
        raise ValueError(f"Invalid database host '{db_host}'.")
    port_int = int(db_port)
    if not (1 <= port_int <= 65535):
        raise ValueError(f"Database port out of range: {port_int}.")
    if (
        not isinstance(db_user, str)
        or not db_user
        or db_user.startswith("-")
        or not _SAFE_DB_USER_RE.fullmatch(db_user)
    ):
        raise ValueError(f"Invalid database user '{db_user}'.")

    db_name = f"aqar_{slug}"

    tenant_env = os.environ.copy()
    tenant_env['DJANGO_SETTINGS_MODULE'] = 'config.settings.production'
    tenant_env['DB_NAME'] = db_name
    tenant_env['DB_HOST'] = db_host
    tenant_env['DB_PORT'] = str(port_int)
    tenant_env['DB_USER'] = db_user
    tenant_env['DB_PASSWORD'] = str(db_password)
    tenant_env['AQAR_STATUS_PAYLOAD'] = json.dumps({
        'slug': slug,
        'status': status,
    })

    python_exec = sys.executable
    res = subprocess.run(
        [python_exec, "-c", UPDATE_STATUS_SCRIPT],
        env=tenant_env,
        shell=False,
        capture_output=True,
        text=True,
    )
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
        db_password=args.db_password,
    )


if __name__ == "__main__":
    main()
