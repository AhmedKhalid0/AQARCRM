"""Settings Views — Full CRUD for all system settings + backup/restore."""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse, FileResponse
from django.views.decorators.http import require_POST
from apps.accounts.permissions import has_role
from .models import SystemSettings, DynamicChoice, DynamicChoiceOption
from .forms import (
    SystemSettingsForm, StageForm, UnitTypeForm, UnitStatusForm,
    LeadSourceForm, PaymentPlanTemplateForm, RequestStatusForm,
    WhatsAppSettingsForm, LeadDistributionSettingsForm, AIAssistantSettingsForm
)
from apps.pipeline.models import Stage
from apps.projects.models import UnitType, UnitStatus
from apps.leads.models import Lead, LeadSource
from apps.leads.distribution import distribute_unassigned_leads
from apps.payments.models import PaymentPlanTemplate, PaymentStatus, PaymentType
from apps.client_requests.models import RequestStatus
from .backup import create_backup, restore_backup, get_backup_list, delete_backup


def _admin_required(view_func):
    """Decorator: require admin role."""
    def wrapper(request, *args, **kwargs):
        if not has_role(request.user, 'admin'):
            messages.error(request, 'ليس لديك صلاحية الوصول.')
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return login_required(wrapper)


# ─── Main Dashboard ───────────────────────────────────────────────────────────

@_admin_required
def settings_dashboard_view(request):
    sys_settings = SystemSettings.get_settings()
    settings_form = SystemSettingsForm(instance=sys_settings)
    distribution_form = LeadDistributionSettingsForm(instance=sys_settings)
    whatsapp_form = WhatsAppSettingsForm(instance=sys_settings)
    ai_form = AIAssistantSettingsForm(instance=sys_settings)
    unassigned_leads_count = Lead.objects.filter(is_active=True, assigned_to__isnull=True).count()

    context = {
        'sys_settings': sys_settings,
        'settings_form': settings_form,
        'distribution_form': distribution_form,
        'whatsapp_form': whatsapp_form,
        'ai_form': ai_form,
        'unassigned_leads_count': unassigned_leads_count,
        'stages': Stage.objects.all().order_by('order'),
        'unit_types': UnitType.objects.all().order_by('id'),
        'unit_statuses': UnitStatus.objects.all().order_by('order'),
        'lead_sources': LeadSource.objects.all().order_by('id'),
        'payment_plans': PaymentPlanTemplate.objects.select_related('project').all(),
        'request_statuses': RequestStatus.objects.all().order_by('order'),
        'backups': get_backup_list(),
        # Forms for creating new items
        'stage_form': StageForm(),
        'unit_type_form': UnitTypeForm(),
        'unit_status_form': UnitStatusForm(),
        'lead_source_form': LeadSourceForm(),
        'payment_plan_form': PaymentPlanTemplateForm(),
        'request_status_form': RequestStatusForm(),
    }
    return render(request, 'settings_app/settings_dashboard.html', context)


# ─── System Settings ──────────────────────────────────────────────────────────

@_admin_required
def save_system_settings_view(request):
    if request.method != 'POST':
        return redirect('settings_dashboard')

    sys_settings = SystemSettings.get_settings()
    form = SystemSettingsForm(request.POST, request.FILES, instance=sys_settings)
    if form.is_valid():
        form.save()
        messages.success(request, 'تم حفظ بيانات وهوية الشركة وإعدادات النظام بنجاح.')
    else:
        for field, errors in form.errors.items():
            field_label = form.fields[field].label if field in form.fields and form.fields[field].label else field
            for error in errors:
                messages.error(request, f'خطأ في {field_label}: {error}')
    return redirect('settings_dashboard')



@_admin_required
def save_distribution_settings_view(request):
    """Save automated lead distribution rules & strategy."""
    if request.method != 'POST':
        return redirect('settings_dashboard')

    sys_settings = SystemSettings.get_settings()
    form = LeadDistributionSettingsForm(request.POST, instance=sys_settings)
    if form.is_valid():
        form.save()
        messages.success(request, 'تم حفظ قواعد واستراتيجية توزيع العملاء بنجاح.')
    else:
        messages.error(request, 'خطأ في حفظ إعدادات التوزيع.')
    return redirect('settings_dashboard')


@_admin_required
@require_POST
def distribute_unassigned_leads_view(request):
    """Trigger 1-click automated distribution of all unassigned leads."""
    count = distribute_unassigned_leads()
    if count > 0:
        messages.success(request, f'تم توزيع {count} عميل غير مُعيّن آلياً على البائعين بنجاح.')
    else:
        messages.info(request, 'لا يوجد عملاء غير مُعيّنين لتوزيعهم حالياً.')
    return redirect('settings_dashboard')


@_admin_required
def save_whatsapp_settings_view(request):
    if request.method != 'POST':
        return redirect('settings_dashboard')

    sys_settings = SystemSettings.get_settings()
    form = WhatsAppSettingsForm(request.POST, instance=sys_settings)
    if form.is_valid():
        form.save()
        messages.success(request, 'تم حفظ رسائل الواتساب بنجاح.')
    else:
        messages.error(request, 'خطأ في حفظ رسائل الواتساب.')
    return redirect('settings_dashboard')


@_admin_required
def save_ai_settings_view(request):
    """Save AI Assistant governance, rate limit, and role controls."""
    if request.method != 'POST':
        return redirect('settings_dashboard')

    sys_settings = SystemSettings.get_settings()
    form = AIAssistantSettingsForm(request.POST, instance=sys_settings)
    if form.is_valid():
        form.save()
        messages.success(request, 'تم حفظ إعدادات وحوكمة المساعد الذكي بنجاح.')
    else:
        messages.error(request, 'خطأ في حفظ إعدادات المساعد الذكي.')
    return redirect('settings_dashboard')


# ─── Generic CRUD ─────────────────────────────────────────────────────────────

def _generic_save(request, model_class, form_class, pk=None, success_msg='تم الحفظ بنجاح.'):
    """Generic save for any settings model."""
    instance = get_object_or_404(model_class, pk=pk) if pk else None
    form = form_class(request.POST, instance=instance)
    if form.is_valid():
        form.save()
        messages.success(request, success_msg)
    else:
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, f'{error}')
    return redirect('settings_dashboard')


def _generic_delete(request, model_class, pk, success_msg='تم الحذف بنجاح.'):
    """Generic delete for any settings model."""
    obj = get_object_or_404(model_class, pk=pk)
    try:
        obj.delete()
        messages.success(request, success_msg)
    except Exception as e:
        messages.error(request, f'لا يمكن الحذف — هناك بيانات مرتبطة: {e}')

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'ok'})
    return redirect('settings_dashboard')


# ─── Stage CRUD ───────────────────────────────────────────────────────────────

@_admin_required
def save_stage_view(request, pk=None):
    if request.method != 'POST':
        return HttpResponse(status=405)
    return _generic_save(request, Stage, StageForm, pk, 'تم حفظ المرحلة بنجاح.')


@_admin_required
@require_POST
def delete_stage_view(request, pk):
    return _generic_delete(request, Stage, pk, 'تم حذف المرحلة بنجاح.')


# ─── Unit Type CRUD ───────────────────────────────────────────────────────────

@_admin_required
def save_unit_type_view(request, pk=None):
    if request.method != 'POST':
        return HttpResponse(status=405)
    return _generic_save(request, UnitType, UnitTypeForm, pk, 'تم حفظ نوع الوحدة بنجاح.')


@_admin_required
@require_POST
def delete_unit_type_view(request, pk):
    return _generic_delete(request, UnitType, pk, 'تم حذف نوع الوحدة بنجاح.')


# ─── Unit Status CRUD ─────────────────────────────────────────────────────────

@_admin_required
def save_unit_status_view(request, pk=None):
    if request.method != 'POST':
        return HttpResponse(status=405)
    return _generic_save(request, UnitStatus, UnitStatusForm, pk, 'تم حفظ حالة الوحدة بنجاح.')


@_admin_required
@require_POST
def delete_unit_status_view(request, pk):
    return _generic_delete(request, UnitStatus, pk, 'تم حذف حالة الوحدة بنجاح.')


# ─── Lead Source CRUD ─────────────────────────────────────────────────────────

@_admin_required
def save_lead_source_view(request, pk=None):
    if request.method != 'POST':
        return HttpResponse(status=405)
    return _generic_save(request, LeadSource, LeadSourceForm, pk, 'تم حفظ مصدر العميل بنجاح.')


@_admin_required
@require_POST
def delete_lead_source_view(request, pk):
    return _generic_delete(request, LeadSource, pk, 'تم حذف مصدر العميل بنجاح.')


# ─── Payment Plan Template CRUD ───────────────────────────────────────────────

@_admin_required
def save_payment_plan_view(request, pk=None):
    if request.method != 'POST':
        return HttpResponse(status=405)
    return _generic_save(request, PaymentPlanTemplate, PaymentPlanTemplateForm, pk,
                         'تم حفظ قالب خطة السداد بنجاح.')


@_admin_required
@require_POST
def delete_payment_plan_view(request, pk):
    return _generic_delete(request, PaymentPlanTemplate, pk, 'تم حذف قالب خطة السداد بنجاح.')


# ─── Request Status CRUD ──────────────────────────────────────────────────────

@_admin_required
def save_request_status_view(request, pk=None):
    if request.method != 'POST':
        return HttpResponse(status=405)
    return _generic_save(request, RequestStatus, RequestStatusForm, pk,
                         'تم حفظ حالة الطلب بنجاح.')


@_admin_required
@require_POST
def delete_request_status_view(request, pk):
    return _generic_delete(request, RequestStatus, pk, 'تم حذف حالة الطلب بنجاح.')


# ─── Backup & Restore ─────────────────────────────────────────────────────────

@_admin_required
def backup_download_view(request):
    """Create and download backup."""
    try:
        zip_path = create_backup()
        return FileResponse(
            open(zip_path, 'rb'),
            as_attachment=True,
            filename=f'aqar_backup_{__import__("datetime").datetime.now().strftime("%Y%m%d_%H%M%S")}.zip',
        )
    except Exception as e:
        messages.error(request, f'خطأ في إنشاء النسخة الاحتياطية: {e}')
        return redirect('settings_dashboard')


@_admin_required
@require_POST
def backup_restore_view(request):
    """Restore from uploaded backup ZIP."""
    file = request.FILES.get('backup_file')
    if not file:
        messages.error(request, 'يرجى اختيار ملف النسخة الاحتياطية.')
        return redirect('settings_dashboard')

    if not file.name.endswith('.zip'):
        messages.error(request, 'يجب أن يكون الملف بصيغة ZIP.')
        return redirect('settings_dashboard')

    try:
        restore_backup(file)
        messages.success(request, 'تمت الاستعادة بنجاح! يرجى إعادة تشغيل السيرفر.')
    except Exception as e:
        messages.error(request, f'خطأ في الاستعادة: {e}')

    return redirect('settings_dashboard')


@_admin_required
@require_POST
def backup_delete_view(request, filename):
    """Delete a specific backup."""
    if delete_backup(filename):
        messages.success(request, 'تم حذف النسخة الاحتياطية.')
    else:
        messages.error(request, 'لم يتم العثور على الملف.')
    return redirect('settings_dashboard')


# ─── PWA (Progressive Web App) Views ──────────────────────────────────────────

def manifest_view(request):
    """Serve PWA Web App Manifest."""
    import os
    from django.conf import settings
    manifest_path = os.path.join(settings.BASE_DIR, 'static', 'manifest.json')
    if os.path.exists(manifest_path):
        with open(manifest_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return HttpResponse(content, content_type='application/manifest+json; charset=utf-8')
    return JsonResponse({'name': 'AQAR CRM', 'short_name': 'AQAR CRM'})


def service_worker_view(request):
    """Serve PWA Service Worker with root scope permission."""
    import os
    from django.conf import settings
    sw_path = os.path.join(settings.BASE_DIR, 'static', 'sw.js')
    if os.path.exists(sw_path):
        with open(sw_path, 'r', encoding='utf-8') as f:
            content = f.read()
        response = HttpResponse(content, content_type='application/javascript; charset=utf-8')
        response['Service-Worker-Allowed'] = '/'
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        return response
    return HttpResponse('// SW not found', content_type='application/javascript')


def offline_view(request):
    """Serve PWA Offline fallback page."""
    return render(request, 'offline.html')

