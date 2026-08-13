"""Backup & Restore — Full system backup and restore for AQAR CRM."""
import os
import shutil
import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path
from django.conf import settings


BACKUP_DIR = os.path.join(settings.BASE_DIR, 'backups')
MAX_BACKUPS = 5


def ensure_backup_dir():
    os.makedirs(BACKUP_DIR, exist_ok=True)


def create_backup():
    """Create a full backup (database + media) as a ZIP file."""
    ensure_backup_dir()

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_name = f'aqar_backup_{timestamp}'
    zip_path = os.path.join(BACKUP_DIR, f'{backup_name}.zip')

    db_path = settings.DATABASES['default'].get('NAME', '')

    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        # Backup database
        if db_path and os.path.exists(db_path):
            # Create a safe copy of SQLite database
            db_backup_path = os.path.join(BACKUP_DIR, f'{backup_name}.db')
            conn = sqlite3.connect(db_path)
            backup_conn = sqlite3.connect(db_backup_path)
            conn.backup(backup_conn)
            backup_conn.close()
            conn.close()

            zf.write(db_backup_path, 'db.sqlite3')
            os.remove(db_backup_path)

        # Backup media files
        media_root = settings.MEDIA_ROOT
        if media_root and os.path.exists(media_root):
            for root, dirs, files in os.walk(media_root):
                for f in files:
                    full_path = os.path.join(root, f)
                    arc_name = os.path.join('media', os.path.relpath(full_path, media_root))
                    zf.write(full_path, arc_name)

    # Cleanup old backups — keep only last MAX_BACKUPS
    cleanup_old_backups()

    return zip_path


def restore_backup(zip_file):
    """Restore from a backup ZIP file."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        # Extract ZIP
        with zipfile.ZipFile(zip_file, 'r') as zf:
            zf.extractall(tmpdir)

        # Restore database
        db_backup = os.path.join(tmpdir, 'db.sqlite3')
        if os.path.exists(db_backup):
            db_path = settings.DATABASES['default'].get('NAME', '')
            if db_path:
                shutil.copy2(db_backup, db_path)

        # Restore media
        media_backup = os.path.join(tmpdir, 'media')
        if os.path.exists(media_backup):
            media_root = settings.MEDIA_ROOT
            if media_root:
                # Merge media files (don't delete existing)
                for root, dirs, files in os.walk(media_backup):
                    for f in files:
                        src = os.path.join(root, f)
                        rel = os.path.relpath(src, media_backup)
                        dst = os.path.join(media_root, rel)
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        shutil.copy2(src, dst)

    return True


def get_backup_list():
    """List available backups sorted by date (newest first)."""
    ensure_backup_dir()
    backups = []
    for f in sorted(Path(BACKUP_DIR).glob('aqar_backup_*.zip'), reverse=True):
        stat = f.stat()
        backups.append({
            'name': f.name,
            'path': str(f),
            'size': stat.st_size,
            'size_mb': round(stat.st_size / (1024 * 1024), 2),
            'created': datetime.fromtimestamp(stat.st_mtime),
        })
    return backups


def cleanup_old_backups():
    """Keep only the last MAX_BACKUPS backups."""
    ensure_backup_dir()
    backups = sorted(Path(BACKUP_DIR).glob('aqar_backup_*.zip'), reverse=True)
    for old in backups[MAX_BACKUPS:]:
        old.unlink()


def delete_backup(filename):
    """Delete a specific backup file."""
    filepath = os.path.join(BACKUP_DIR, filename)
    if os.path.exists(filepath) and filename.startswith('aqar_backup_'):
        os.remove(filepath)
        return True
    return False
