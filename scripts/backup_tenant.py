#!/usr/bin/env python
"""
AQAR CRM - Automated Tenant & Multi-Tenant Backup Engine
Exports and compresses PostgreSQL databases to secure timestamped .sql.gz files.
Optionally uploads backups directly to Cloudflare R2 and syncs with Google Drive.
"""
import os
import sys
import argparse
import subprocess
from datetime import datetime
from pathlib import Path
from decouple import config

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def upload_to_cloudflare_r2(local_filepath, r2_key_name):
    """
    Uploads a backup file to Cloudflare R2 via S3 compatible API (boto3).
    """
    r2_endpoint = os.getenv("R2_ENDPOINT_URL") or config("R2_ENDPOINT_URL", default="")
    r2_access_key = os.getenv("R2_ACCESS_KEY_ID") or config("R2_ACCESS_KEY_ID", default="")
    r2_secret_key = os.getenv("R2_SECRET_ACCESS_KEY") or config("R2_SECRET_ACCESS_KEY", default="")
    r2_bucket = os.getenv("R2_BUCKET_NAME") or config("R2_BUCKET_NAME", default="")

    if not (r2_endpoint and r2_access_key and r2_secret_key and r2_bucket):
        print("ℹ️  [Cloudflare R2] Skipping upload: R2 credentials not fully configured in environment.")
        return False

    try:
        import boto3
        from botocore.config import Config

        print(f"☁️  [Cloudflare R2] Uploading '{local_filepath.name}' to bucket '{r2_bucket}'...")
        s3 = boto3.client(
            's3',
            endpoint_url=r2_endpoint,
            aws_access_key_id=r2_access_key,
            aws_secret_access_key=r2_secret_key,
            config=Config(signature_version='s3v4')
        )
        s3.upload_file(str(local_filepath), r2_bucket, r2_key_name)
        print(f"✅ [Cloudflare R2] Successfully uploaded to: {r2_key_name}")
        return True
    except Exception as e:
        print(f"⚠️  [Cloudflare R2] Upload failed: {e}")
        return False


def sync_to_google_drive(local_filepath, gdrive_folder="AQARCRM_Backups"):
    """
    Syncs backup file to Google Drive using rclone (if configured on host server).
    """
    rclone_remote = os.getenv("GDRIVE_RCLONE_REMOTE", "gdrive")
    check_rclone = subprocess.run(["which", "rclone"], capture_output=True, text=True)
    if check_rclone.returncode != 0:
        return False

    print(f"📁 [Google Drive] Syncing '{local_filepath.name}' to '{rclone_remote}:{gdrive_folder}'...")
    cmd = ["rclone", "copy", str(local_filepath), f"{rclone_remote}:{gdrive_folder}"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0:
        print(f"✅ [Google Drive] Successfully synced to Google Drive.")
        return True
    else:
        print(f"⚠️  [Google Drive] Sync failed: {res.stderr}")
        return False


def backup_database(db_name, label, db_host='localhost', db_port=5432, db_user='postgres', db_password='', output_dir=None):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = Path(output_dir) if output_dir else (PROJECT_ROOT / "backups" / label)
    backup_dir.mkdir(parents=True, exist_ok=True)
    
    backup_filename = f"{db_name}_backup_{timestamp}.sql.gz"
    backup_filepath = backup_dir / backup_filename

    print(f"\n📦 [AQAR CRM] Starting backup for '{label}' (Database: {db_name})...")
    
    env = os.environ.copy()
    if db_password:
        env['PGPASSWORD'] = db_password

    dump_cmd = f"pg_dump -h {db_host} -p {db_port} -U {db_user} {db_name} | gzip > \"{backup_filepath}\""
    res = subprocess.run(dump_cmd, shell=True, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"❌ Backup failed for {db_name}: {res.stderr}")
        return None
        
    size_mb = round(backup_filepath.stat().st_size / (1024 * 1024), 2)
    print(f"✅ Backup created successfully: {backup_filepath} ({size_mb} MB)")
    
    # Upload to Cloudflare R2
    r2_key = f"backups/{label}/{backup_filename}"
    upload_to_cloudflare_r2(backup_filepath, r2_key)

    # Sync to Google Drive
    sync_to_google_drive(backup_filepath, f"AQARCRM_Backups/{label}")

    return {
        "slug": label,
        "filename": backup_filename,
        "filepath": str(backup_filepath),
        "size_mb": size_mb,
        "created_at": timestamp
    }


def backup_tenant(slug, db_host='localhost', db_port=5432, db_user='postgres', db_password='', output_dir=None):
    """Convenience wrapper for tenant backups."""
    slug = slug.strip().lower().replace('-', '_')
    db_name = f"aqar_{slug}"
    return backup_database(db_name, slug, db_host, db_port, db_user, db_password, output_dir)



def backup_all_tenants(db_host, db_port, db_user, db_password, output_dir=None):
    print("🚀 [AQAR CRM] Starting full automated multi-tenant backup...")
    
    # 1. Backup Master Database
    master_db = os.getenv("DB_NAME", "aqar_master")
    backup_database(master_db, "master", db_host, db_port, db_user, db_password, output_dir)

    # 2. Query all tenant databases from master Tenant model if django is setup
    try:
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.production')
        import django
        django.setup()
        from apps.saas_master.models import Tenant
        tenants = Tenant.objects.filter(status__in=['active', 'trial'])
        print(f"📋 Found {tenants.count()} active tenant companies to backup.")
        for tenant in tenants:
            backup_database(tenant.db_name, tenant.slug, db_host, db_port, db_user, db_password, output_dir)
    except Exception as e:
        print(f"ℹ️ Could not query tenants via Django ORM ({e}), dumping entire PostgreSQL cluster...")
        # Fallback to pg_dumpall
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        cluster_backup_dir = Path(output_dir) if output_dir else (PROJECT_ROOT / "backups" / "cluster")
        cluster_backup_dir.mkdir(parents=True, exist_ok=True)
        cluster_file = cluster_backup_dir / f"postgres_cluster_backup_{timestamp}.sql.gz"
        env = os.environ.copy()
        if db_password:
            env['PGPASSWORD'] = db_password
        subprocess.run(f"pg_dumpall -h {db_host} -p {db_port} -U {db_user} | gzip > \"{cluster_file}\"", shell=True, env=env)
        upload_to_cloudflare_r2(cluster_file, f"backups/cluster/{cluster_file.name}")
        sync_to_google_drive(cluster_file, "AQARCRM_Backups/cluster")


def main():
    parser = argparse.ArgumentParser(description="AQAR CRM Tenant Database Backup Tool")
    parser.add_argument("--slug", help="Specific Tenant slug (e.g. alaraby)")
    parser.add_argument("--all", action="store_true", help="Backup master DB and all active tenants")
    parser.add_argument("--db-host", default=os.getenv("DB_HOST", "localhost"))
    parser.add_argument("--db-port", type=int, default=int(os.getenv("DB_PORT", 5432)))
    parser.add_argument("--db-user", default=os.getenv("DB_USER", "postgres"))
    parser.add_argument("--db-password", default=os.getenv("DB_PASSWORD", ""))
    parser.add_argument("--output-dir", help="Destination backup directory")

    args = parser.parse_args()
    if args.all:
        backup_all_tenants(args.db_host, args.db_port, args.db_user, args.db_password, args.output_dir)
    elif args.slug:
        slug = args.slug.strip().lower().replace('-', '_')
        db_name = f"aqar_{slug}"
        backup_database(db_name, slug, args.db_host, args.db_port, args.db_user, args.db_password, args.output_dir)
    else:
        print("❌ Please specify either --slug <tenant_slug> or --all")
        sys.exit(1)


if __name__ == "__main__":
    main()
