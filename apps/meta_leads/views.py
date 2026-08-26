import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.utils import timezone
from .models import MetaLeadGenConfig, MetaLeadFormMapping, MetaLeadGenLog
from .forms import MetaLeadGenConfigForm, MetaLeadFormMappingForm
from .services import MetaGraphApiService, MetaLeadIngestionService
from apps.settings_app.decorators import require_module


def _is_manager_or_admin(user):
    if user.is_superuser:
        return True
    profile = getattr(user, 'profile', None)
    return profile and (profile.is_admin or profile.is_manager)


@login_required
@require_module('meta_leads')
def meta_leads_dashboard_view(request):
    """لوحة استعراض الليدات المستلمة من إعلانات فيسبوك"""
    logs_qs = MetaLeadGenLog.objects.select_related('lead', 'lead__assigned_to', 'lead__preferred_project').all()

    # Search & Filters
    search_q = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()

    if search_q:
        logs_qs = logs_qs.filter(
            Q(full_name__icontains=search_q) |
            Q(phone__icontains=search_q) |
            Q(email__icontains=search_q) |
            Q(campaign_name__icontains=search_q) |
            Q(form_name__icontains=search_q) |
            Q(leadgen_id__icontains=search_q)
        )

    if status_filter:
        logs_qs = logs_qs.filter(status=status_filter)

    # Metrics
    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    metrics = {
        'total': MetaLeadGenLog.objects.count(),
        'today': MetaLeadGenLog.objects.filter(created_at__gte=today_start).count(),
        'processed': MetaLeadGenLog.objects.filter(status='processed').count(),
        'duplicate': MetaLeadGenLog.objects.filter(status='duplicate').count(),
        'error': MetaLeadGenLog.objects.filter(status='error').count(),
    }

    paginator = Paginator(logs_qs, 20)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    config = MetaLeadGenConfig.get_solo()

    context = {
        'page_title': 'إعلانات فيسبوك وإنستجرام (Meta Leads)',
        'logs': page_obj,
        'metrics': metrics,
        'search_q': search_q,
        'status_filter': status_filter,
        'config': config,
    }
    return render(request, 'meta_leads/dashboard.html', context)


@login_required
@require_module('meta_leads')
def meta_leads_settings_view(request):
    """إعدادات ربط استمارات فيسبوك"""
    if not _is_manager_or_admin(request.user):
        messages.error(request, 'عذراً، هذه الصفحة متاحة لمدراء النظام والمبيعات فقط.')
        return redirect('meta_leads_dashboard')

    config = MetaLeadGenConfig.get_solo()

    if request.method == 'POST':
        form = MetaLeadGenConfigForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم حفظ إعدادات ربط إعلانات فيسبوك بنجاح.')
            return redirect('meta_leads_settings')
    else:
        form = MetaLeadGenConfigForm(instance=config)

    webhook_callback_url = request.build_absolute_uri('/api/meta/leadgen/webhook/')

    context = {
        'page_title': 'إعدادات ربط استمارات فيسبوك (Meta Lead Ads)',
        'form': form,
        'config': config,
        'webhook_callback_url': webhook_callback_url,
    }
    return render(request, 'meta_leads/settings.html', context)


@login_required
@require_module('meta_leads')
def meta_leads_form_mappings_list_view(request):
    """قائمة ربط استمارات فيسبوك بالمشاريع"""
    if not _is_manager_or_admin(request.user):
        messages.error(request, 'عذراً، هذه الصفحة متاحة للمدراء فقط.')
        return redirect('meta_leads_dashboard')

    mappings = MetaLeadFormMapping.objects.select_related('project', 'default_unit_type').all()
    context = {
        'page_title': 'ربط استمارات فيسبوك بالمشاريع العقارية',
        'mappings': mappings,
    }
    return render(request, 'meta_leads/form_mappings.html', context)


@login_required
def meta_leads_form_mapping_create_view(request):
    """إضافة ربط استمارة بمشروع"""
    if not _is_manager_or_admin(request.user):
        return redirect('meta_leads_dashboard')

    if request.method == 'POST':
        form = MetaLeadFormMappingForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم حفظ ربط الاستمارة بالمشروع بنجاح.')
            return redirect('meta_leads_form_mappings')
    else:
        form = MetaLeadFormMappingForm()

    context = {
        'page_title': 'إضافة ربط استمارة فيسبوك بمشروع',
        'form': form,
        'is_edit': False,
    }
    return render(request, 'meta_leads/form_mapping_form.html', context)


@login_required
def meta_leads_form_mapping_update_view(request, pk):
    """تعديل ربط استمارة"""
    if not _is_manager_or_admin(request.user):
        return redirect('meta_leads_dashboard')

    mapping = get_object_or_404(MetaLeadFormMapping, pk=pk)
    if request.method == 'POST':
        form = MetaLeadFormMappingForm(request.POST, instance=mapping)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم تحديث ربط الاستمارة بنجاح.')
            return redirect('meta_leads_form_mappings')
    else:
        form = MetaLeadFormMappingForm(instance=mapping)

    context = {
        'page_title': f'تعديل ربط الاستمارة: {mapping.form_name}',
        'form': form,
        'mapping': mapping,
        'is_edit': True,
    }
    return render(request, 'meta_leads/form_mapping_form.html', context)


@login_required
def meta_leads_form_mapping_delete_view(request, pk):
    """حذف ربط استمارة"""
    if not _is_manager_or_admin(request.user):
        return redirect('meta_leads_dashboard')

    mapping = get_object_or_404(MetaLeadFormMapping, pk=pk)
    if request.method == 'POST':
        mapping.delete()
        messages.success(request, 'تم حذف ربط الاستمارة بنجاح.')
    return redirect('meta_leads_form_mappings')


@login_required
def meta_leads_test_connection_view(request):
    """فحص الاتصال بصفحة فيسبوك عبر AJAX"""
    if not _is_manager_or_admin(request.user):
        return JsonResponse({'success': False, 'error': 'غير مصرح.'}, status=403)

    result = MetaGraphApiService.test_page_connection()
    return JsonResponse(result)


@login_required
def meta_leads_test_simulate_view(request):
    """محاكاة وصول ليد تجريبي لاختبار دورة حياة الـ LeadGen"""
    if not _is_manager_or_admin(request.user):
        return JsonResponse({'success': False, 'error': 'غير مصرح.'}, status=403)

    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required'}, status=405)

    import uuid
    mock_leadgen_id = f"sim_{uuid.uuid4().hex[:12]}"
    mock_form_id = request.POST.get('form_id', 'sim_form_1001')
    mock_name = request.POST.get('full_name', 'عميل تجريبي فيسبوك')
    mock_phone = request.POST.get('phone', '01012345678')
    mock_project = request.POST.get('project_name', '')

    mock_field_data = [
        {'name': 'full_name', 'values': [mock_name]},
        {'name': 'phone_number', 'values': [mock_phone]},
        {'name': 'email', 'values': ['simulated_lead@example.com']},
    ]
    if mock_project:
        mock_field_data.append({'name': 'project_name', 'values': [mock_project]})

    mock_payload = {
        'id': mock_leadgen_id,
        'created_time': timezone.now().isoformat(),
        'ad_name': 'إعلان كمبوند تجريبي - فيسبوك',
        'campaign_name': 'حملة الصيف العقارية 2026',
        'field_data': mock_field_data
    }

    log_entry = MetaLeadIngestionService.process_leadgen_event(
        leadgen_id=mock_leadgen_id,
        form_id=mock_form_id,
        lead_data_override=mock_payload
    )

    return JsonResponse({
        'success': True,
        'status': log_entry.status,
        'lead_id': log_entry.lead.pk if log_entry.lead else None,
        'lead_name': log_entry.full_name,
        'assigned_to': log_entry.lead.assigned_to.get_full_name() if (log_entry.lead and log_entry.lead.assigned_to) else 'غير مخصص',
        'message': f"تمت المحاكاة بنجاح: {log_entry.get_status_display()}"
    })
