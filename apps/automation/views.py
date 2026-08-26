import logging
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.db.models import Count, Q, Exists, OuterRef

from .models import AutomationRule, AutomationTemplate, AutomationLog
from .forms import AutomationRuleForm
from .services.engine import AutomationEngine
from .services.dispatcher import NotificationDispatcher
from .services.template_renderer import TemplateRenderer
from apps.settings_app.decorators import require_module

logger = logging.getLogger(__name__)


@login_required
@require_module('automation')
def rule_list_view(request):
    """عرض لوحة تحكم وقائمة قواعد الأتمتة وسير العمل"""
    module_filter = request.GET.get('module', '')
    rules = AutomationRule.objects.all()

    if module_filter:
        rules = rules.filter(module=module_filter)

    today = timezone.now().date()
    stats = {
        'total_rules': AutomationRule.objects.count(),
        'active_rules': AutomationRule.objects.filter(is_active=True).count(),
        'total_logs': AutomationLog.objects.count(),
        'today_logs': AutomationLog.objects.filter(created_at__date=today).count(),
    }

    # Fetch user's favorite templates + top used templates for quick access
    user_favorites = AutomationTemplate.objects.filter(favorited_by=request.user)
    if not user_favorites.exists():
        featured_templates = AutomationTemplate.objects.all()[:4]
    else:
        featured_templates = user_favorites[:4]

    context = {
        'rules': rules,
        'stats': stats,
        'selected_module': module_filter,
        'modules': AutomationRule.MODULE_CHOICES,
        'featured_templates': featured_templates,
        'total_templates_count': AutomationTemplate.objects.count(),
    }
    return render(request, 'automation/rule_list.html', context)


@login_required
@require_module('automation')
def template_library_view(request):
    """معرض ومكتبة قوالب الأتمتة الشاملة مع فلاتر التصنيفات والمفضلة والبحث"""
    category_filter = request.GET.get('category', '')
    channel_filter = request.GET.get('channel', '')
    search_query = request.GET.get('q', '').strip()
    show_favorites_only = request.GET.get('favorites', '') == '1'

    templates = AutomationTemplate.objects.all()

    if show_favorites_only:
        templates = templates.filter(favorited_by=request.user)

    if category_filter:
        templates = templates.filter(category=category_filter)

    if channel_filter:
        if channel_filter == 'email':
            templates = templates.filter(channel_email=True)
        elif channel_filter == 'whatsapp':
            templates = templates.filter(channel_whatsapp=True)
        elif channel_filter == 'in_app':
            templates = templates.filter(channel_in_app=True)
        elif channel_filter == 'sms':
            templates = templates.filter(channel_sms=True)

    if search_query:
        templates = templates.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(email_subject__icontains=search_query) |
            Q(message_template__icontains=search_query)
        )

    # Categories stats
    categories_counts = {}
    for cat_key, cat_name in AutomationTemplate.CATEGORY_CHOICES:
        categories_counts[cat_key] = AutomationTemplate.objects.filter(category=cat_key).count()

    user_fav_ids = set(request.user.favorite_automation_templates.values_list('id', flat=True))

    context = {
        'templates': templates,
        'total_count': templates.count(),
        'selected_category': category_filter,
        'selected_channel': channel_filter,
        'search_query': search_query,
        'show_favorites_only': show_favorites_only,
        'categories': AutomationTemplate.CATEGORY_CHOICES,
        'categories_counts': categories_counts,
        'user_fav_ids': user_fav_ids,
        'user_fav_count': len(user_fav_ids),
    }
    return render(request, 'automation/template_library.html', context)


@login_required
@require_POST
def template_toggle_favorite_view(request, pk):
    """تبديل إضافة/إزالة القالب من المفضلة بنقرة واحدة عبر HTMX"""
    tmpl = get_object_or_404(AutomationTemplate, pk=pk)
    if request.user in tmpl.favorited_by.all():
        tmpl.favorited_by.remove(request.user)
        is_fav = False
    else:
        tmpl.favorited_by.add(request.user)
        is_fav = True

    if request.headers.get('HX-Request'):
        if is_fav:
            btn_html = f'''<button type="submit" class="btn btn-sm btn-warning text-dark rounded-circle p-2 shadow-2xs" title="إزالة من المفضلة">
                <i class="bi bi-star-fill"></i>
            </button>'''
        else:
            btn_html = f'''<button type="submit" class="btn btn-sm btn-outline-secondary rounded-circle p-2 shadow-2xs" title="إضافة للمفضلة">
                <i class="bi bi-star"></i>
            </button>'''
        return HttpResponse(btn_html)

    return redirect('automation:template_library')


@login_required
@require_module('automation')
def rule_create_view(request):
    """إنشاء قاعدة أتمتة جديدة مع دعم التعبئة المسبقة من مكتبة القوالب"""
    if request.method == 'POST':
        form = AutomationRuleForm(request.POST)
        if form.is_valid():
            rule = form.save(commit=False)
            rule.created_by = request.user
            rule.save()
            form.save_m2m()
            messages.success(request, f"تم إنشاء وتفعيل قاعدة الأتمتة «{rule.name}» بنجاح!")
            return redirect('automation:rule_list')
    else:
        initial = {}
        template_id = request.GET.get('template_id')
        preset = request.GET.get('preset')

        if template_id:
            tmpl = get_object_or_404(AutomationTemplate, pk=template_id)
            tmpl.usage_count += 1
            tmpl.save(update_fields=['usage_count'])
            initial = {
                'name': tmpl.name,
                'description': tmpl.description,
                'module': tmpl.module,
                'trigger_type': tmpl.trigger_type,
                'relative_days': tmpl.relative_days,
                'periodic_interval': tmpl.periodic_interval,
                'threshold_amount': tmpl.threshold_amount,
                'channel_email': tmpl.channel_email,
                'channel_whatsapp': tmpl.channel_whatsapp,
                'channel_in_app': tmpl.channel_in_app,
                'channel_sms': tmpl.channel_sms,
                'notify_client': tmpl.notify_client,
                'notify_agent': tmpl.notify_agent,
                'notify_manager': tmpl.notify_manager,
                'notify_accountant': tmpl.notify_accountant,
                'notify_admins': tmpl.notify_admins,
                'specific_users': tmpl.specific_users.all(),
                'custom_emails': tmpl.custom_emails,
                'custom_phones': tmpl.custom_phones,
                'email_subject': tmpl.email_subject,
                'message_template': tmpl.message_template,
                'is_active': True,
            }
        elif preset:
            tmpl = AutomationTemplate.objects.filter(trigger_type__icontains=preset).first()
            if tmpl:
                initial = {
                    'name': tmpl.name,
                    'description': tmpl.description,
                    'module': tmpl.module,
                    'trigger_type': tmpl.trigger_type,
                    'relative_days': tmpl.relative_days,
                    'periodic_interval': tmpl.periodic_interval,
                    'threshold_amount': tmpl.threshold_amount,
                    'channel_email': tmpl.channel_email,
                    'channel_whatsapp': tmpl.channel_whatsapp,
                    'channel_in_app': tmpl.channel_in_app,
                    'channel_sms': tmpl.channel_sms,
                    'notify_client': tmpl.notify_client,
                    'notify_agent': tmpl.notify_agent,
                    'notify_manager': tmpl.notify_manager,
                    'notify_admins': tmpl.notify_admins,
                    'email_subject': tmpl.email_subject,
                    'message_template': tmpl.message_template,
                    'is_active': True,
                }

        form = AutomationRuleForm(initial=initial)

    return render(request, 'automation/rule_form.html', {'form': form, 'is_create': True})


@login_required
def rule_update_view(request, pk):
    """تعديل قاعدة أتمتة موجودة"""
    rule = get_object_or_404(AutomationRule, pk=pk)
    if request.method == 'POST':
        form = AutomationRuleForm(request.POST, instance=rule)
        if form.is_valid():
            form.save()
            messages.success(request, f"تم تحديث قاعدة الأتمتة «{rule.name}» بنجاح!")
            return redirect('automation:rule_list')
    else:
        form = AutomationRuleForm(instance=rule)

    return render(request, 'automation/rule_form.html', {'form': form, 'rule': rule, 'is_create': False})


@login_required
@require_POST
def rule_toggle_active_view(request, pk):
    """تبديل حالة تفعيل القاعدة بنقرة واحدة عبر HTMX"""
    rule = get_object_or_404(AutomationRule, pk=pk)
    rule.is_active = not rule.is_active
    rule.save(update_fields=['is_active'])

    if request.headers.get('HX-Request'):
        status_badge = '<span class="badge bg-success bg-opacity-10 text-success border border-success border-opacity-25 px-2 py-1 rounded-pill"><i class="bi bi-check-circle-fill me-1"></i> نشطة</span>' if rule.is_active else '<span class="badge bg-secondary bg-opacity-10 text-secondary border border-secondary border-opacity-25 px-2 py-1 rounded-pill"><i class="bi bi-pause-circle-fill me-1"></i> معطلة</span>'
        return HttpResponse(status_badge)

    messages.success(request, f"تم {'تفعيل' if rule.is_active else 'تعطيل'} القاعدة بنجاح.")
    return redirect('automation:rule_list')


@login_required
@require_POST
def rule_delete_view(request, pk):
    """حذف قاعدة أتمتة"""
    rule = get_object_or_404(AutomationRule, pk=pk)
    name = rule.name
    rule.delete()
    messages.success(request, f"تم حذف قاعدة الأتمتة «{name}» بنجاح.")
    return redirect('automation:rule_list')


@login_required
def rule_test_trigger_view(request, pk):
    """اختبار تشغيل فوري لقاعدة الأتمتة مع بيانات تجريبية"""
    rule = get_object_or_404(AutomationRule, pk=pk)
    
    ctx = {
        'company_name': TemplateRenderer.get_company_name(),
        'client_name': 'أحمد محمد علي (عميل تجريبي)',
        'client_phone': '01012345678',
        'client_email': request.user.email or 'client@example.com',
        'lead_source': 'Facebook Ads',
        'lead_stage': 'مهتم جداً',
        'agent_name': request.user.get_full_name() or request.user.username,
        'agent_email': request.user.email or 'agent@example.com',
        'contract_number': 'CNT-2026-99',
        'contract_amount': '4,500,000.00 ج.م',
        'unit_number': 'A-402',
        'unit_type': 'شقة سكنية',
        'project_name': 'كمبوند الروضة',
        'installment_amount': '150,000.00 ج.م',
        'due_date': timezone.now().strftime('%Y/%m/%d'),
        'overdue_days': 5,
        'total_monthly_collections': '12,450,000.00 ج.م',
        'total_monthly_contracts_amount': '28,900,000.00 ج.م',
        'total_monthly_contracts_count': 14,
        'total_monthly_leads_count': 185,
        'current_month': timezone.now().strftime('%B %Y'),
    }

    try:
        res = NotificationDispatcher.dispatch(rule, ctx, None)
        messages.success(request, f"تم اختبار القاعدة بنجاح! القنوات المستخدمة: {', '.join(res.get('channels', [])) or 'لا يوجد'}")
    except Exception as e:
        messages.error(request, f"حدث خطأ أثناء اختبار القاعدة: {str(e)}")

    return redirect('automation:rule_list')


@login_required
def log_list_view(request):
    """سجل تاريخ تنفيذ الأتمتة والرسائل المرسلة"""
    logs = AutomationLog.objects.select_related('rule').all()
    
    status_filter = request.GET.get('status')
    if status_filter:
        logs = logs.filter(status=status_filter)

    rule_filter = request.GET.get('rule_id')
    if rule_filter:
        logs = logs.filter(rule_id=rule_filter)

    context = {
        'logs': logs[:100],
        'total_count': logs.count(),
        'rules': AutomationRule.objects.all(),
        'selected_status': status_filter,
        'selected_rule': rule_filter,
    }
    return render(request, 'automation/log_list.html', context)
