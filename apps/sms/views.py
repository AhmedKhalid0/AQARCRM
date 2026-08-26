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
from apps.settings_app.decorators import require_module


@login_required
@require_module('sms')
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
@require_module('sms')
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


# ─── SMS Automations Views ───────────────────────────────────────────────────

@login_required
def sms_automations_view(request):
    """شاشة إدارة قواعد الرسائل المؤتمتة والتلقائية"""
    from .models import SMSAutomationRule, SMSAutomationExecutionLog
    SMSAutomationRule.seed_default_rules()

    rules = SMSAutomationRule.objects.all().order_by('id')
    recent_logs = SMSAutomationExecutionLog.objects.select_related('rule', 'lead').order_by('-executed_at')[:25]

    total_rules = rules.count()
    active_rules = rules.filter(is_active=True).count()
    total_auto_sent = sum(r.total_sent for r in rules)

    context = {
        'rules': rules,
        'recent_logs': recent_logs,
        'total_rules': total_rules,
        'active_rules': active_rules,
        'total_auto_sent': total_auto_sent,
    }
    return render(request, 'sms/automations.html', context)


@login_required
def sms_automation_toggle_ajax(request, rule_id):
    """تبديل حالة تفعيل القاعدة المؤتمتة عبر AJAX"""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'Method not allowed'}, status=405)

    from .models import SMSAutomationRule
    rule = get_object_or_404(SMSAutomationRule, pk=rule_id)

    try:
        data = json.loads(request.body)
        if 'is_active' in data:
            rule.is_active = bool(data['is_active'])
        else:
            rule.is_active = not rule.is_active
    except Exception:
        rule.is_active = not rule.is_active

    rule.save(update_fields=['is_active'])
    status_text = 'تم تفعيل' if rule.is_active else 'تم تعطيل'

    return JsonResponse({
        'ok': True,
        'rule_id': rule.id,
        'is_active': rule.is_active,
        'msg': f'{status_text} قاعدة "{rule.title}" بنجاح'
    })


@login_required
def sms_automation_edit_view(request, rule_id):
    """تعديل نص وإعدادات قاعدة أتمتة محددة"""
    from .models import SMSAutomationRule
    from .forms import SMSAutomationRuleForm

    rule = get_object_or_404(SMSAutomationRule, pk=rule_id)

    if request.method == 'POST':
        form = SMSAutomationRuleForm(request.POST, instance=rule)
        if form.is_valid():
            form.save()
            messages.success(request, f'تم تحديث إعدادات قاعدة "{rule.title}" بنجاح.')
            return redirect('sms_automations')
    else:
        form = SMSAutomationRuleForm(instance=rule)

    context = {
        'rule': rule,
        'form': form,
    }
    return render(request, 'sms/automation_edit.html', context)


@login_required
def sms_automation_test_ajax(request, rule_id):
    """إرسال رسالة تجربة ومحاكاة لقاعدة الأتمتة المحددة"""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'Method not allowed'}, status=405)

    from .models import SMSAutomationRule
    from apps.settings_app.models import SystemSettings

    rule = get_object_or_404(SMSAutomationRule, pk=rule_id)
    test_phone = request.POST.get('test_phone', '').strip()

    if not test_phone:
        return JsonResponse({'ok': False, 'error': 'رقم هاتف التجربة مطلوب'})

    try:
        settings_obj = SystemSettings.get_settings()
        company_name = settings_obj.company_name or "شركة عقار"
    except Exception:
        company_name = "شركة عقار"

    # Mock context variables for simulation
    sample_context = {
        'full_name': 'أحمد محمد',
        'phone': test_phone,
        'amount': '150,000',
        'due_date': timezone.now().strftime('%Y/%m/%d'),
        'unit_number': 'A-102',
        'project_name': 'كمبوند الروضة',
        'company_name': company_name,
        'receipt_number': 'REC-9941',
        'assigned_agent': request.user.get_full_name() or request.user.username,
        'contract_date': timezone.now().strftime('%Y/%m/%d'),
        'invoice_number': 'CON-00128',
    }

    rendered_text = SMSTemplateRenderer.render(rule.message_template, sample_context)

    success, log = SMSService.send_single_sms(
        phone=test_phone,
        message_text=f"[تجربة أتمتة: {rule.title}]\n{rendered_text}",
        user=request.user,
        sender_id=rule.sender_id or None
    )

    if success:
        return JsonResponse({
            'ok': True,
            'msg': f'تم إرسال نموذج تجريبي لقاعدة "{rule.title}" إلى {test_phone} بنجاح'
        })
    else:
        return JsonResponse({
            'ok': False,
            'error': log.error_message or 'تعذر إرسال التجربة'
        })


@login_required
def sms_automations_run_now_ajax(request):
    """تشغيل وفحص يدوي فوري لكافة المؤتمتات اليومية"""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'Method not allowed'}, status=405)

    from .automation_services import SMSAutomationService
    result = SMSAutomationService.run_daily_automations()

    return JsonResponse({
        'ok': True,
        'total_sent': result['total_sent'],
        'due_sent': result['due_reminders']['sent'],
        'overdue_sent': result['overdue_alerts']['sent'],
        'msg': f"اكتمل الفحص الفوري. تم إرسال {result['total_sent']} رسالة مؤتمتة (تذكيرات أقساط: {result['due_reminders']['sent']}، متأخرات: {result['overdue_alerts']['sent']})."
    })


@login_required
def sms_send_single_lead_ajax(request, lead_id):
    """إرسال رسالة SMS فردية لعميل محدد عبر AJAX وتوثيقها في النشاط والسجل"""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'نوع الطلب غير مسموح'}, status=405)

    lead = get_object_or_404(Lead, pk=lead_id)
    if not lead.phone:
        return JsonResponse({'ok': False, 'error': 'العميل لا يمتلك رقم هاتف مسجل في النظام'}, status=400)

    try:
        data = json.loads(request.body.decode('utf-8'))
    except Exception:
        data = request.POST

    message_body = data.get('message_body', '').strip()
    if not message_body:
        return JsonResponse({'ok': False, 'error': 'يرجى كتابة نص الرسالة قبل الإرسال'}, status=400)

    sender_id = data.get('sender_id', '').strip() or None

    # Resolve optional project and unit context for placeholders
    project_id = data.get('project_id')
    unit_id = data.get('unit_id')
    project = None
    unit = None

    if project_id:
        from apps.projects.models import Project
        project = Project.objects.filter(pk=project_id).first()
    if unit_id:
        from apps.projects.models import Unit
        unit = Unit.objects.filter(pk=unit_id).first()
        if unit and not project:
            project = unit.project

    context = {
        'full_name': lead.full_name,
        'phone': lead.phone,
        'assigned_agent': lead.assigned_to.get_full_name() if lead.assigned_to else (request.user.get_full_name() or request.user.username),
        'company_name': 'عقار CRM',
        'project_name': project.name if project else '',
        'unit_number': unit.unit_number if unit else '',
        'amount': f"{unit.price:,.0f}" if unit and unit.price else '',
    }
    rendered_message = SMSTemplateRenderer.render(message_body, context)

    success, log = SMSService.send_single_sms(
        phone=lead.phone,
        message_text=rendered_message,
        lead=lead,
        user=request.user,
        sender_id=sender_id
    )

    if success:
        return JsonResponse({
            'ok': True,
            'message': 'تم إرسال رسالة الـ SMS بنجاح!',
            'log': {
                'id': log.id,
                'message_body': log.message_body,
                'status': log.status,
                'status_display': log.get_status_display(),
                'sender_id': log.sender_id or 'الافتراضي',
                'parts_count': log.parts_count,
                'sent_at': log.sent_at.strftime('%Y-%m-%d %H:%M'),
                'sent_by': log.sent_by.get_full_name() if log.sent_by else (request.user.get_full_name() or request.user.username),
            }
        })
    else:
        return JsonResponse({
            'ok': False,
            'error': log.error_message or 'فشل إرسال الرسالة عبر البوابة',
            'log': {
                'id': log.id,
                'status': log.status,
                'status_display': log.get_status_display(),
                'error_message': log.error_message
            }
        }, status=400)


@login_required
def sms_send_installment_ajax(request, installment_id):
    """إرسال رسالة SMS لتذكير أو تأكيد سداد قسط محدد وتوثيقها في النشاط والسجل"""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'نوع الطلب غير مسموح'}, status=405)

    from apps.payments.models import Installment
    installment = get_object_or_404(
        Installment.objects.select_related('invoice__lead', 'invoice__unit__project'),
        pk=installment_id
    )
    lead = installment.invoice.lead
    if not lead or not lead.phone:
        return JsonResponse({'ok': False, 'error': 'العميل لا يمتلك رقم هاتف مسجل في النظام'}, status=400)

    try:
        data = json.loads(request.body.decode('utf-8'))
    except Exception:
        data = request.POST

    custom_message = data.get('message_body', '').strip()
    status_type = data.get('status_type', installment.status)
    sender_id = data.get('sender_id', '').strip() or None

    from apps.settings_app.models import SystemSettings
    from django.core.signing import Signer
    settings = SystemSettings.get_settings()
    signer = Signer()
    public_token = signer.sign(installment.invoice.pk)
    base_url = request.build_absolute_uri('/')[:-1]
    public_url = f"{base_url}/contracts/public/{public_token}/"

    unit_name = installment.invoice.unit.unit_number if installment.invoice.unit else ''
    project_name = installment.invoice.unit.project.name if (installment.invoice.unit and installment.invoice.unit.project) else ''

    context = {
        'full_name': lead.full_name,
        'phone': lead.phone,
        'company_name': settings.company_name or 'عقار CRM',
        'invoice_number': installment.invoice.invoice_number,
        'installment_title': installment.label,
        'installment_number': installment.installment_number,
        'due_date': installment.due_date.strftime('%Y/%m/%d') if installment.due_date else '',
        'remaining_amount': f"{installment.total_remaining:,.0f}",
        'amount': f"{installment.total_remaining:,.0f}" if installment.status != 'paid' else f"{installment.paid_amount:,.0f}",
        'project_name': project_name,
        'unit_number': unit_name,
        'public_url': public_url,
    }

    if not custom_message:
        if status_type == 'paid' or installment.status == 'paid':
            template_text = getattr(settings, 'sms_installment_paid_message', 'عزيزنا {full_name}، تم استلام سداد {installment_title} للعقد {invoice_number} بنجاح. شكراً لتعاملكم مع {company_name}.')
        elif status_type == 'partial' or installment.status == 'partial':
            template_text = getattr(settings, 'sms_partial_payment_message', 'عزيزنا {full_name}، نود تذكيركم بأن هناك جزء متبقي قدره {remaining_amount} ج.م من {installment_title} للعقد {invoice_number}. - {company_name}')
        else:
            template_text = getattr(settings, 'sms_reminder_message', 'عزيزنا {full_name}، نود تذكيركم بموعد استحقاق {installment_title} للعقد {invoice_number} بمبلغ {remaining_amount} ج.م في تاريخ {due_date}. - {company_name}')
        rendered_message = SMSTemplateRenderer.render(template_text, context)
    else:
        rendered_message = SMSTemplateRenderer.render(custom_message, context)

    success, log = SMSService.send_single_sms(
        phone=lead.phone,
        message_text=rendered_message,
        lead=lead,
        user=request.user,
        sender_id=sender_id
    )

    if success:
        from apps.activities.models import Activity, ActivityType
        act_type = ActivityType.objects.filter(name__icontains='sms').first() or ActivityType.objects.filter(is_active=True).first()
        if act_type:
            Activity.objects.create(
                lead=lead,
                created_by=request.user,
                activity_type=act_type,
                title=f"إرسال رسالة SMS - {installment.label} (العقد {installment.invoice.invoice_number})",
                description=rendered_message,
                is_completed=True
            )
        return JsonResponse({
            'ok': True,
            'msg': f'تم إرسال رسالة الـ SMS بنجاح إلى {lead.phone}',
            'rendered_message': rendered_message,
            'log_id': log.id,
            'parts_count': log.parts_count
        })
    else:
        return JsonResponse({
            'ok': False,
            'error': log.error_message or 'فشل إرسال الرسالة عبر البوابة',
            'rendered_message': rendered_message
        }, status=400)


@login_required
def sms_send_contract_ajax(request, invoice_id):
    """إرسال رسالة SMS بتفاصيل ورابط العقد للعميل وتوثيقها"""
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'نوع الطلب غير مسموح'}, status=405)

    from apps.payments.models import Invoice
    invoice = get_object_or_404(
        Invoice.objects.select_related('lead', 'unit__project'),
        pk=invoice_id
    )
    lead = invoice.lead
    if not lead or not lead.phone:
        return JsonResponse({'ok': False, 'error': 'العميل لا يمتلك رقم هاتف مسجل في النظام'}, status=400)

    try:
        data = json.loads(request.body.decode('utf-8'))
    except Exception:
        data = request.POST

    custom_message = data.get('message_body', '').strip()
    sender_id = data.get('sender_id', '').strip() or None

    from apps.settings_app.models import SystemSettings
    from django.core.signing import Signer
    settings = SystemSettings.get_settings()
    signer = Signer()
    public_token = signer.sign(invoice.pk)
    base_url = request.build_absolute_uri('/')[:-1]
    public_url = f"{base_url}/contracts/public/{public_token}/"

    project_name = invoice.unit.project.name if (invoice.unit and invoice.unit.project) else ''
    unit_name = invoice.unit.unit_number if invoice.unit else ''

    context = {
        'full_name': lead.full_name,
        'phone': lead.phone,
        'company_name': settings.company_name or 'عقار CRM',
        'invoice_number': invoice.invoice_number,
        'amount': f"{invoice.total_amount:,.0f}",
        'remaining_amount': f"{invoice.remaining_amount:,.0f}",
        'project_name': project_name,
        'unit_number': unit_name,
        'public_url': public_url,
    }

    if not custom_message:
        template_text = getattr(settings, 'sms_contract_message', 'عزيزنا {full_name}، مرفق تفاصيل كشف حساب عقدكم رقم {invoice_number} بمشروع {project_name}. للاطلاع: {public_url} - {company_name}')
        rendered_message = SMSTemplateRenderer.render(template_text, context)
    else:
        rendered_message = SMSTemplateRenderer.render(custom_message, context)

    success, log = SMSService.send_single_sms(
        phone=lead.phone,
        message_text=rendered_message,
        lead=lead,
        user=request.user,
        sender_id=sender_id
    )

    if success:
        from apps.activities.models import Activity, ActivityType
        act_type = ActivityType.objects.filter(name__icontains='sms').first() or ActivityType.objects.filter(is_active=True).first()
        if act_type:
            Activity.objects.create(
                lead=lead,
                created_by=request.user,
                activity_type=act_type,
                title=f"إرسال رسالة SMS - كشف حساب العقد {invoice.invoice_number}",
                description=rendered_message,
                is_completed=True
            )
        return JsonResponse({
            'ok': True,
            'msg': f'تم إرسال رسالة الـ SMS بنجاح إلى {lead.phone}',
            'rendered_message': rendered_message,
            'log_id': log.id,
            'parts_count': log.parts_count
        })
    else:
        return JsonResponse({
            'ok': False,
            'error': log.error_message or 'فشل إرسال الرسالة عبر البوابة',
            'rendered_message': rendered_message
        }, status=400)



