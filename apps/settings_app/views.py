"""Settings Views — Full CRUD for all system settings + backup/restore."""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse, FileResponse
from django.views.decorators.http import require_POST
from apps.accounts.permissions import has_role
from .models import SystemSettings, DynamicChoice, DynamicChoiceOption, SubscriptionPlan
from .forms import (
    SystemSettingsForm, StageForm, UnitTypeForm, UnitStatusForm,
    LeadSourceForm, PaymentPlanTemplateForm, RequestStatusForm,
    WhatsAppSettingsForm, LeadDistributionSettingsForm, AIAssistantSettingsForm,
    AutomationSettingsForm, SubscriptionPlanForm, SubscriptionAndQuotaForm
)
from .automation_services import get_all_periodic_tasks_status, sync_periodic_tasks_with_settings, TASK_REGISTRY
from apps.pipeline.models import Stage
from apps.projects.models import UnitType, UnitStatus
from apps.leads.models import Lead, LeadSource
from apps.leads.distribution import distribute_unassigned_leads
from apps.payments.models import PaymentPlanTemplate, PaymentStatus, PaymentType
from apps.client_requests.models import RequestStatus
from apps.ai_assistant.services.quota_service import AIQuotaService
from apps.ai_assistant.models import AITokenUsageLog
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
    subscription_form = SubscriptionAndQuotaForm(instance=sys_settings)
    automation_form = AutomationSettingsForm(instance=sys_settings)
    periodic_tasks = get_all_periodic_tasks_status()
    unassigned_leads_count = Lead.objects.filter(is_active=True, assigned_to__isnull=True).count()
    quota_status = AIQuotaService.get_quota_status()
    recent_token_logs = AITokenUsageLog.objects.select_related('user').order_by('-created_at')[:25]
    subscription_plans = SubscriptionPlan.objects.all().order_by('order', 'price')

    context = {
        'sys_settings': sys_settings,
        'settings_form': settings_form,
        'distribution_form': distribution_form,
        'whatsapp_form': whatsapp_form,
        'ai_form': ai_form,
        'subscription_form': subscription_form,
        'automation_form': automation_form,
        'periodic_tasks': periodic_tasks,
        'unassigned_leads_count': unassigned_leads_count,
        'quota_status': quota_status,
        'recent_token_logs': recent_token_logs,
        'subscription_plans': subscription_plans,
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
        'subscription_plan_form': SubscriptionPlanForm(),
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


@_admin_required
def save_subscription_settings_view(request):
    """Save company subscription plan, status, and AI quota settings."""
    if request.method != 'POST':
        return redirect('settings_dashboard')

    sys_settings = SystemSettings.get_settings()
    form = SubscriptionAndQuotaForm(request.POST, instance=sys_settings)
    if form.is_valid():
        form.save()
        messages.success(request, 'تم حفظ إعدادات باقة الاشتراك وكوتا الذكاء الاصطناعي بنجاح.')
    else:
        for field, errors in form.errors.items():
            field_label = form.fields[field].label if field in form.fields and form.fields[field].label else field
            for error in errors:
                messages.error(request, f'خطأ في {field_label}: {error}')
    return redirect('/settings/#tab-subscription')


@_admin_required
@require_POST
def add_extra_tokens_view(request):
    """Adds extra tokens to company's balance."""
    try:
        amount = int(request.POST.get('amount', 0))
        if amount > 0:
            AIQuotaService.add_extra_tokens(amount)
            messages.success(request, f'تم شحن {amount:,} توكن إضافي بنجاح.')
        else:
            messages.warning(request, 'يرجى إدخال عدد توكنز صحيح أكبر من الصفر.')
    except Exception as e:
        messages.error(request, f'خطأ أثناء شحن التوكنز: {str(e)}')
    return redirect('/settings/#tab-subscription')


@_admin_required
@require_POST
def reset_ai_quota_view(request):
    """Resets company's monthly AI tokens accumulator to 0."""
    try:
        AIQuotaService.reset_monthly_quota()
        messages.success(request, 'تم تصفير عداد استهلاك التوكنز للشهر الحالي بنجاح.')
    except Exception as e:
        messages.error(request, f'خطأ أثناء تصفير العداد: {str(e)}')
    return redirect('/settings/#tab-subscription')


@_admin_required
def save_subscription_plan_view(request, pk=None):
    """Create or update a SaaS subscription plan."""
    if request.method != 'POST':
        return redirect('settings_dashboard')
    msg = 'تم تعديل باقة الاشتراك بنجاح.' if pk else 'تم إضافة باقة الاشتراك بنجاح.'
    return _generic_save(request, SubscriptionPlan, SubscriptionPlanForm, pk, msg)


@_admin_required
def delete_subscription_plan_view(request, pk):
    """Delete a SaaS subscription plan."""
    plan = get_object_or_404(SubscriptionPlan, pk=pk)
    plan.delete()
    messages.success(request, 'تم حذف باقة الاشتراك بنجاح.')
    return redirect('/settings/#tab-subscription')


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


# ─── Celery & Automation Settings Views ───────────────────────────────────────

@_admin_required
def settings_automation_save_view(request):
    """حفظ إعدادات الأتمتة والمهام الخلفية وتحديث جداول Celery Beat."""
    if request.method != 'POST':
        return redirect('settings_dashboard')

    sys_settings = SystemSettings.get_settings()
    form = AutomationSettingsForm(request.POST, instance=sys_settings)
    if form.is_valid():
        saved_settings = form.save()
        sync_periodic_tasks_with_settings(saved_settings)
        messages.success(request, 'تم حفظ وتحديث إعدادات الأتمتة وجداول المهام الخلفية بنجاح.')
    else:
        for field, errors in form.errors.items():
            field_label = form.fields[field].label if field in form.fields and form.fields[field].label else field
            for error in errors:
                messages.error(request, f'خطأ في {field_label}: {error}')

    return redirect('/settings/#tab-automation')


@_admin_required
@require_POST
def trigger_celery_task_ajax(request, task_key):
    """تشغيل أي مهمة مجدولة فورياً وتجريبياً عبر AJAX."""
    from apps.leads.tasks import check_stale_leads_task
    from apps.payments.tasks import check_overdue_installments_task, send_upcoming_installment_reminders_task
    from apps.activities.tasks import send_activity_reminders_task, mark_overdue_activities_task
    from apps.cheques.tasks import check_maturing_cheques_task
    from apps.client_requests.tasks import match_client_requests_with_units_task
    from apps.notifications.tasks import cleanup_old_notifications_task

    task_map = {
        'stale_leads': check_stale_leads_task,
        'overdue_installments': check_overdue_installments_task,
        'installment_reminders': send_upcoming_installment_reminders_task,
        'activity_reminders': send_activity_reminders_task,
        'maturing_cheques': check_maturing_cheques_task,
        'client_request_matching': match_client_requests_with_units_task,
        'notifications_cleanup': cleanup_old_notifications_task,
        'overdue_activities': mark_overdue_activities_task,
    }

    if task_key not in task_map:
        return JsonResponse({'status': 'error', 'message': 'المهمة المطلوبة غير مسجلة بالنظام.'}, status=400)

    try:
        task_func = task_map[task_key]
        # Execute task (runs synchronously in eager mode or queues to worker)
        result = task_func()
        return JsonResponse({
            'status': 'success',
            'message': f'تم تشغيل المهمة بنجاح.',
            'task_key': task_key,
            'result': result if isinstance(result, dict) else str(result)
        })
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'حدث خطأ أثناء تشغيل المهمة: {str(e)}'
        }, status=500)


