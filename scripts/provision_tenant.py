#!/usr/bin/env python
"""
AQAR CRM - Automated Multi-Tenant Provisioning Engine
Creates isolated PostgreSQL database, applies migrations, seeds plans,
creates super admin, assigns subscription plan, and configures Nginx virtual host.
"""
import os
import sys
import argparse
import secrets
import string
import subprocess
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


def generate_secure_password(length=14):
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def execute_cmd(cmd, env=None, check=True):
    print(f"--> Running: {cmd}")
    res = subprocess.run(cmd, shell=True, env=env or os.environ.copy(), capture_output=True, text=True)
    if check and res.returncode != 0:
        print(f"Error output:\n{res.stderr}")
        raise RuntimeError(f"Command failed with code {res.returncode}: {cmd}")
    return res.stdout.strip()


def provision_tenant(slug, name_ar, domain, plan_code='pro', admin_email=None, admin_password=None,
                     admin_name="مدير النظام", db_host='localhost', db_port=5432,
                     db_user='postgres', db_password='', issue_ssl=False):
    """
    Provisions a new isolated tenant instance.
    """
    slug = slug.strip().lower().replace('-', '_').replace(' ', '_')
    db_name = f"aqar_{slug}"
    admin_email = admin_email or f"admin@{slug}.aqarcrm.com"
    admin_password = admin_password or generate_secure_password()
    
    print(f"\n========================================================")
    print(f"🚀 [AQAR CRM SaaS] Provisioning Tenant: '{name_ar}' ({slug})")
    print(f"🌐 Domain: {domain}")
    print(f"🗄️ Database: {db_name}")
    print(f"💎 Plan: {plan_code.upper()}")
    print(f"========================================================\n")

    # Step 1: Create Isolated PostgreSQL Database
    print(f"1. Creating isolated PostgreSQL database '{db_name}'...")
    try:
        import psycopg2
        from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
        conn = psycopg2.connect(
            dbname="postgres",
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT 1 FROM pg_catalog.pg_database WHERE datname = '{db_name}'")
            exists = cursor.fetchone()
            if not exists:
                cursor.execute(f'CREATE DATABASE "{db_name}" ENCODING "UTF8"')
                print(f"   [OK] Database '{db_name}' created successfully.")
            else:
                print(f"   [INFO] Database '{db_name}' already exists. Re-using.")
        conn.close()
    except Exception as e:
        print(f"   [ERROR] Failed to connect/create database: {e}")
        # Fallback to shell psql if psycopg2 isn't available
        execute_cmd(f'psql -h {db_host} -U {db_user} -c "CREATE DATABASE \\"{db_name}\\";"', check=False)

    # Step 2: Apply Migrations on the new database
    print(f"\n2. Applying migrations to '{db_name}'...")
    tenant_env = os.environ.copy()
    tenant_env['DJANGO_SETTINGS_MODULE'] = 'config.settings.production'
    tenant_env['DB_NAME'] = db_name
    tenant_env['DB_HOST'] = db_host
    tenant_env['DB_PORT'] = str(db_port)
    tenant_env['DB_USER'] = db_user
    tenant_env['DB_PASSWORD'] = db_password

    # Run manage.py migrate
    python_exec = sys.executable
    execute_cmd(f'"{python_exec}" manage.py migrate --noinput', env=tenant_env)
    print("   [OK] Migrations applied.")

    # Step 3: Seed Default SaaS Subscription Plans
    print(f"\n3. Seeding default subscription plans...")
    execute_cmd(f'"{python_exec}" manage.py seed_default_plans', env=tenant_env)

    # Step 4: Configure Company Settings & Create Super Admin
    print(f"\n4. Initializing company settings and super admin account...")
    init_script = f"""
import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings.production'
django.setup()

from django.contrib.auth.models import User
from apps.accounts.models import UserProfile
from apps.settings_app.models import SystemSettings, SubscriptionPlan

# 1. Update System Settings
settings = SystemSettings.get_settings()
settings.company_name = "{name_ar}"
plan = SubscriptionPlan.objects.filter(code="{plan_code}").first() or SubscriptionPlan.objects.filter(code="pro").first()
if plan:
    settings.subscription_plan = plan
    settings.ai_monthly_token_quota = plan.ai_monthly_token_quota
settings.subscription_status = "active"
settings.save()

# 2. Create Super Admin User
admin_user, created = User.objects.get_or_create(username="{admin_email}", defaults={{
    "email": "{admin_email}",
    "first_name": "{admin_name}",
    "is_staff": True,
    "is_superuser": True
}})
admin_user.set_password("{admin_password}")
admin_user.save()

profile, _ = UserProfile.objects.get_or_create(user=admin_user, defaults={{"role": "admin"}})
profile.role = "admin"
profile.save()

print(f"SUPERADMIN_CREATED: {{admin_user.username}}")
"""
    execute_cmd(f'"{python_exec}" -c "{init_script.strip()}"', env=tenant_env)
    print("   [OK] Company settings initialized and admin user created.")

    # Step 5: Generate Nginx Virtual Host Configuration
    print(f"\n5. Generating Nginx configuration for '{domain}'...")
    nginx_template_path = PROJECT_ROOT / "nginx" / "templates" / "tenant.conf.template"
    nginx_output_path = PROJECT_ROOT / "nginx" / "conf.d" / f"{slug}.conf"
    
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
        ssl_cmd = f"certbot --nginx -d {domain} --non-interactive --agree-tos --email {admin_email}"
        execute_cmd(ssl_cmd, check=False)

    print(f"\n========================================================")
    print(f"✅ [SUCCESS] Tenant '{name_ar}' is READY!")
    print(f"🌐 Access URL: http://{domain} (or https://{domain})")
    print(f"👤 Admin Email: {admin_email}")
    print(f"🔑 Admin Password: {admin_password}")
    print(f"🗄️ Database Name: {db_name}")
    print(f"💎 Subscription Plan: {plan_code.upper()}")
    print(f"========================================================\n")

    return {
        "slug": slug,
        "name_ar": name_ar,
        "domain": domain,
        "db_name": db_name,
        "plan_code": plan_code,
        "admin_email": admin_email,
        "admin_password": admin_password,
        "status": "ready"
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
            issue_ssl=args.ssl
        )
    except Exception as e:
        print(f"\n❌ [ERROR] Tenant provisioning failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
