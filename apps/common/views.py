"""
AQAR CRM - Secure Media & File Download Views
Role-gated proxy for private Cloudflare R2 files with short-lived presigned URLs.
"""
import os
import mimetypes
from django.conf import settings
from django.http import HttpResponse, Http404, HttpResponseForbidden, FileResponse
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from apps.common.storage import CloudflareR2Storage, get_current_tenant
from apps.accounts.permissions import has_role, check_module_access


@login_required
def secure_media_view(request, filepath):
    """
    Secure Role-Gated File Gateway.
    Verifies user authentication, tenant isolation, and module permissions before
    redirecting to a 15-minute temporary presigned URL or streaming the file.
    """
    user = request.user
    clean_path = filepath.replace('\\', '/').lstrip('/')
    storage = CloudflareR2Storage()

    # ─── 0. Multi-Tenant Isolation Check ───
    current_tenant = get_current_tenant()
    if clean_path.startswith('tenants/'):
        parts = clean_path.split('/')
        if len(parts) >= 2:
            file_tenant_slug = parts[1]
            if current_tenant and current_tenant.slug != file_tenant_slug and not user.is_superuser:
                return HttpResponseForbidden("ليس لديك صلاحية الوصول إلى ملفات شركة أخرى.")

    # ─── 1. Module Level Permission Checks ───
    # Public within company: avatars, project photos, floor plans
    if clean_path.startswith(('profiles/', 'settings/', 'projects/images/', 'projects/logos/', 'units/images/')) or '/profiles/' in clean_path or '/projects/' in clean_path or '/units/' in clean_path:
        pass  # Allowed for all authenticated tenant employees

    # Contracts & Invoices (requires finance view)
    elif 'contracts/' in clean_path or 'generated_pdfs/' in clean_path:
        if not (user.is_superuser or getattr(getattr(user, 'profile', None), 'is_admin', False) or check_module_access(user, 'finance', 'view')):
            return HttpResponseForbidden("ليس لديك صلاحية الوصول إلى ملفات العقود والمستندات المالية.")

    # VoIP Call Recordings (requires voip view)
    elif 'voip_recordings/' in clean_path or 'recordings/' in clean_path:
        if not (user.is_superuser or getattr(getattr(user, 'profile', None), 'is_admin', False) or check_module_access(user, 'voip', 'view')):
            return HttpResponseForbidden("ليس لديك صلاحية الاستماع إلى التسجيلات الصوتية.")

    # Cheques & Bank Slips (strictly requires cheques permission)
    elif 'cheques/' in clean_path:
        if not (user.is_superuser or getattr(getattr(user, 'profile', None), 'is_admin', False) or check_module_access(user, 'finance', 'cheques')):
            return HttpResponseForbidden("ليس لديك صلاحية تصفح مستندات الشيكات والحوافظ البنكية.")

    # Lead Documents (requires leads view)
    elif 'lead_documents/' in clean_path or 'leads/' in clean_path:
        if not (user.is_superuser or getattr(getattr(user, 'profile', None), 'is_admin', False) or check_module_access(user, 'leads', 'view')):
            return HttpResponseForbidden("ليس لديك صلاحية استعراض مستندات العملاء.")

    # ─── 2. Cloudflare R2 Presigned URL Generation ───
    creds = storage.get_credentials()
    if storage.is_r2_active(creds):
        # Generate temporary 15-minute presigned URL
        presigned_url = storage.generate_presigned_url(clean_path, expires_in=900)
        if presigned_url and not presigned_url.startswith('/media/secure/'):
            return redirect(presigned_url)

    # ─── 3. Local File System Fallback (For Development / Offline) ───
    local_full_path = os.path.join(settings.MEDIA_ROOT, clean_path)
    if os.path.exists(local_full_path):
        content_type, _ = mimetypes.guess_type(local_full_path)
        content_type = content_type or 'application/octet-stream'
        return FileResponse(open(local_full_path, 'rb'), content_type=content_type)

    raise Http404("الملف المطلوب غير موجود أو تم نقله.")
