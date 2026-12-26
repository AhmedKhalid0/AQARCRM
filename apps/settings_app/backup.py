"""Backup & Restore — Full system backup and restore for AQAR CRM."""
import os
import posixpath
import re
import shutil
import sqlite3
import stat as stat_module
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path, PureWindowsPath
from django.conf import settings


BACKUP_DIR = os.path.join(settings.BASE_DIR, 'backups')
MAX_BACKUPS = 5
MAX_BACKUP_UNCOMPRESSED_SIZE = 500 * 1024 * 1024  # 500 MB Zip Bomb limit
MAX_BACKUP_MEMBERS = 50000
BACKUP_FILENAME_RE = re.compile(r'\Aaqar_backup_\d{8}_\d{6}\.zip\Z')
_WINDOWS_DRIVE_RE = re.compile(r'^[a-zA-Z]:')
_COPY_CHUNK_SIZE = 64 * 1024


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


def _validate_zip_member(info, dest_root):
    """
    Validates a single ZipInfo member against Zip Slip, symlinks, special files,
    absolute paths, and drive-letter paths. Returns the resolved target Path.
    """
    member_name = info.filename
    if not member_name or '\x00' in member_name:
        raise ValueError("Invalid backup archive: empty or null-byte filename detected.")

    if (
        member_name.startswith(('/', '\\'))
        or _WINDOWS_DRIVE_RE.match(member_name)
        or PureWindowsPath(member_name).drive
    ):
        raise ValueError(f"Invalid backup archive: absolute or drive path '{member_name}' is not allowed.")

    # Reject symlinks and non-regular/non-directory special Unix file types
    unix_mode = (info.external_attr >> 16) & 0o170000
    if unix_mode == stat_module.S_IFLNK:
        raise ValueError(f"Invalid backup archive: symlink '{member_name}' is not allowed.")
    if unix_mode and unix_mode not in (stat_module.S_IFREG, stat_module.S_IFDIR):
        raise ValueError(f"Invalid backup archive: unsupported file type for '{member_name}'.")

    raw_segments = re.split(r'[/\\]', member_name)
    if '..' in raw_segments:
        raise ValueError(f"Invalid backup archive: path traversal detected in '{member_name}'.")

    posix_name = member_name.replace('\\', '/')
    normalized = posixpath.normpath(posix_name)
    if (
        not normalized
        or normalized in ('.', '..')
        or normalized.startswith('/')
        or normalized.startswith('../')
        or '..' in normalized.split('/')
    ):
        raise ValueError(f"Invalid backup archive: unsafe member path '{member_name}'.")

    target_path = (dest_root / normalized).resolve()
    if not target_path.is_relative_to(dest_root):
        raise ValueError(f"Invalid backup archive: member '{member_name}' escapes extraction directory.")

    return target_path


def restore_backup(zip_file):
    """Safely restore from a backup ZIP file with Zip Slip & Zip Bomb protection."""
    with tempfile.TemporaryDirectory() as tmpdir:
        dest_root = Path(tmpdir).resolve()

        # Validate and safely extract members without blind extractall()
        with zipfile.ZipFile(zip_file, 'r') as zf:
            members = zf.infolist()
            if len(members) > MAX_BACKUP_MEMBERS:
                raise ValueError(f"Backup archive exceeds maximum allowed file count ({MAX_BACKUP_MEMBERS}).")

            declared_total_size = 0
            validated_entries = []
            for info in members:
                if info.file_size < 0:
                    raise ValueError(f"Invalid backup archive: negative file size for '{info.filename}'.")
                declared_total_size += info.file_size
                if declared_total_size > MAX_BACKUP_UNCOMPRESSED_SIZE:
                    raise ValueError(
                        f"Backup archive exceeds maximum uncompressed size limit "
                        f"({MAX_BACKUP_UNCOMPRESSED_SIZE // (1024 * 1024)} MB)."
                    )
                target_path = _validate_zip_member(info, dest_root)
                validated_entries.append((info, target_path))

            actual_total_written = 0
            for info, target_path in validated_entries:
                if info.is_dir():
                    target_path.mkdir(parents=True, exist_ok=True)
                    continue

                target_path.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, 'r') as src_stream, open(target_path, 'wb') as dst_stream:
                    while True:
                        chunk = src_stream.read(_COPY_CHUNK_SIZE)
                        if not chunk:
                            break
                        actual_total_written += len(chunk)
                        if actual_total_written > MAX_BACKUP_UNCOMPRESSED_SIZE:
                            raise ValueError(
                                f"Backup archive actual uncompressed size exceeds limit "
                                f"({MAX_BACKUP_UNCOMPRESSED_SIZE // (1024 * 1024)} MB)."
                            )
                        dst_stream.write(chunk)

        # Restore database
        db_backup = dest_root / 'db.sqlite3'
        if db_backup.is_file() and not db_backup.is_symlink():
            db_path = settings.DATABASES['default'].get('NAME', '')
            if db_path:
                shutil.copy2(db_backup, db_path)

        # Restore media
        media_backup = dest_root / 'media'
        if media_backup.is_dir() and not media_backup.is_symlink():
            media_root = settings.MEDIA_ROOT
            if media_root:
                media_root_resolved = Path(media_root).resolve()
                media_root_resolved.mkdir(parents=True, exist_ok=True)
                # Merge media files (don't delete existing) with boundary enforcement
                for root, dirs, files in os.walk(media_backup, followlinks=False):
                    for f in files:
                        src = Path(root) / f
                        if src.is_symlink() or not src.is_file():
                            continue
                        rel = src.relative_to(media_backup)
                        dst = (media_root_resolved / rel).resolve()
                        if not dst.is_relative_to(media_root_resolved):
                            raise ValueError(f"Unsafe media restore path: '{rel}'.")
                        dst.parent.mkdir(parents=True, exist_ok=True)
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
    """Delete a specific backup file after strict filename and path validation."""
    if not isinstance(filename, str) or not BACKUP_FILENAME_RE.fullmatch(filename):
        return False

    backup_dir_resolved = Path(BACKUP_DIR).resolve()
    target = (backup_dir_resolved / filename).resolve()
    if not target.is_relative_to(backup_dir_resolved):
        return False

    if target.is_file():
        target.unlink()
        return True
    return False
