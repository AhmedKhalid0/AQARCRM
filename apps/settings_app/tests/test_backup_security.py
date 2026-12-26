"""Security tests for backup restore (Zip Slip, Zip Bomb, Symlinks) and delete_backup traversal."""
import io
import tempfile
import zipfile
from pathlib import Path
import pytest
from apps.settings_app import backup as backup_module


def _build_zip_bytes(entries):
    """Creates an in-memory ZIP archive from a list of (name_or_ZipInfo, data) tuples."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for entry, data in entries:
            zf.writestr(entry, data)
    buf.seek(0)
    return buf


class TestRestoreBackupSecurity:

    @pytest.mark.parametrize('evil_member', [
        '../evil.txt',
        '../../.env',
        'media/../../evil.txt',
        '..\\..\\evil.txt',
        '/etc/passwd',
        'C:/Windows/evil.txt',
    ])
    def test_restore_rejects_zip_slip(self, settings, evil_member):
        with tempfile.TemporaryDirectory() as tmpdir:
            settings.MEDIA_ROOT = str(Path(tmpdir) / 'media')
            malicious_zip = _build_zip_bytes([(evil_member, b'pwned')])
            with pytest.raises(ValueError):
                backup_module.restore_backup(malicious_zip)

    def test_validate_zip_member_rejects_null_byte(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            info = zipfile.ZipInfo('media/safe.txt')
            info.filename = 'media/null\x00byte.txt'
            with pytest.raises(ValueError, match='null-byte'):
                backup_module._validate_zip_member(info, Path(tmpdir).resolve())

    def test_restore_rejects_symlink_entry(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            settings.MEDIA_ROOT = str(Path(tmpdir) / 'media')
            info = zipfile.ZipInfo('media/evil_link')
            info.create_system = 3  # Unix
            info.external_attr = (0o120777 << 16)
            malicious_zip = _build_zip_bytes([(info, b'/etc/passwd')])
            with pytest.raises(ValueError, match='symlink'):
                backup_module.restore_backup(malicious_zip)

    def test_restore_rejects_zip_bomb(self, settings, monkeypatch):
        with tempfile.TemporaryDirectory() as tmpdir:
            settings.MEDIA_ROOT = str(Path(tmpdir) / 'media')
            monkeypatch.setattr(backup_module, 'MAX_BACKUP_UNCOMPRESSED_SIZE', 1024)
            bomb_zip = _build_zip_bytes([('media/huge.bin', b'A' * 4096)])
            with pytest.raises(ValueError, match='uncompressed size'):
                backup_module.restore_backup(bomb_zip)

    def test_restore_valid_backup_succeeds(self, settings):
        with tempfile.TemporaryDirectory() as tmpdir:
            media_dir = Path(tmpdir) / 'media_dest'
            media_dir.mkdir()
            settings.MEDIA_ROOT = str(media_dir)

            valid_zip = _build_zip_bytes([
                ('media/profiles/avatar.txt', b'safe-avatar-bytes'),
            ])
            assert backup_module.restore_backup(valid_zip) is True
            restored = media_dir / 'profiles' / 'avatar.txt'
            assert restored.is_file()
            assert restored.read_bytes() == b'safe-avatar-bytes'


class TestDeleteBackupSecurity:

    @pytest.mark.parametrize('evil_name', [
        '../outside.txt',
        'aqar_backup_../../outside.txt',
        'aqar_backup_20260101_120000.zip/../../outside.txt',
        'outside.txt',
        'aqar_backup_notadate.zip',
        'aqar_backup_20260101_120000.zip\n',
        '../backups/aqar_backup_20260101_120000.zip',
    ])
    def test_delete_backup_rejects_traversal_and_invalid_names(self, monkeypatch, evil_name):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            backup_dir = tmp_path / 'backups'
            backup_dir.mkdir()
            outside_file = tmp_path / 'outside.txt'
            outside_file.write_text('keep-me', encoding='utf-8')
            monkeypatch.setattr(backup_module, 'BACKUP_DIR', str(backup_dir))

            assert backup_module.delete_backup(evil_name) is False
            assert outside_file.exists()

    def test_delete_backup_deletes_valid_filename(self, monkeypatch):
        with tempfile.TemporaryDirectory() as tmpdir:
            backup_dir = Path(tmpdir) / 'backups'
            backup_dir.mkdir()
            valid_file = backup_dir / 'aqar_backup_20260824_143000.zip'
            valid_file.write_bytes(b'PK\x05\x06' + b'\x00' * 18)
            monkeypatch.setattr(backup_module, 'BACKUP_DIR', str(backup_dir))

            assert backup_module.delete_backup('aqar_backup_20260824_143000.zip') is True
            assert not valid_file.exists()
