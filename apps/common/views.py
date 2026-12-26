"""
AQAR CRM - Secure Media & File Download Views
Role-gated proxy for private Cloudflare R2 files with short-lived presigned URLs.
"""
import mimetypes
from pathlib import Path
from django.conf import settings
from django.http import Http404, HttpResponseForbidden, FileResponse
from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required
from apps.common.storage import (
    CloudflareR2Storage,
    get_current_tenant,
    normalize_safe_media_path,
)
from apps.accounts.permissions import check_module_access


_BROKER_RESTRICTED_DIRS = frozenset({
    'contracts',
    'generated_pdfs',
    'voip_recordings',
    'recordings',
    'cheques',
    'lead_documents',
    'leads',
})


@login_required
def secure_media_view(request, filepath):
    """
    Secure Role-Gated File Gateway.
    Verifies path safety, user authentication, fail-closed tenant isolation,
    external broker restrictions, and module permissions before redirecting to
    a 15-minute temporary presigned URL or streaming a validated local file.
    """
    user = request.user

    # ─── 0. Strict Path Sanitization (Prevent LFI / Path Traversal) ───
    try:
        clean_path = normalize_safe_media_path(filepath, allow_leading_slash=False)
    except ValueError:
        return HttpResponseForbidden("مسار الملف غير صالح أو غير مصرح به.")

    storage = CloudflareR2Storage()

    # ─── 1. Fail-Closed Multi-Tenant Isolation Check ───
    current_tenant = get_current_tenant()
    rel_parts = clean_path.split('/')
    if rel_parts[0] == 'tenants':
        if len(rel_parts) < 3 or not rel_parts[1]:
            return HttpResponseForbidden("مسار ملف الشركة غير صالح.")
        file_tenant_slug = rel_parts[1]
        if not user.is_superuser:
            if current_tenant is None or current_tenant.slug != file_tenant_slug:
                return HttpResponseForbidden("ليس لديك صلاحية الوصول إلى ملفات شركة أخرى.")
        effective_path = '/'.join(rel_parts[2:])
    else:
        effective_path = clean_path

    effective_segments = effective_path.split('/')
    dir_parts = set(effective_segments[:-1]) if len(effective_segments) > 1 else set(effective_segments)
    is_external_broker = hasattr(user, 'broker_employee_profile')
    is_company_admin = bool(getattr(getattr(user, 'profile', None), 'is_admin', False))

    # ─── 2. External Broker Isolation (Block Internal Company Documents) ───
    if is_external_broker and not user.is_superuser:
        if dir_parts & _BROKER_RESTRICTED_DIRS:
            return HttpResponseForbidden("ليس لديك صلاحية الوصول إلى المستندات الداخلية للشركة.")

    # ─── 3. Module-Level Permission Checks (Sensitive Paths Checked First) ───
    # Contracts & Invoices (requires finance view)
    if dir_parts & {'contracts', 'generated_pdfs'}:
        if not (user.is_superuser or is_company_admin or check_module_access(user, 'finance', 'view')):
            return HttpResponseForbidden("ليس لديك صلاحية الوصول إلى ملفات العقود والمستندات المالية.")

    # VoIP Call Recordings (requires voip view)
    elif dir_parts & {'voip_recordings', 'recordings'}:
        if not (user.is_superuser or is_company_admin or check_module_access(user, 'voip', 'view')):
            return HttpResponseForbidden("ليس لديك صلاحية الاستماع إلى التسجيلات الصوتية.")

    # Cheques & Bank Slips (strictly requires cheques permission)
    elif 'cheques' in dir_parts:
        if not (user.is_superuser or is_company_admin or check_module_access(user, 'finance', 'cheques')):
            return HttpResponseForbidden("ليس لديك صلاحية تصفح مستندات الشيكات والحوافظ البنكية.")

    # Lead Documents (requires leads view)
    elif dir_parts & {'lead_documents', 'leads'}:
        if not (user.is_superuser or is_company_admin or check_module_access(user, 'leads', 'view')):
            return HttpResponseForbidden("ليس لديك صلاحية استعراض مستندات العملاء.")

    # Public within company: avatars, project photos, floor plans
    elif (
        effective_path.startswith(('profiles/', 'settings/', 'projects/images/', 'projects/logos/', 'units/images/'))
        or bool(dir_parts & {'profiles', 'projects', 'units'})
    ):
        pass  # Allowed for all authenticated tenant users

    # ─── 4. Cloudflare R2 Presigned URL Generation ───
    creds = storage.get_credentials()
    if storage.is_r2_active(creds):
        # Generate temporary 15-minute presigned URL
        presigned_url = storage.generate_presigned_url(clean_path, expires_in=900)
        if presigned_url and not presigned_url.startswith('/media/secure/'):
            return redirect(presigned_url)

    # ─── 5. Local File System Fallback (For Development / Offline) ───
    media_root = Path(settings.MEDIA_ROOT).resolve()
    target = (media_root / clean_path).resolve()
    if not target.is_relative_to(media_root):
        return HttpResponseForbidden("مسار الملف غير مصرح به.")
    if not target.is_file():
        raise Http404("الملف المطلوب غير موجود أو تم نقله.")

    content_type, _ = mimetypes.guess_type(str(target))
    content_type = content_type or 'application/octet-stream'
    return FileResponse(open(target, 'rb'), content_type=content_type)
