#!/usr/bin/env python
"""
AQAR CRM - Automated Multi-Tenant Provisioning Engine
Creates isolated PostgreSQL database, applies migrations, seeds plans,
creates super admin, assigns subscription plan, and configures Nginx virtual host.
"""
import argparse
import json
import os
import re
import secrets
import string
import subprocess
import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

SLUG_REGEX = re.compile(r"\A[a-z][a-z0-9_]{1,40}\Z")
DOMAIN_REGEX = re.compile(
    r"\A[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*\Z"
)
ALLOWED_PLAN_CODES = frozenset({"starter", "pro", "enterprise", "custom"})
_SAFE_EMAIL_RE = re.compile(r"\A[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\Z")
_SAFE_HOST_RE = re.compile(r"\A[a-zA-Z0-9._:-]{1,253}\Z")
_SAFE_DB_USER_RE = re.compile(r"\A[a-zA-Z0-9_.-]{1,63}\Z")

INIT_TENANT_SCRIPT = """
import json
import os
import django

os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings.production'
django.setup()

from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.settings_app.models import SubscriptionPlan, SystemSettings

payload = json.loads(os.environ['AQAR_INIT_PAYLOAD'])

# 1. Update System Settings
settings_obj = SystemSettings.get_settings()
settings_obj.company_name = payload['name_ar']
plan = (
    SubscriptionPlan.objects.filter(code=payload['plan_code']).first()
    or SubscriptionPlan.objects.filter(code='pro').first()
)
if plan:
    settings_obj.subscription_plan = plan
    settings_obj.ai_monthly_token_quota = plan.ai_monthly_token_quota
settings_obj.subscription_status = 'active'
settings_obj.save()

# 2. Create Super Admin User
admin_user, _ = User.objects.get_or_create(
    username=payload['admin_email'],
    defaults={
        'email': payload['admin_email'],
        'first_name': payload['admin_name'],
        'is_staff': True,
        'is_superuser': True,
    },
)
admin_user.set_password(payload['admin_password'])
admin_user.save()

admin_role, _ = Role.objects.get_or_create(
    name='admin',
    defaults={'name_ar': 'مدير النظام'},
)
profile, _ = UserProfile.objects.get_or_create(
    user=admin_user,
    defaults={'role': admin_role},
)
profile.role = admin_role
profile.save()

print(f"SUPERADMIN_CREATED: {admin_user.username}")
""".strip()


def validate_slug(slug):
    """Validates tenant slug against strict lowercase alphanumeric/underscore pattern."""
    if not isinstance(slug, str) or not SLUG_REGEX.fullmatch(slug):
        raise ValueError(
            f"Invalid tenant slug '{slug}'. Must match ^[a-z][a-z0-9_]{{1,40}}$."
        )
    return slug


def validate_domain(domain):
    """Validates tenant domain/hostname against strict RFC hostname pattern."""
    if (
        not isinstance(domain, str)
        or not domain
        or len(domain) > 253
        or not DOMAIN_REGEX.fullmatch(domain)
    ):
        raise ValueError(f"Invalid tenant domain '{domain}'.")
    return domain


def validate_plan_code(plan_code):
    """Validates subscription plan code against explicit allowlist."""
    if not isinstance(plan_code, str) or plan_code not in ALLOWED_PLAN_CODES:
        raise ValueError(
            f"Invalid plan_code '{plan_code}'. Must be one of: {sorted(ALLOWED_PLAN_CODES)}."
        )
    return plan_code


def validate_email(email):
    """Validates email address and prevents CLI option injection."""
    if (
        not isinstance(email, str)
        or len(email) > 254
        or email.startswith("-")
        or not _SAFE_EMAIL_RE.fullmatch(email)
    ):
        raise ValueError(f"Invalid email address '{email}'.")
    return email


def validate_db_connection_params(db_host, db_port, db_user):
    """Validates database connection arguments to prevent argument injection."""
    if (
        not isinstance(db_host, str)
        or not db_host
        or db_host.startswith("-")
        or not _SAFE_HOST_RE.fullmatch(db_host)
    ):
        raise ValueError(f"Invalid database host '{db_host}'.")
    try:
        port_int = int(db_port)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid database port '{db_port}'.") from exc
    if not (1 <= port_int <= 65535):
        raise ValueError(f"Database port out of range: {port_int}.")
    if (
        not isinstance(db_user, str)
        or not db_user
        or db_user.startswith("-")
        or not _SAFE_DB_USER_RE.fullmatch(db_user)
    ):
        raise ValueError(f"Invalid database user '{db_user}'.")
    return db_host, port_int, db_user


def generate_secure_password(length=14):
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def execute_cmd(cmd_list, env=None, check=True):
    """Executes an argv command list safely with shell=False."""
    if not isinstance(cmd_list, (list, tuple)) or not cmd_list:
        raise ValueError("execute_cmd requires a non-empty list of command arguments.")
    cmd_args = [str(arg) for arg in cmd_list]
    print(f"--> Running: {cmd_args[0]} ({len(cmd_args) - 1} args)")
    res = subprocess.run(
        cmd_args,
        shell=False,
        env=env or os.environ.copy(),
        capture_output=True,
        text=True,
    )
    if check and res.returncode != 0:
        print(f"Error output:\n{res.stderr}")
        raise RuntimeError(f"Command failed with code {res.returncode}: {cmd_args[0]}")
    return res.stdout.strip()


def provision_tenant(slug, name_ar, domain, plan_code='pro', admin_email=None, admin_password=None,
                     admin_name="مدير النظام", db_host='localhost', db_port=5432,
                     db_user='postgres', db_password='', issue_ssl=False):
    """
    Provisions a new isolated tenant instance with strict input validation
    and zero shell/SQL/code injection vectors.
    """
    slug = validate_slug(slug)
    domain = validate_domain(domain)
    plan_code = validate_plan_code(plan_code)
    db_host, db_port, db_user = validate_db_connection_params(db_host, db_port, db_user)

    db_name = f"aqar_{slug}"
    admin_email = validate_email(admin_email or f"admin@{slug}.aqarcrm.com")
    admin_password = admin_password or generate_secure_password()

    print("\n========================================================")
    print(f"🚀 [AQAR CRM SaaS] Provisioning Tenant: '{name_ar}' ({slug})")
    print(f"🌐 Domain: {domain}")
    print(f"🗄️ Database: {db_name}")
    print(f"💎 Plan: {plan_code.upper()}")
    print("========================================================\n")

    # Step 1: Create Isolated PostgreSQL Database (Parameterized & Identifier-Escaped)
    print(f"1. Creating isolated PostgreSQL database '{db_name}'...")
    try:
        import psycopg2
        from psycopg2 import sql
        from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

        conn = psycopg2.connect(
            dbname="postgres",
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port,
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s",
                    (db_name,),
                )
                exists = cursor.fetchone()
                if not exists:
                    cursor.execute(
                        sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(
                            sql.Identifier(db_name)
                        )
                    )
                    print(f"   [OK] Database '{db_name}' created successfully.")
                else:
                    print(f"   [INFO] Database '{db_name}' already exists. Re-using.")
        finally:
            conn.close()
    except ImportError:
        print("   [WARN] psycopg2 not installed; falling back to psql CLI.")
        psql_env = os.environ.copy()
        if db_password:
            psql_env["PGPASSWORD"] = str(db_password)
        execute_cmd(
            [
                "psql",
                "-h", db_host,
                "-p", str(db_port),
                "-U", db_user,
                "-d", "postgres",
                "-c", f'CREATE DATABASE "{db_name}" ENCODING \'UTF8\';',
            ],
            env=psql_env,
            check=False,
        )
    except Exception as e:
        print(f"   [ERROR] Failed to connect/create database: {e}")
        raise

    # Step 2: Apply Migrations on the new database
    print(f"\n2. Applying migrations to '{db_name}'...")
    tenant_env = os.environ.copy()
    tenant_env['DJANGO_SETTINGS_MODULE'] = 'config.settings.production'
    tenant_env['DB_NAME'] = db_name
    tenant_env['DB_HOST'] = db_host
    tenant_env['DB_PORT'] = str(db_port)
    tenant_env['DB_USER'] = db_user
    tenant_env['DB_PASSWORD'] = str(db_password)

    python_exec = sys.executable
    manage_py = str(PROJECT_ROOT / "manage.py")
    execute_cmd([python_exec, manage_py, "migrate", "--noinput"], env=tenant_env)
    print("   [OK] Migrations applied.")

    # Step 3: Seed Default SaaS Subscription Plans
    print("\n3. Seeding default subscription plans...")
    execute_cmd([python_exec, manage_py, "seed_default_plans"], env=tenant_env)

    # Step 4: Configure Company Settings & Create Super Admin (Data passed via JSON env var)
    print("\n4. Initializing company settings and super admin account...")
    init_env = tenant_env.copy()
    init_env['AQAR_INIT_PAYLOAD'] = json.dumps({
        'name_ar': str(name_ar),
        'plan_code': plan_code,
        'admin_email': admin_email,
        'admin_name': str(admin_name),
        'admin_password': str(admin_password),
    })
    execute_cmd([python_exec, "-c", INIT_TENANT_SCRIPT], env=init_env)
    print("   [OK] Company settings initialized and admin user created.")

    # Step 5: Generate Nginx Virtual Host Configuration
    print(f"\n5. Generating Nginx configuration for '{domain}'...")
    nginx_template_path = PROJECT_ROOT / "nginx" / "templates" / "tenant.conf.template"
    nginx_conf_dir = (PROJECT_ROOT / "nginx" / "conf.d").resolve()
    nginx_output_path = (nginx_conf_dir / f"{slug}.conf").resolve()
    if not nginx_output_path.is_relative_to(nginx_conf_dir):
        raise ValueError(f"Unsafe Nginx output path for slug '{slug}'.")

    if nginx_template_path.exists():
        template_content = nginx_template_path.read_text(encoding="utf-8")
        conf_content = template_content.replace("{{ TENANT_SLUG }}", slug)
        conf_content = conf_content.replace("{{ TENANT_DOMAIN }}", domain)
        conf_content = conf_content.replace("{{ UPSTREAM_SERVER }}", "django_app")

        nginx_output_path.parent.mkdir(parents=True, exist_ok=True)
        nginx_output_path.write_text(conf_content, encoding="utf-8")
        print(f"   [OK] Nginx config written to: {nginx_output_path}")
    else:
        print(f"   [WARN] Nginx template not found at {nginx_template_path}")

    # Step 6: Issue SSL Certificate via Certbot (if requested)
    if issue_ssl:
        print(f"\n6. Issuing SSL Certificate for '{domain}' via Certbot...")
        ssl_cmd = [
            "certbot",
            "--nginx",
            "-d",
            domain,
            "--non-interactive",
            "--agree-tos",
            "--email",
            admin_email,
        ]
        execute_cmd(ssl_cmd, check=False)

    print("\n========================================================")
    print(f"✅ [SUCCESS] Tenant '{name_ar}' is READY!")
    print(f"🌐 Access URL: http://{domain} (or https://{domain})")
    print(f"👤 Admin Email: {admin_email}")
    print("🔑 Admin Password: ***REDACTED***")
    print(f"🗄️ Database Name: {db_name}")
    print(f"💎 Subscription Plan: {plan_code.upper()}")
    print("========================================================\n")

    return {
        "slug": slug,
        "name_ar": name_ar,
        "domain": domain,
        "db_name": db_name,
        "plan_code": plan_code,
        "admin_email": admin_email,
        "admin_password": admin_password,
        "status": "ready",
    }


def main():
    parser = argparse.ArgumentParser(description="AQAR CRM Automated Tenant Provisioner")
    parser.add_argument("--slug", required=True, help="Unique company slug (e.g. alaraby)")
    parser.add_argument("--name", required=True, help="Company Arabic name (e.g. شركة العربي للعقارات)")
    parser.add_argument("--domain", required=True, help="Domain or subdomain (e.g. alaraby.aqarcrm.com)")
    parser.add_argument("--plan", default="pro", choices=["starter", "pro", "enterprise", "custom"], help="SaaS Plan code")
    parser.add_argument("--admin-email", help="Super admin email")
    parser.add_argument("--admin-password", help="Super admin password (randomized if omitted)")
    parser.add_argument("--db-host", default=os.getenv("DB_HOST", "localhost"), help="PostgreSQL host")
    parser.add_argument("--db-port", type=int, default=int(os.getenv("DB_PORT", 5432)), help="PostgreSQL port")
    parser.add_argument("--db-user", default=os.getenv("DB_USER", "postgres"), help="PostgreSQL user")
    parser.add_argument("--db-password", default=os.getenv("DB_PASSWORD", ""), help="PostgreSQL password")
    parser.add_argument("--ssl", action="store_true", help="Automatically request SSL cert via Certbot")

    args = parser.parse_args()

    try:
        provision_tenant(
            slug=args.slug,
            name_ar=args.name,
            domain=args.domain,
            plan_code=args.plan,
            admin_email=args.admin_email,
            admin_password=args.admin_password,
            db_host=args.db_host,
            db_port=args.db_port,
            db_user=args.db_user,
            db_password=args.db_password,
            issue_ssl=args.ssl,
        )
    except Exception as e:
        print(f"\n❌ [ERROR] Tenant provisioning failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
