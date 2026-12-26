#!/usr/bin/env python
"""
AQAR CRM - Automated Tenant & Multi-Tenant Backup Engine
Exports and compresses PostgreSQL databases to secure timestamped .sql.gz files.
Optionally uploads backups directly to Cloudflare R2 and syncs with Google Drive.
"""
import argparse
import gzip
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from decouple import config

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SAFE_IDENTIFIER_RE = re.compile(r"\A[a-zA-Z0-9_]{1,63}\Z")
SLUG_REGEX = re.compile(r"\A[a-z][a-z0-9_]{1,40}\Z")
_SAFE_HOST_RE = re.compile(r"\A[a-zA-Z0-9._:-]{1,253}\Z")
_SAFE_DB_USER_RE = re.compile(r"\A[a-zA-Z0-9_.-]{1,63}\Z")
_SAFE_RCLONE_REMOTE_RE = re.compile(r"\A[a-zA-Z0-9_-]{1,64}\Z")


def validate_identifier(value, field_name="identifier"):
    """Validates a PostgreSQL database name or backup label against ^[a-zA-Z0-9_]+$."""
    if not isinstance(value, str) or not SAFE_IDENTIFIER_RE.fullmatch(value):
        raise ValueError(
            f"Invalid {field_name} '{value}'. Must match ^[a-zA-Z0-9_]{{1,63}}$."
        )
    return value


def validate_slug(slug):
    """Validates tenant slug against ^[a-z][a-z0-9_]{1,40}$."""
    if not isinstance(slug, str) or not SLUG_REGEX.fullmatch(slug):
        raise ValueError(
            f"Invalid tenant slug '{slug}'. Must match ^[a-z][a-z0-9_]{{1,40}}$."
        )
    return slug


def _validate_db_params(db_host, db_port, db_user):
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


def _stream_pg_command_to_gzip(cmd_args, output_filepath, env):
    """
    Executes pg_dump / pg_dumpall with shell=False and streams stdout directly
    into gzip.open() to avoid shell piping and command injection.
    """
    with tempfile.TemporaryFile() as stderr_tmp:
        proc = subprocess.Popen(
            cmd_args,
            stdout=subprocess.PIPE,
            stderr=stderr_tmp,
            env=env,
            shell=False,
        )
        try:
            with gzip.open(output_filepath, "wb") as gz_file:
                if proc.stdout is not None:
                    shutil.copyfileobj(proc.stdout, gz_file, length=64 * 1024)
        finally:
            if proc.stdout is not None:
                proc.stdout.close()
        returncode = proc.wait()
        stderr_tmp.seek(0)
        stderr_text = stderr_tmp.read().decode("utf-8", errors="replace")

    if returncode != 0 and Path(output_filepath).exists():
        Path(output_filepath).unlink()
    return returncode, stderr_text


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
    if not _SAFE_RCLONE_REMOTE_RE.fullmatch(rclone_remote):
        print(f"⚠️  [Google Drive] Skipping sync: invalid rclone remote name '{rclone_remote}'.")
        return False

    rclone_bin = shutil.which("rclone")
    if not rclone_bin:
        return False

    print(f"📁 [Google Drive] Syncing '{local_filepath.name}' to '{rclone_remote}:{gdrive_folder}'...")
    cmd = [rclone_bin, "copy", str(local_filepath), f"{rclone_remote}:{gdrive_folder}"]
    res = subprocess.run(cmd, shell=False, capture_output=True, text=True)
    if res.returncode == 0:
        print("✅ [Google Drive] Successfully synced to Google Drive.")
        return True
    else:
        print(f"⚠️  [Google Drive] Sync failed: {res.stderr}")
        return False


def backup_database(db_name, label, db_host='localhost', db_port=5432, db_user='postgres', db_password='', output_dir=None):
    db_name = validate_identifier(db_name, "db_name")
    label = validate_identifier(label, "label")
    db_host, db_port, db_user = _validate_db_params(db_host, db_port, db_user)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = Path(output_dir) if output_dir else (PROJECT_ROOT / "backups" / label)
    backup_dir.mkdir(parents=True, exist_ok=True)

    backup_filename = f"{db_name}_backup_{timestamp}.sql.gz"
    backup_filepath = backup_dir / backup_filename

    print(f"\n📦 [AQAR CRM] Starting backup for '{label}' (Database: {db_name})...")

    env = os.environ.copy()
    if db_password:
        env['PGPASSWORD'] = str(db_password)

    dump_cmd = [
        "pg_dump",
        "-h", db_host,
        "-p", str(db_port),
        "-U", db_user,
        db_name,
    ]
    returncode, stderr_text = _stream_pg_command_to_gzip(dump_cmd, backup_filepath, env)
    if returncode != 0:
        print(f"❌ Backup failed for {db_name}: {stderr_text}")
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
        "created_at": timestamp,
    }


def backup_tenant(slug, db_host='localhost', db_port=5432, db_user='postgres', db_password='', output_dir=None):
    """Convenience wrapper for tenant backups with strict slug validation."""
    slug = validate_slug(slug)
    db_name = f"aqar_{slug}"
    return backup_database(db_name, slug, db_host, db_port, db_user, db_password, output_dir)


def backup_all_tenants(db_host, db_port, db_user, db_password, output_dir=None):
    db_host, db_port, db_user = _validate_db_params(db_host, db_port, db_user)
    print("🚀 [AQAR CRM] Starting full automated multi-tenant backup...")

    # 1. Backup Master Database
    master_db = validate_identifier(os.getenv("DB_NAME", "aqar_master"), "master_db")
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
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        cluster_backup_dir = Path(output_dir) if output_dir else (PROJECT_ROOT / "backups" / "cluster")
        cluster_backup_dir.mkdir(parents=True, exist_ok=True)
        cluster_file = cluster_backup_dir / f"postgres_cluster_backup_{timestamp}.sql.gz"
        env = os.environ.copy()
        if db_password:
            env['PGPASSWORD'] = str(db_password)
        dumpall_cmd = [
            "pg_dumpall",
            "-h", db_host,
            "-p", str(db_port),
            "-U", db_user,
        ]
        returncode, stderr_text = _stream_pg_command_to_gzip(dumpall_cmd, cluster_file, env)
        if returncode != 0:
            print(f"❌ Cluster backup failed: {stderr_text}")
            return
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
        backup_tenant(args.slug, args.db_host, args.db_port, args.db_user, args.db_password, args.output_dir)
    else:
        print("❌ Please specify either --slug <tenant_slug> or --all")
        sys.exit(1)


if __name__ == "__main__":
    main()
