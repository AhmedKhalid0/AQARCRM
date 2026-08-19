import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.utils import timezone
from django.db.models import Count, Q, Sum
from .models import SMSGatewayConfig, SMSTemplate, SMSMessageLog, SMSCampaign
from .forms import SMSGatewayConfigForm, SMSTemplateForm, BulkSMSSendForm
from .services import SMSService, SMSGatewayFactory, SMSCharacterCounter, SMSTemplateRenderer
from apps.leads.models import Lead
from apps.pipeline.models import Stage


@login_required
def sms_dashboard_view(request):
    """لوحة مؤشرات الرسائل النصية القصيرة"""
    config = SMSGatewayConfig.get_solo()
    now = timezone.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Metrics
    month_logs = SMSMessageLog.objects.filter(sent_at__gte=month_start)
    total_month_sent = month_logs.filter(status__in=['sent', 'delivered']).count()
    total_month_failed = month_logs.filter(status='failed').count()
    total_month_all = total_month_sent + total_month_failed
    delivery_rate = int((total_month_sent / total_month_all * 100)) if total_month_all > 0 else 100

    total_all_time = SMSMessageLog.objects.count()
    total_campaigns = SMSCampaign.objects.count()
    total_templates = SMSTemplate.objects.filter(is_active=True).count()

    # Recent activities
    recent_logs = SMSMessageLog.objects.select_related('lead', 'sent_by').order_by('-sent_at')[:10]
    recent_campaigns = SMSCampaign.objects.select_related('created_by', 'template').order_by('-created_at')[:5]

    context = {
        'config': config,
        'total_month_sent': total_month_sent,
        'total_month_failed': total_month_failed,
        'total_month_all': total_month_all,
        'delivery_rate': delivery_rate,
        'total_all_time': total_all_time,
        'total_campaigns': total_campaigns,
        'total_templates': total_templates,
        'recent_logs': recent_logs,
        'recent_campaigns': recent_campaigns,
    }
    return render(request, 'sms/dashboard.html', context)


@login_required
def sms_send_view(request):
    """شاشة إنشاء وإرسال الرسائل الجماعية والفردية"""
    config = SMSGatewayConfig.get_solo()
    stages = Stage.objects.filter(is_active=True).order_by('order')
    templates = SMSTemplate.objects.filter(is_active=True)

    if request.method == 'POST':
        form = BulkSMSSendForm(request.POST)
        if form.is_valid():
            campaign_title = form.cleaned_data.get('campaign_title')
            template = form.cleaned_data.get('template')
            message_body = form.cleaned_data.get('message_body')
            custom_phones_raw = form.cleaned_data.get('custom_phones', '')

            target_audience = request.POST.get('target_audience', 'selected_leads')
            stage_filter = request.POST.get('stage_filter')
            tier_filter = request.POST.get('tier_filter')

            lead_ids = []
            target_desc = ""

            if target_audience == 'all_leads':
                leads_qs = Lead.objects.exclude(phone='')
                lead_ids = list(leads_qs.values_list('id', flat=True))
                target_desc = f"كافة العملاء النشطين ({len(lead_ids)} عميل)"
            elif target_audience == 'by_stage' and stage_filter:
                leads_qs = Lead.objects.filter(current_stage_id=stage_filter).exclude(phone='')
                lead_ids = list(leads_qs.values_list('id', flat=True))
                stage_obj = Stage.objects.filter(pk=stage_filter).first()
                target_desc = f"مرحلة {stage_obj.name_ar if stage_obj else ''} ({len(lead_ids)} عميل)"
            elif target_audience == 'by_tier' and tier_filter:
                leads_qs = Lead.objects.filter(quality_grade=tier_filter).exclude(phone='')
                lead_ids = list(leads_qs.values_list('id', flat=True))
                target_desc = f"تصنيف الجودة {tier_filter} ({len(lead_ids)} عميل)"
            else:
                # Custom selection / phones
                target_desc = "أرقام ومستلمين مخصصين"

            # Parse custom phones
            custom_phones = []
            if custom_phones_raw:
                for line in custom_phones_raw.replace(',', '\n').split('\n'):
                    ph = line.strip()
                    if ph:
                        custom_phones.append(ph)

            if not lead_ids and not custom_phones:
                messages.error(request, 'لم يتم تحديد أي مستلمين للإرسال!')
                return redirect('sms_send')

            result = SMSService.send_bulk_sms(
                lead_ids=lead_ids,
                custom_phones=custom_phones,
                message_body=message_body,
                template=template,
                user=request.user,
                campaign_title=campaign_title,
                target_description=target_desc
            )

            messages.success(
                request,
                f"تم إرسال الحملة بنجاح! نجح إرسال {result['sent']} رسالة وفشل {result['failed']} من إجمالي {result['total']} مستلم."
            )
            return redirect('sms_logs')
    else:
        form = BulkSMSSendForm()

    context = {
        'form': form,
        'config': config,
        'stages': stages,
        'templates': templates,
    }
    return render(request, 'sms/send_sms.html', context)


@login_required
def sms_logs_view(request):
    """سجل الرسائل النصية الشامل مع الفلاتر والبحث"""
    logs_qs = SMSMessageLog.objects.select_related('lead', 'sent_by', 'campaign').order_by('-sent_at')

    # Filters
    status_filter = request.GET.get('status')
    if status_filter:
        logs_qs = logs_qs.filter(status=status_filter)

    provider_filter = request.GET.get('provider')
    if provider_filter:
        logs_qs = logs_qs.filter(provider=provider_filter)

    search = request.GET.get('search')
    if search:
        logs_qs = logs_qs.filter(
            Q(recipient_phone__icontains=search) |
            Q(lead__full_name__icontains=search) |
            Q(message_body__icontains=search)
        )

    # Stats
    total_logs = logs_qs.count()
    sent_count = logs_qs.filter(status__in=['sent', 'delivered']).count()
    failed_count = logs_qs.filter(status='failed').count()

    paginator = Paginator(logs_qs, 25)
    page_number = request.GET.get('page')
    logs_page = paginator.get_page(page_number)

    context = {
        'logs': logs_page,
        'status_filter': status_filter,
        'provider_filter': provider_filter,
        'search': search,
        'total_logs': total_logs,
        'sent_count': sent_count,
        'failed_count': failed_count,
    }
    return render(request, 'sms/logs_list.html', context)


@login_required
def sms_retry_log_view(request, pk):
    """إعادة إرسال رسالة فاشلة"""
    log = get_object_or_404(SMSMessageLog, pk=pk)
    success, new_log = SMSService.send_single_sms(
        phone=log.recipient_phone,
        message_text=log.message_body,
        lead=log.lead,
        user=request.user,
        campaign=log.campaign
    )
    if success:
        messages.success(request, f"تمت إعادة إرسال الرسالة إلى {log.recipient_phone} بنجاح.")
    else:
        messages.error(request, f"فشلت إعادة الإرسال: {new_log.error_message}")
    return redirect('sms_logs')


@login_required
def sms_templates_list_view(request):
    """قائمة قوالب الرسائل الجاهزة"""
    templates = SMSTemplate.objects.select_related('created_by').order_by('category', 'title')
    return render(request, 'sms/templates_list.html', {'templates': templates})


@login_required
def sms_template_create_view(request):
    """إنشاء قالب رسالة جديد"""
    if request.method == 'POST':
        form = SMSTemplateForm(request.POST)
        if form.is_valid():
            tmpl = form.save(commit=False)
            tmpl.created_by = request.user
            tmpl.save()
            messages.success(request, 'تم إنشاء قالب الرسالة بنجاح.')
            return redirect('sms_templates_list')
    else:
        form = SMSTemplateForm()
    return render(request, 'sms/template_form.html', {'form': form, 'title': 'إضافة قالب SMS جديد'})


@login_required
def sms_template_edit_view(request, pk):
    """تعديل قالب رسالة"""
    tmpl = get_object_or_404(SMSTemplate, pk=pk)
    if request.method == 'POST':
        form = SMSTemplateForm(request.POST, instance=tmpl)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم تحديث قالب الرسالة بنجاح.')
            return redirect('sms_templates_list')
    else:
        form = SMSTemplateForm(instance=tmpl)
    return render(request, 'sms/template_form.html', {'form': form, 'title': f'تعديل قالب: {tmpl.title}', 'tmpl': tmpl})


@login_required
def sms_template_delete_view(request, pk):
    """حذف قالب رسالة"""
    tmpl = get_object_or_404(SMSTemplate, pk=pk)
    if request.method == 'POST':
        tmpl.delete()
        messages.success(request, 'تم حذف القالب بنجاح.')
    return redirect('sms_templates_list')


@login_required
def sms_settings_view(request):
    """إعدادات بوابة الرسائل النصية القصيرة"""
    config = SMSGatewayConfig.get_solo()
    if request.method == 'POST':
        form = SMSGatewayConfigForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم حفظ إعدادات بوابة الرسائل بنجاح.')
            return redirect('sms_settings')
    else:
        form = SMSGatewayConfigForm(instance=config)

    return render(request, 'sms/settings.html', {'form': form, 'config': config})


@login_required
def sms_test_connection_ajax(request):
    """اختبار اتصال وإرسال رسالة تجريبية"""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'Method not allowed'}, status=405)

    config = SMSGatewayConfig.get_solo()
    test_phone = request.POST.get('test_phone', '').strip() or config.test_recipient
    if not test_phone:
        return JsonResponse({'ok': False, 'error': 'يرجى إدخال رقم هاتف التجربة'})

    test_msg = f"رسالة اختبارية من {config.sender_id} - نظام AQAR CRM بتاريخ {timezone.now().strftime('%H:%M %Y-%m-%d')}"
    success, log = SMSService.send_single_sms(
        phone=test_phone,
        message_text=test_msg,
        user=request.user
    )

    if success:
        return JsonResponse({
            'ok': True,
            'msg': f'تم إرسال الرسالة التجريبية بنجاح إلى {test_phone} (معرف: {log.provider_message_id})'
        })
    else:
        return JsonResponse({
            'ok': False,
            'error': log.error_message or 'تعذر إرسال الرسالة التجريبية'
        })


@login_required
def sms_bulk_send_leads_ajax(request):
    """إرسال جماعي مباشر للعملاء المحددين من صفحة العملاء"""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'Method not allowed'}, status=405)

    try:
        data = json.loads(request.body)
    except Exception:
        data = request.POST

    lead_ids = data.get('lead_ids', [])
    if isinstance(lead_ids, str):
        lead_ids = [int(x) for x in lead_ids.split(',') if x.strip().isdigit()]

    message_body = data.get('message_body', '').strip()
    template_id = data.get('template_id')
    campaign_title = data.get('campaign_title', '').strip()

    if not lead_ids:
        return JsonResponse({'ok': False, 'error': 'لم يتم تحديد أي عملاء'})

    template = None
    if template_id:
        template = SMSTemplate.objects.filter(pk=template_id).first()

    if not message_body and template:
        message_body = template.message_body

    if not message_body:
        return JsonResponse({'ok': False, 'error': 'نص الرسالة مطلوب'})

    result = SMSService.send_bulk_sms(
        lead_ids=lead_ids,
        message_body=message_body,
        template=template,
        user=request.user,
        campaign_title=campaign_title or f"إرسال جماعي لـ {len(lead_ids)} عميل",
        target_description=f"تحديد يدوي لـ {len(lead_ids)} عميل"
    )

    return JsonResponse({
        'ok': True,
        'total': result['total'],
        'sent': result['sent'],
        'failed': result['failed'],
        'msg': f"تم إرسال {result['sent']} رسالة بنجاح (وفشل {result['failed']}) من أصل {result['total']} عميل."
    })
