"""
AQAR CRM - Cloudflare R2 Multi-Tenant Dynamic Storage Engine
High-performance, zero-egress-fee S3-compatible cloud storage with quota enforcement,
tenant path isolation, and role-gated presigned URLs.
"""
import os
import posixpath
import re
import logging
from urllib.parse import urljoin, unquote
from decimal import Decimal
from django.conf import settings
from django.core.files.storage import Storage, FileSystemStorage
from django.core.exceptions import ValidationError, SuspiciousFileOperation
from django.utils.deconstruct import deconstructible
from decouple import config

logger = logging.getLogger(__name__)

_WINDOWS_DRIVE_RE = re.compile(r'^[a-zA-Z]:')


def normalize_safe_media_path(raw_path, allow_leading_slash=False):
    """
    Validates and normalizes a relative media/storage path.
    Rejects null bytes, backslash traversal, '..' segments, Windows drive prefixes,
    and absolute paths (unless allow_leading_slash=True for internal storage keys).
    Raises ValueError if the path is unsafe or empty.
    """
    if not isinstance(raw_path, str) or not raw_path:
        raise ValueError("Empty or invalid file path.")

    decoded = unquote(raw_path)
    for candidate in (raw_path, decoded):
        if '\x00' in candidate:
            raise ValueError("Null byte detected in path.")
        if _WINDOWS_DRIVE_RE.match(candidate):
            raise ValueError("Drive-qualified path is not allowed.")
        if not allow_leading_slash and (candidate.startswith('/') or candidate.startswith('\\')):
            raise ValueError("Absolute path is not allowed.")
        if '\\' in candidate and not allow_leading_slash:
            raise ValueError("Backslash characters are not allowed in media paths.")
        segments = re.split(r'[/\\]', candidate)
        if '..' in segments:
            raise ValueError("Path traversal segment '..' is not allowed.")

    candidate_posix = raw_path.replace('\\', '/')
    if allow_leading_slash:
        candidate_posix = candidate_posix.lstrip('/')
    if not candidate_posix:
        raise ValueError("Empty path after stripping leading slashes.")

    normalized = posixpath.normpath(candidate_posix)
    if (
        not normalized
        or normalized in ('.', '..')
        or normalized.startswith('/')
        or normalized.startswith('../')
        or '..' in normalized.split('/')
    ):
        raise ValueError("Path escapes root boundary.")

    return normalized

# Master System Defaults from Environment
DEFAULT_R2_ACCOUNT_ID = config('R2_ACCOUNT_ID', default='')
DEFAULT_R2_ACCESS_KEY_ID = config('R2_ACCESS_KEY_ID', default='')
DEFAULT_R2_SECRET_ACCESS_KEY = config('R2_SECRET_ACCESS_KEY', default='')
DEFAULT_R2_BUCKET_NAME = config('R2_BUCKET_NAME', default='aqarcrm-media')
DEFAULT_R2_ENDPOINT_URL = config('R2_ENDPOINT_URL', default='')
DEFAULT_R2_CUSTOM_DOMAIN = config('R2_CUSTOM_DOMAIN', default='')


class StorageQuotaExceededError(ValidationError):
    """Raised when a tenant exceeds their assigned Cloudflare R2 storage quota."""
    pass


def get_current_tenant():
    """
    Safely retrieves the active Tenant model instance for the current request/session.
    Returns None if running in master DB or non-tenant context.
    """
    try:
        from apps.saas_master.models import Tenant
        from django.db import connection
        
        db_name = connection.settings_dict.get('NAME', '')
        if db_name:
            # Check tenant by db_name or slug
            tenant = Tenant.objects.filter(db_name=db_name).first()
            if tenant:
                return tenant
            # Try by slug if db_name is aqar_<slug>
            if db_name.startswith('aqar_'):
                slug = db_name.replace('aqar_', '')
                return Tenant.objects.filter(slug=slug).first()
    except Exception:
        pass
    return None


@deconstructible
class CloudflareR2Storage(Storage):
    """
    Universal Cloud Storage Backend for Cloudflare R2.
    - S3 Compatible API via boto3.
    - Path isolation per company: `tenants/{tenant_slug}/{upload_to}`.
    - Dynamic BYOS support (Tenant custom bucket vs Master bucket).
    - Pre-upload Quota Enforcement.
    - Temporary Presigned URLs (100% Private Buckets).
    - Offline fallback to FileSystemStorage in local dev without R2 credentials.
    """

    def __init__(self, **kwargs):
        self._local_fallback = None
        self._s3_client = None
        super().__init__()

    def _get_local_fallback(self):
        if self._local_fallback is None:
            self._local_fallback = FileSystemStorage(
                location=settings.MEDIA_ROOT,
                base_url=settings.MEDIA_URL
            )
        return self._local_fallback

    def get_credentials(self, tenant=None):
        """
        Resolves R2 credentials:
        1. Checks tenant custom BYOS settings if configured.
        2. Falls back to System Settings BYOS.
        3. Falls back to Master environment variables.
        """
        if tenant and tenant.storage_type == 'custom_company_r2' and tenant.r2_access_key_id:
            account_id = tenant.r2_account_id
            endpoint = f"https://{account_id}.r2.cloudflarestorage.com" if account_id else DEFAULT_R2_ENDPOINT_URL
            return {
                'account_id': account_id,
                'access_key_id': tenant.r2_access_key_id,
                'secret_access_key': tenant.r2_secret_access_key,
                'bucket_name': tenant.r2_bucket_name,
                'endpoint_url': endpoint,
                'custom_domain': tenant.r2_custom_domain,
                'is_custom': True,
            }

        # Check SystemSettings in active database
        try:
            from apps.settings_app.models import SystemSettings
            sys_settings = SystemSettings.get_settings()
            if sys_settings and sys_settings.storage_type == 'custom_company_r2' and sys_settings.r2_access_key_id:
                account_id = sys_settings.r2_account_id
                endpoint = f"https://{account_id}.r2.cloudflarestorage.com" if account_id else DEFAULT_R2_ENDPOINT_URL
                return {
                    'account_id': account_id,
                    'access_key_id': sys_settings.r2_access_key_id,
                    'secret_access_key': sys_settings.r2_secret_access_key,
                    'bucket_name': sys_settings.r2_bucket_name,
                    'endpoint_url': endpoint,
                    'custom_domain': sys_settings.r2_custom_domain,
                    'is_custom': True,
                }
        except Exception:
            pass

        # Master Default Account
        endpoint = DEFAULT_R2_ENDPOINT_URL
        if not endpoint and DEFAULT_R2_ACCOUNT_ID:
            endpoint = f"https://{DEFAULT_R2_ACCOUNT_ID}.r2.cloudflarestorage.com"

        return {
            'account_id': DEFAULT_R2_ACCOUNT_ID,
            'access_key_id': DEFAULT_R2_ACCESS_KEY_ID,
            'secret_access_key': DEFAULT_R2_SECRET_ACCESS_KEY,
            'bucket_name': DEFAULT_R2_BUCKET_NAME,
            'endpoint_url': endpoint,
            'custom_domain': DEFAULT_R2_CUSTOM_DOMAIN,
            'is_custom': False,
        }

    def is_r2_active(self, creds=None):
        """Returns True if valid R2 credentials exist."""
        if creds is None:
            creds = self.get_credentials()
        return bool(creds.get('access_key_id') and creds.get('secret_access_key') and creds.get('bucket_name'))

    def get_client(self, creds=None):
        """Creates a boto3 S3 client targeted at Cloudflare R2."""
        if creds is None:
            creds = self.get_credentials()
        
        if not self.is_r2_active(creds):
            return None

        try:
            import boto3
            from botocore.config import Config
            return boto3.client(
                's3',
                endpoint_url=creds['endpoint_url'],
                aws_access_key_id=creds['access_key_id'],
                aws_secret_access_key=creds['secret_access_key'],
                config=Config(signature_version='s3v4', s3={'addressing_style': 'path'}),
                region_name='auto'
            )
        except Exception as e:
            logger.error(f"Failed to create Cloudflare R2 boto3 client: {e}")
            return None

    def get_isolated_key(self, name, tenant=None):
        """
        Ensures tenant files are stored with prefix `tenants/{tenant_slug}/{name}`
        when stored in the shared master bucket, rejecting traversal attempts.
        """
        try:
            clean_name = normalize_safe_media_path(name, allow_leading_slash=True)
        except ValueError as exc:
            raise SuspiciousFileOperation(f"Unsafe storage path: {exc}") from exc

        if clean_name.startswith('tenants/'):
            return clean_name

        if tenant is None:
            tenant = get_current_tenant()

        if tenant and tenant.storage_type != 'custom_company_r2':
            return f"tenants/{tenant.slug}/{clean_name}"

        return clean_name

    def _save(self, name, content):
        """Saves a file to Cloudflare R2 with quota validation."""
        tenant = get_current_tenant()
        creds = self.get_credentials(tenant)

        # Fallback to local disk if R2 is not configured
        if not self.is_r2_active(creds):
            return self._get_local_fallback()._save(name, content)

        file_size = content.size if hasattr(content, 'size') else 0

        # Quota Validation
        if tenant and not tenant.has_storage_quota_available(file_size):
            raise StorageQuotaExceededError(
                f"عذراً، تم تجاوز الحد الأقصى المسموح لمساحة التخزين السحابية لهذه الشركة ({tenant.storage_quota_gb} GB). "
                f"المساحة المستهلكة حالياً: {tenant.storage_used_mb} MB. يرجى ترقية الباقة لزيادة المساحة."
            )

        client = self.get_client(creds)
        if not client:
            return self._get_local_fallback()._save(name, content)

        key = self.get_isolated_key(name, tenant)
        bucket = creds['bucket_name']

        content.seek(0)
        extra_args = {}
        content_type = getattr(content, 'content_type', None)
        if content_type:
            extra_args['ContentType'] = content_type

        try:
            client.upload_fileobj(content, bucket, key, ExtraArgs=extra_args)

            # Update tenant storage usage counters
            if tenant:
                tenant.storage_used_bytes = (tenant.storage_used_bytes or 0) + file_size
                tenant.storage_files_count = (tenant.storage_files_count or 0) + 1
                tenant.save(update_fields=['storage_used_bytes', 'storage_files_count'])

            return name.replace('\\', '/')
        except Exception as e:
            logger.error(f"Error uploading file to Cloudflare R2 ({key}): {e}")
            # Fallback to local storage on error
            return self._get_local_fallback()._save(name, content)

    def _open(self, name, mode='rb'):
        creds = self.get_credentials()
        if not self.is_r2_active(creds):
            return self._get_local_fallback()._open(name, mode)

        client = self.get_client(creds)
        if not client:
            return self._get_local_fallback()._open(name, mode)

        key = self.get_isolated_key(name)
        bucket = creds['bucket_name']

        from io import BytesIO
        from django.core.files.base import ContentFile
        try:
            buffer = BytesIO()
            client.download_fileobj(bucket, key, buffer)
            buffer.seek(0)
            return ContentFile(buffer.read(), name=name)
        except Exception as e:
            logger.error(f"Error reading file from Cloudflare R2 ({key}): {e}")
            return self._get_local_fallback()._open(name, mode)

    def delete(self, name):
        """Deletes a file from Cloudflare R2 and updates tenant usage."""
        tenant = get_current_tenant()
        creds = self.get_credentials(tenant)

        if not self.is_r2_active(creds):
            return self._get_local_fallback().delete(name)

        client = self.get_client(creds)
        if not client:
            return self._get_local_fallback().delete(name)

        key = self.get_isolated_key(name, tenant)
        bucket = creds['bucket_name']

        try:
            # Check file size before deleting to decrement quota
            try:
                head = client.head_object(Bucket=bucket, Key=key)
                file_size = head.get('ContentLength', 0)
            except Exception:
                file_size = 0

            client.delete_object(Bucket=bucket, Key=key)

            if tenant and file_size > 0:
                tenant.storage_used_bytes = max(0, (tenant.storage_used_bytes or 0) - file_size)
                tenant.storage_files_count = max(0, (tenant.storage_files_count or 0) - 1)
                tenant.save(update_fields=['storage_used_bytes', 'storage_files_count'])
        except Exception as e:
            logger.error(f"Error deleting file from Cloudflare R2 ({key}): {e}")

    def exists(self, name):
        creds = self.get_credentials()
        if not self.is_r2_active(creds):
            return self._get_local_fallback().exists(name)

        client = self.get_client(creds)
        if not client:
            return self._get_local_fallback().exists(name)

        key = self.get_isolated_key(name)
        bucket = creds['bucket_name']

        try:
            client.head_object(Bucket=bucket, Key=key)
            return True
        except Exception:
            return False

    def size(self, name):
        creds = self.get_credentials()
        if not self.is_r2_active(creds):
            return self._get_local_fallback().size(name)

        client = self.get_client(creds)
        if not client:
            return self._get_local_fallback().size(name)

        key = self.get_isolated_key(name)
        bucket = creds['bucket_name']

        try:
            head = client.head_object(Bucket=bucket, Key=key)
            return head.get('ContentLength', 0)
        except Exception:
            return 0

    def url(self, name):
        """
        Returns the secure access URL for the file.
        In production with private buckets, routes through the secure proxy `/media/secure/<path>`.
        """
        creds = self.get_credentials()
        if not self.is_r2_active(creds):
            return self._get_local_fallback().url(name)

        try:
            clean_name = normalize_safe_media_path(name, allow_leading_slash=True)
        except ValueError as exc:
            raise SuspiciousFileOperation(f"Unsafe storage path: {exc}") from exc
        # Route through role-gated secure download endpoint
        return f"/media/secure/{clean_name}"

    def generate_presigned_url(self, name, expires_in=900, tenant=None):
        """
        Generates a temporary signed URL valid for `expires_in` seconds (default 15 mins).
        """
        if tenant is None:
            tenant = get_current_tenant()

        creds = self.get_credentials(tenant)
        if not self.is_r2_active(creds):
            return self._get_local_fallback().url(name)

        client = self.get_client(creds)
        if not client:
            return self._get_local_fallback().url(name)

        key = self.get_isolated_key(name, tenant)
        bucket = creds['bucket_name']

        try:
            presigned_url = client.generate_presigned_url(
                'get_object',
                Params={'Bucket': bucket, 'Key': key},
                ExpiresIn=expires_in
            )
            return presigned_url
        except Exception as e:
            logger.error(f"Failed to generate presigned URL for ({key}): {e}")
            return self._get_local_fallback().url(name)
