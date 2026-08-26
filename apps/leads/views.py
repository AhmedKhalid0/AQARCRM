"""Leads Views - CRUD + Kanban Pipeline"""
import json
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.db.models import Q, Count
from django.core.paginator import Paginator
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST
from django.utils import timezone

from .models import Lead, LeadSource, LeadAuditLog, LeadDocument
from .forms import LeadForm, LeadQuickForm
from apps.pipeline.models import Stage, LeadStageHistory
from apps.accounts.permissions import has_role
from apps.activities.models import Activity
from apps.sms.models import SMSTemplate
from django.conf import settings


def _get_lead_queryset(user):
    """Helper: Get leads filtered by user role.
    Managers and Admins see all leads.
    Sales agents see leads assigned to them or created by them.
    """
    qs = Lead.objects.select_related(
        'assigned_to', 'current_stage', 'source', 'broker',
        'preferred_project', 'preferred_unit_type', 'created_by',
    )
    if not hasattr(user, 'profile'):
        return qs.filter(Q(assigned_to=user) | Q(created_by=user))
    if user.profile.is_admin or user.profile.is_manager:
        return qs
    return qs.filter(Q(assigned_to=user) | Q(created_by=user))


@login_required
def lead_list_view(request):
    """قائمة العملاء مع بحث وفلترة وتصنيف الجدية وتنبيهات الإهمال"""
    from .services import get_stale_leads_queryset
    from apps.settings_app.models import SystemSettings

    base_leads = _get_lead_queryset(request.user).filter(is_active=True)
    leads = base_leads

    # Stale Leads calculations
    settings = SystemSettings.get_settings()
    stale_days = settings.stale_lead_days or 5
    stale_qs = get_stale_leads_queryset(base_leads, days=stale_days)
    stale_count = stale_qs.count()

    # Stale Filter
    is_stale_filter = request.GET.get('stale') == '1' or request.GET.get('filter') == 'stale'
    if is_stale_filter:
        leads = stale_qs

    # Tier Filter
    tier_filter = request.GET.get('tier', '')
    if tier_filter in ('ready', 'interested', 'inquiry') and not is_stale_filter:
        leads = leads.filter(score_tier=tier_filter)

    # Search
    search = request.GET.get('search', '').strip()
    if search:
        leads = leads.filter(
            Q(full_name__icontains=search) |
            Q(phone__icontains=search) |
            Q(email__icontains=search)
        )

    # Filters
    stage_filter = request.GET.get('stage', '')
    if stage_filter:
        leads = leads.filter(current_stage_id=stage_filter)

    source_filter = request.GET.get('source', '')
    if source_filter:
        leads = leads.filter(source_id=source_filter)

    assigned_filter = request.GET.get('assigned', '')
    if assigned_filter:
        leads = leads.filter(assigned_to_id=assigned_filter)

    broker_filter = request.GET.get('broker', '')
    if broker_filter:
        leads = leads.filter(broker_id=broker_filter)

    stages = Stage.objects.filter(is_active=True)
    sources = LeadSource.objects.filter(is_active=True)

    from apps.brokers.models import BrokerCompany
    brokers = BrokerCompany.objects.filter(is_active=True).order_by('name')

    from django.contrib.auth.models import User
    is_manager = request.user.profile.role.name in ['admin', 'sales_manager']
    agents = User.objects.filter(is_active=True).order_by('first_name') if is_manager else []

    # Lead Tier KPI counts
    total_count = base_leads.count()
    ready_count = base_leads.filter(score_tier='ready').count()
    interested_count = base_leads.filter(score_tier='interested').count()
    inquiry_count = base_leads.filter(score_tier='inquiry').count()

    paginator = Paginator(leads, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'leads': page_obj,
        'page_obj': page_obj,
        'stages': stages,
        'sources': sources,
        'brokers': brokers,
        'search': search,
        'stage_filter': stage_filter,
        'source_filter': source_filter,
        'assigned_filter': assigned_filter,
        'broker_filter': broker_filter,
        'tier_filter': tier_filter,
        'is_stale_filter': is_stale_filter,
        'stale_count': stale_count,
        'stale_days': stale_days,
        'total_count': total_count,
        'ready_count': ready_count,
        'interested_count': interested_count,
        'inquiry_count': inquiry_count,
        'agents': agents,
        'is_manager': is_manager,
        'sms_templates': SMSTemplate.objects.filter(is_active=True),
    }
    return render(request, 'leads/lead_list.html', context)


@login_required
def lead_create_view(request):
    """إنشاء عميل جديد"""
    from apps.settings_app.models import SystemSettings
    sys_settings = SystemSettings.get_settings()
    plan = sys_settings.subscription_plan

    if plan and plan.max_leads_monthly > 0:
        now_dt = timezone.now()
        leads_this_month = Lead.objects.filter(
            created_at__year=now_dt.year,
            created_at__month=now_dt.month
        ).count()
        if leads_this_month >= plan.max_leads_monthly:
            messages.error(
                request,
                f'⚠️ لقد وصلت إلى الحد الأقصى الشهري للعملاء في باقتك الحالية ({plan.name_ar}: {plan.max_leads_monthly} عميل/شهر). يرجى الترقية لإضافة عملاء جدد.'
            )
            return redirect('lead_list')

    if request.method == 'POST':
        form = LeadForm(request.POST)
        if form.is_valid():
            lead = form.save(commit=False)
            lead.created_by = request.user
            lead.is_active = True
            lead.save()
            
            # Auto-assign if not assigned
            if not lead.assigned_to:
                from .distribution import auto_assign_lead
                auto_assign_lead(lead)
            
            # Record initial stage
            LeadStageHistory.objects.create(
                lead=lead,
                from_stage=None,
                to_stage=lead.current_stage,
                changed_by=request.user,
                notes='تم إنشاء العميل',
            )
            messages.success(request, f'تم إضافة العميل "{lead.full_name}" بنجاح.')
            return redirect('lead_detail', pk=lead.pk)
    else:
        form = LeadForm()
        # Auto-assign to current user if sales_agent
        if request.user.profile.role.name == 'sales_agent':
            form.fields['assigned_to'].initial = request.user

    return render(request, 'leads/lead_form.html', {
        'form': form, 'title': 'إضافة عميل جديد', 'is_create': True,
    })


@login_required
def lead_detail_view(request, pk):
    """تفاصيل العميل"""
    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)
    activities = lead.activities.select_related('activity_type', 'created_by', 'assigned_to').order_by('-scheduled_at')[:20]
    stage_history = lead.stage_history.select_related('from_stage', 'to_stage', 'changed_by').order_by('-changed_at')[:20]
    stages = Stage.objects.filter(is_active=True)
    
    from .services import get_unit_suggestions
    from apps.activities.models import ActivityType
    from apps.payments.models import Invoice
    suggestions = get_unit_suggestions(lead, limit=5)
    activity_types = ActivityType.objects.filter(is_active=True)
    invoices = Invoice.objects.filter(lead=lead).select_related(
        'unit', 'unit__project', 'payment_plan'
    ).order_by('-created_at')
    
    audit_logs = lead.audit_logs.select_related('user').order_by('-created_at')[:30]

    from django.contrib.auth.models import User
    is_manager = has_role(request.user, ['admin', 'sales_manager'])
    agents = User.objects.filter(is_active=True).order_by('first_name') if is_manager else []

    from apps.activities.models import WhatsAppTemplate
    from apps.activities.seed_templates import seed_default_whatsapp_templates
    from apps.projects.models import Project, Unit
    from apps.brokers.models import BrokerCompany, BrokerCommission
    from apps.sms.models import SMSTemplate, SMSMessageLog, SMSGatewayConfig
    seed_default_whatsapp_templates()
    SMSTemplate.seed_default_templates()

    whatsapp_templates = WhatsAppTemplate.objects.filter(is_active=True).order_by('order', 'title')
    sms_templates = SMSTemplate.objects.filter(is_active=True).order_by('category', 'title')
    sms_logs = SMSMessageLog.objects.filter(lead=lead).select_related('sent_by').order_by('-sent_at')
    sms_config = SMSGatewayConfig.get_solo()

    all_projects = Project.objects.filter(is_active=True).order_by('name')
    all_units = Unit.objects.filter(is_active=True).select_related('project')[:100]
    client_requests = lead.requests.select_related('status', 'preferred_unit_type', 'preferred_project', 'selected_unit').order_by('-created_at')
    
    from apps.brokers.models import BrokerCompany, BrokerCommission, BrokerUnitHold
    from django.db.models import Q
    brokers = BrokerCompany.objects.filter(is_active=True).order_by('name') if is_manager else []
    broker_commissions = BrokerCommission.objects.filter(invoice__lead=lead).select_related('broker', 'invoice').order_by('-created_at')

    unit_holds = BrokerUnitHold.objects.filter(
        Q(lead=lead) | (Q(client_phone=lead.phone) & ~Q(client_phone=''))
    ).select_related('unit', 'unit__project', 'unit__unit_type', 'broker', 'broker_employee').order_by('-hold_start')
    active_unit_holds = [h for h in unit_holds if h.is_active_hold]

    context = {
        'lead': lead,
        'activities': activities,
        'stage_history': stage_history,
        'stages': stages,
        'suggestions': suggestions,
        'activity_types': activity_types,
        'invoices': invoices,
        'client_requests': client_requests,
        'audit_logs': audit_logs,
        'agents': agents,
        'brokers': brokers,
        'broker_commissions': broker_commissions,
        'unit_holds': unit_holds,
        'active_unit_holds': active_unit_holds,
        'is_manager': is_manager,
        'whatsapp_templates': whatsapp_templates,
        'sms_templates': sms_templates,
        'sms_logs': sms_logs,
        'sms_config': sms_config,
        'all_projects': all_projects,
        'all_units': all_units,
    }
    return render(request, 'leads/lead_detail.html', context)


@login_required
def lead_update_view(request, pk):
    """تعديل بيانات العميل"""
    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)
    old_stage = lead.current_stage
    
    # Store old values for audit
    from django.forms.models import model_to_dict
    old_values = model_to_dict(lead)

    if request.method == 'POST':
        form = LeadForm(request.POST, instance=lead)
        if form.is_valid():
            lead = form.save()
            
            # Track stage change
            if lead.current_stage != old_stage:
                LeadStageHistory.objects.create(
                    lead=lead,
                    from_stage=old_stage,
                    to_stage=lead.current_stage,
                    changed_by=request.user,
                )
                
            # Track general changes
            new_values = model_to_dict(lead)
            changes = []
            for field, new_val in new_values.items():
                old_val = old_values.get(field)
                if old_val != new_val and field not in ['updated_at', 'current_stage']:
                    changes.append(f"{field}: '{old_val}' -> '{new_val}'")
                    
            if changes:
                import json
                LeadAuditLog.objects.create(
                    lead=lead,
                    user=request.user,
                    action='تحديث بيانات العميل',
                    changes=json.dumps(changes, ensure_ascii=False)
                )

            messages.success(request, 'تم تحديث بيانات العميل بنجاح.')
            return redirect('lead_detail', pk=lead.pk)
    else:
        form = LeadForm(instance=lead)

    return render(request, 'leads/lead_form.html', {
        'form': form, 'title': f'تعديل - {lead.full_name}', 'is_create': False, 'lead': lead,
    })


# ========================
# Pipeline Kanban Views
# ========================

@login_required
def pipeline_view(request):
    """عرض Kanban / List لمسار المبيعات"""
    from django.contrib.auth.models import User

    view_mode = request.GET.get('view', 'kanban')
    stages = Stage.objects.filter(is_active=True)
    leads = _get_lead_queryset(request.user).filter(is_active=True)

    # ── Filters ──
    agent_filter = request.GET.get('agent', '')
    source_filter = request.GET.get('source', '')
    search_filter = request.GET.get('search', '')

    if agent_filter:
        leads = leads.filter(assigned_to_id=agent_filter)
    if source_filter:
        leads = leads.filter(source_id=source_filter)
    if search_filter:
        leads = leads.filter(
            Q(full_name__icontains=search_filter) |
            Q(phone__icontains=search_filter) |
            Q(email__icontains=search_filter)
        )

    # Overall KPIs for the pipeline
    total_pipeline_leads = leads.count()
    new_leads_count = leads.filter(current_stage__is_default=True).count()
    active_negotiations_count = leads.filter(current_stage__is_won=False, current_stage__is_lost=False, current_stage__is_default=False).count()
    won_deals_count = leads.filter(current_stage__is_won=True).count()

    # Build stage columns with lead counts
    pipeline_data = []
    for stage in stages:
        stage_leads = leads.filter(current_stage=stage).select_related('current_stage', 'source', 'assigned_to')
        pipeline_data.append({
            'stage': stage,
            'leads': stage_leads[:50],
            'count': stage_leads.count(),
        })

    # Sources for filter + quick-add modal
    sources = LeadSource.objects.filter(is_active=True)
    quick_form = LeadQuickForm()

    # Agents list (admin/manager can filter by salesman)
    is_manager = has_role(request.user, ['admin', 'sales_manager'])
    agents = User.objects.filter(is_active=True).order_by('first_name') if is_manager else []

    # For list view — paginated all leads
    all_leads_qs = leads.select_related('current_stage', 'source', 'assigned_to').order_by('current_stage__order', '-created_at')
    paginator = Paginator(all_leads_qs, 50)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Lost stage IDs (for loss reason modal)
    lost_stage_ids = list(Stage.objects.filter(is_lost=True).values_list('id', flat=True))

    context = {
        'pipeline_data': pipeline_data,
        'stages': stages,
        'sources': sources,
        'agents': agents,
        'is_manager': is_manager,
        'quick_form': quick_form,
        'view_mode': view_mode,
        'all_leads': page_obj,
        'page_obj': page_obj,
        'lost_stage_ids': json.dumps(lost_stage_ids),
        'agent_filter': agent_filter,
        'source_filter': source_filter,
        'search_filter': search_filter,
        'total_pipeline_leads': total_pipeline_leads,
        'new_leads_count': new_leads_count,
        'active_negotiations_count': active_negotiations_count,
        'won_deals_count': won_deals_count,
    }
    return render(request, 'pipeline/kanban.html', context)


@login_required
def pipeline_move_lead(request, pk):
    """HTMX: نقل عميل بين المراحل (Drag & Drop)"""
    if request.method != 'POST':
        return HttpResponse(status=405)

    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)
    new_stage_id = request.POST.get('stage_id')
    loss_reason = request.POST.get('loss_reason', '')

    if not new_stage_id:
        return HttpResponse(status=400)

    new_stage = get_object_or_404(Stage, pk=new_stage_id, is_active=True)
    old_stage = lead.current_stage

    if old_stage != new_stage:
        lead.current_stage = new_stage
        # Save loss reason if moving to lost stage
        if new_stage.is_lost and loss_reason:
            lead.loss_reason = loss_reason
            lead.save(update_fields=['current_stage', 'loss_reason', 'updated_at'])
        else:
            lead.save(update_fields=['current_stage', 'updated_at'])
        notes = loss_reason if new_stage.is_lost else ''
        LeadStageHistory.objects.create(
            lead=lead,
            from_stage=old_stage,
            to_stage=new_stage,
            changed_by=request.user,
            notes=notes,
        )

    # Return updated lead card HTML
    html = render_to_string('pipeline/partials/_lead_card.html', {
        'lead': lead,
    }, request=request)
    return HttpResponse(html)


@login_required
@require_POST
def inline_change_stage(request, pk):
    """AJAX: تغيير مرحلة العميل من أي dropdown في الصفحة"""
    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)
    new_stage_id = request.POST.get('stage_id')
    loss_reason = request.POST.get('loss_reason', '')
    notes = request.POST.get('notes', '')

    if not new_stage_id:
        return JsonResponse({'error': 'missing stage_id'}, status=400)

    new_stage = get_object_or_404(Stage, pk=new_stage_id, is_active=True)
    old_stage = lead.current_stage

    if old_stage != new_stage:
        lead.current_stage = new_stage
        update_fields = ['current_stage', 'updated_at']
        if new_stage.is_lost and loss_reason:
            lead.loss_reason = loss_reason
            update_fields.append('loss_reason')
            notes = notes or loss_reason
        lead.save(update_fields=update_fields)
        LeadStageHistory.objects.create(
            lead=lead,
            from_stage=old_stage,
            to_stage=new_stage,
            changed_by=request.user,
            notes=notes,
        )

    return JsonResponse({
        'ok': True,
        'stage_name': new_stage.name_ar,
        'stage_color': new_stage.color,
        'is_lost': new_stage.is_lost,
    })


@login_required
def pipeline_quick_add(request):
    """HTMX: إضافة عميل سريع من الـ Kanban"""
    if request.method != 'POST':
        return HttpResponse(status=405)

    form = LeadQuickForm(request.POST)
    if form.is_valid():
        lead = form.save(commit=False)
        lead.created_by = request.user
        lead.is_active = True
        if not lead.assigned_to:
            lead.assigned_to = request.user
        lead.save()
        LeadStageHistory.objects.create(
            lead=lead,
            from_stage=None,
            to_stage=lead.current_stage,
            changed_by=request.user,
            notes='تم إنشاء العميل (إضافة سريعة)',
        )
        # Return the new lead card
        html = render_to_string('pipeline/partials/_lead_card.html', {
            'lead': lead,
        }, request=request)
        response = HttpResponse(html)
        response['HX-Trigger'] = 'leadAdded'
        return response
    else:
        return HttpResponse(
            render_to_string('pipeline/partials/_quick_add_form.html', {
                'quick_form': form,
            }, request=request)
        )


@login_required
def lead_change_stage(request, pk):
    """HTMX: تغيير مرحلة العميل من صفحة التفاصيل"""
    if request.method != 'POST':
        return HttpResponse(status=405)

    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)
    new_stage_id = request.POST.get('stage_id')
    notes = request.POST.get('notes', '')
    loss_reason = request.POST.get('loss_reason', '')

    if not new_stage_id:
        return HttpResponse(status=400)

    new_stage = get_object_or_404(Stage, pk=new_stage_id, is_active=True)
    old_stage = lead.current_stage

    if old_stage != new_stage:
        lead.current_stage = new_stage
        update_fields = ['current_stage', 'updated_at']
        if new_stage.is_lost and loss_reason:
            lead.loss_reason = loss_reason
            update_fields.append('loss_reason')
            notes = notes or loss_reason
        lead.save(update_fields=update_fields)
        LeadStageHistory.objects.create(
            lead=lead,
            from_stage=old_stage,
            to_stage=new_stage,
            changed_by=request.user,
            notes=notes,
        )

    # Return updated stage timeline
    stage_history = LeadStageHistory.objects.filter(lead=lead).select_related(
        'from_stage', 'to_stage', 'changed_by'
    ).order_by('-changed_at')[:20]
    stages = Stage.objects.filter(is_active=True)

    html = render_to_string('leads/partials/_stage_timeline.html', {
        'lead': lead,
        'stage_history': stage_history,
        'stages': stages,
    }, request=request)
    return HttpResponse(html)

@login_required
def lead_document_upload_view(request, pk):
    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)
    if request.method == 'POST':
        from .forms import LeadDocumentForm
        form = LeadDocumentForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.lead = lead
            doc.uploaded_by = request.user
            doc.save()
            messages.success(request, 'تم رفع المستند بنجاح.')
        else:
            messages.error(request, 'خطأ في رفع المستند. يرجى المحاولة مرة أخرى.')
    return redirect('lead_detail', pk=lead.pk)

@login_required
def lead_export_view(request):
    import openpyxl
    from django.http import HttpResponse
    from django.utils.timezone import now
    
    queryset = _get_lead_queryset(request.user)
    
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'Leads'
    
    # Header
    columns = [
        'الاسم الأول', 'اسم العائلة', 'البريد الإلكتروني', 'رقم الهاتف',
        'الحالة', 'المرحلة', 'المصدر', 'ميزانية من', 'ميزانية إلى', 'المسؤول'
    ]
    worksheet.append(columns)
    
    for lead in queryset:
        worksheet.append([
            lead.full_name,
            '',
            lead.email,
            lead.phone,
            'نشط' if lead.is_active else 'غير نشط',
            lead.current_stage.name_ar if lead.current_stage else '',
            lead.source.name_ar if lead.source else '',
            lead.budget_min,
            lead.budget_max,
            lead.assigned_to.get_full_name() if lead.assigned_to else ''
        ])
        
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="leads_export_{now().strftime("%Y%m%d")}.xlsx"'
    workbook.save(response)
    return response


# ─── API: Phone Duplicate Check ───────────────────────────────────────────────

@login_required
def check_phone_api(request):
    """API: Check if phone number already exists in leads."""
    phone = request.GET.get('phone', '').strip()
    if not phone or len(phone) < 8:
        return JsonResponse({'exists': False})

    # Exclude current lead if editing
    lead_id = request.GET.get('exclude', None)
    qs = Lead.objects.filter(Q(phone=phone) | Q(phone_alt=phone))
    if lead_id:
        qs = qs.exclude(pk=lead_id)

    lead = qs.first()
    if lead:
        return JsonResponse({
            'exists': True,
            'name': lead.full_name,
            'id': lead.pk,
        })
    return JsonResponse({'exists': False})


# ─── Assign Lead to Agent ──────────────────────────────────────────────────────

@login_required
@require_POST
def assign_lead_view(request, pk):
    """Quick assign a lead to a sales agent. Admin/Manager only."""
    if not has_role(request.user, ['admin', 'sales_manager']):
        return JsonResponse({'error': 'ليس لديك صلاحية'}, status=403)

    lead = get_object_or_404(Lead, pk=pk)
    from django.contrib.auth.models import User
    agent_id = request.POST.get('agent_id')

    old_agent_name = lead.assigned_to.get_full_name() if lead.assigned_to else "غير مُعيّن"

    if agent_id:
        agent = get_object_or_404(User, pk=agent_id, is_active=True)
        lead.assigned_to = agent
        lead.save(update_fields=['assigned_to', 'updated_at'])
        
        import json
        LeadAuditLog.objects.create(
            lead=lead,
            user=request.user,
            action='تغيير البائع المسؤول',
            changes=json.dumps([f"البائع المسؤول: '{old_agent_name}' -> '{agent.get_full_name()}'"], ensure_ascii=False)
        )
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok', 'agent_name': agent.get_full_name()})
        messages.success(request, f'تم تعيين {lead.full_name} للبائع {agent.get_full_name()}.')
    else:
        lead.assigned_to = None
        lead.save(update_fields=['assigned_to', 'updated_at'])
        
        import json
        if old_agent_name != "غير مُعيّن":
            LeadAuditLog.objects.create(
                lead=lead,
                user=request.user,
                action='إزالة تعيين البائع',
                changes=json.dumps([f"إزالة البائع المسؤول: '{old_agent_name}' -> 'غير مُعيّن'"], ensure_ascii=False)
            )

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok', 'agent_name': ''})
        messages.success(request, f'تم إزالة البائع من {lead.full_name}.')

    return redirect('lead_detail', pk=pk)


# ─── Assign Lead to Broker ──────────────────────────────────────────────────

@login_required
@require_POST
def assign_broker_view(request, pk):
    """Quick assign or change broker for a lead. Admin/Manager only."""
    if not has_role(request.user, ['admin', 'sales_manager']):
        return JsonResponse({'error': 'ليس لديك صلاحية'}, status=403)

    lead = get_object_or_404(Lead, pk=pk)
    from apps.brokers.models import BrokerCompany
    broker_id = request.POST.get('broker_id')

    old_broker_name = lead.broker.name if lead.broker else "بدون وسيط (مباشر)"

    if broker_id:
        broker = get_object_or_404(BrokerCompany, pk=broker_id, is_active=True)
        lead.broker = broker
        lead.save(update_fields=['broker', 'updated_at'])
        
        LeadAuditLog.objects.create(
            lead=lead,
            user=request.user,
            action='تغيير وسيط التعاقد / البروكر',
            changes=json.dumps([f"وسيط التعاقد: '{old_broker_name}' -> '{broker.name}'"], ensure_ascii=False)
        )
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({
                'status': 'ok',
                'broker_id': broker.id,
                'broker_name': broker.name,
                'broker_rate': str(broker.default_commission_rate),
                'contact_person': broker.contact_person,
                'phone': broker.phone,
            })
        messages.success(request, f'تم ربط العميل {lead.full_name} بشركة البروكر {broker.name}.')
    else:
        lead.broker = None
        lead.save(update_fields=['broker', 'updated_at'])
        
        if old_broker_name != "بدون وسيط (مباشر)":
            LeadAuditLog.objects.create(
                lead=lead,
                user=request.user,
                action='إزالة وسيط التعاقد',
                changes=json.dumps([f"إزالة الوسيط: '{old_broker_name}' -> 'بدون وسيط (مباشر)'"], ensure_ascii=False)
            )
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok', 'broker_name': 'مباشر (بدون وسيط)'})
        messages.success(request, f'تم إزالة وسيط التعاقد عن العميل {lead.full_name}.')

    return redirect('lead_detail', pk=lead.pk)


# ─── Lead Detail API (for Kanban popup) ───────────────────────────────────────

@login_required
def lead_detail_api(request, pk):
    """Return lead details as JSON for kanban popup."""
    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)

    activities = list(lead.activities.order_by('-scheduled_at')[:5].values(
        'id', 'title', 'activity_type', 'scheduled_at', 'is_completed',
    ))
    # Convert datetime to string for JSON
    for act in activities:
        act['date'] = act.pop('scheduled_at').strftime('%Y/%m/%d') if act.get('scheduled_at') else ''

    invoices = list(lead.invoices.select_related('unit').values(
        'id', 'invoice_number', 'total_amount', 'paid_amount', 'status',
        'unit__unit_number',
    )[:5])

    data = {
        'id': lead.pk,
        'full_name': lead.full_name,
        'phone': lead.phone,
        'phone_alt': lead.phone_alt,
        'email': lead.email,
        'stage': lead.current_stage.name_ar,
        'stage_color': lead.current_stage.color,
        'source': lead.source.name_ar if lead.source else '',
        'assigned_to': lead.assigned_to.get_full_name() if lead.assigned_to else '',
        'budget_min': str(lead.budget_min) if lead.budget_min else '',
        'budget_max': str(lead.budget_max) if lead.budget_max else '',
        'monthly_income': str(lead.monthly_income) if lead.monthly_income else '',
        'preferred_project': lead.preferred_project.name if lead.preferred_project else '',
        'preferred_unit_type': lead.preferred_unit_type.name_ar if lead.preferred_unit_type else '',
        'notes': lead.notes,
        'created_at': lead.created_at.strftime('%Y/%m/%d'),
        'activities': activities,
        'invoices': invoices,
        'score': lead.score,
        'score_tier': lead.score_tier,
        'score_tier_ar': lead.score_tier_display_ar,
    }
    return JsonResponse(data)


@login_required
@require_POST
def lead_recalculate_score_view(request, pk):
    """AJAX / POST: Recalculate lead quality score."""
    from .scoring import calculate_lead_score
    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)
    score, tier, breakdown = calculate_lead_score(lead, save=True)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'status': 'ok',
            'score': score,
            'tier': tier,
            'tier_ar': lead.score_tier_display_ar,
            'badge_color': lead.score_badge_color,
            'badge_icon': lead.score_badge_icon,
            'breakdown': breakdown,
        })
    messages.success(request, f'تم تحديث تقييم العميل بنجاح ({lead.score_tier_display_ar} - {score} نقطة).')
    return redirect('lead_detail', pk=pk)


# ─── API: Fast Asynchronous Lead Search ───────────────────────────────────────

@login_required
def api_lead_search(request):
    """
    Fast asynchronous autocomplete API for searching leads.
    Searches across full_name, phone, phone_alt, national_id, email.
    Supports ?q=term&limit=15
    """
    q = request.GET.get('q', '').strip()
    limit = min(int(request.GET.get('limit', 15)), 50)

    qs = _get_lead_queryset(request.user).filter(is_active=True)

    if q:
        qs = qs.filter(
            Q(full_name__icontains=q) |
            Q(phone__icontains=q) |
            Q(phone_alt__icontains=q) |
            Q(national_id__icontains=q) |
            Q(email__icontains=q)
        )
    else:
        qs = qs.order_by('-created_at')

    leads = qs[:limit]
    results = []
    for l in leads:
        stage_name = l.current_stage.name_ar if l.current_stage else ''
        stage_color = l.current_stage.color if l.current_stage else '#64748b'
        phone_display = l.phone or l.phone_alt or ''
        results.append({
            'id': l.pk,
            'full_name': l.full_name,
            'phone': phone_display,
            'email': l.email or '',
            'national_id': l.national_id or '',
            'stage': stage_name,
            'stage_color': stage_color,
            'score_tier': l.score_tier,
            'broker_id': l.broker_id if l.broker else None,
            'broker_name': l.broker.name if l.broker else '',
            'broker_rate': str(l.broker.default_commission_rate) if l.broker else '',
            'text': f"{l.full_name} ({phone_display})" if phone_display else l.full_name,
        })

    return JsonResponse({'results': results, 'count': len(results)})


# ─── Deduplication & Merge Views ──────────────────────────────────────────────

@login_required
def api_check_duplicate(request):
    """
    Live API endpoint called via debounced AJAX while typing in lead form.
    Checks phone, phone_alt, national_id, email and returns matching leads.
    """
    phone = request.GET.get('phone', '').strip()
    phone_alt = request.GET.get('phone_alt', '').strip()
    national_id = request.GET.get('national_id', '').strip()
    email = request.GET.get('email', '').strip()
    exclude_id = request.GET.get('exclude_id')

    if exclude_id and exclude_id.isdigit():
        exclude_id = int(exclude_id)
    else:
        exclude_id = None

    from .deduplication import find_duplicate_leads
    matches = find_duplicate_leads(
        phone=phone,
        phone_alt=phone_alt,
        national_id=national_id,
        email=email,
        exclude_id=exclude_id
    )

    return JsonResponse({
        'has_duplicate': len(matches) > 0,
        'count': len(matches),
        'matches': matches,
    })


@login_required
def lead_duplicates_view(request):
    """
    Dashboard scanner listing all duplicate leads clusters in the CRM.
    """
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية الوصول لصفحة فحص العملاء المكررين.')
        return redirect('lead_list')

    scan_type = request.GET.get('type', 'all')
    from .deduplication import scan_all_duplicates

    if scan_type in ['phone', 'national_id', 'email']:
        group_by = [scan_type]
    else:
        group_by = ['phone', 'national_id', 'email']

    scan_data = scan_all_duplicates(group_by=group_by)

    context = {
        'title': 'كشف وحصر العملاء المكررين',
        'groups': scan_data['groups'],
        'groups_count': scan_data['groups_count'],
        'affected_leads_count': scan_data['affected_leads_count'],
        'scan_type': scan_type,
    }
    return render(request, 'leads/duplicate_list.html', context)


@login_required
def lead_merge_view(request, primary_id=None, secondary_id=None):
    """
    Side-by-side comparison and merge execution view.
    GET: Displays side-by-side comparison of two leads and resolution form.
    POST: Executes atomic merge into the chosen primary lead.
    """
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية دمج العملاء.')
        return redirect('lead_list')

    from .deduplication import merge_leads

    if request.method == 'POST':
        p_id = request.POST.get('primary_id')
        s_id = request.POST.get('secondary_id')

        primary_lead = get_object_or_404(Lead, pk=p_id)
        secondary_lead = get_object_or_404(Lead, pk=s_id)

        field_overrides = {
            'chosen_full_name': request.POST.get('chosen_full_name'),
            'chosen_phone': request.POST.get('chosen_phone'),
            'chosen_phone_alt': request.POST.get('chosen_phone_alt', ''),
            'chosen_email': request.POST.get('chosen_email', ''),
            'chosen_national_id': request.POST.get('chosen_national_id', ''),
            'chosen_assigned_id': request.POST.get('chosen_assigned_id') or None,
            'chosen_stage_id': request.POST.get('chosen_stage_id') or None,
            'custom_notes': request.POST.get('custom_notes', ''),
        }
        notes_action = request.POST.get('notes_merge_option', 'combine')

        stats = merge_leads(
            primary_lead=primary_lead,
            duplicate_leads=[secondary_lead],
            user=request.user,
            field_overrides=field_overrides,
            notes_action=notes_action
        )

        messages.success(
            request,
            f"✅ تم دمج العميل #{secondary_lead.id} ({secondary_lead.full_name}) بنجاح مع العميل الأساسي #{primary_lead.id} ({primary_lead.full_name}). "
            f"تم نقل {stats['activities_transferred']} نشاط، {stats['invoices_transferred']} فاتورة، {stats['requests_transferred']} طلب، {stats['documents_transferred']} مستند."
        )
        return redirect('lead_detail', pk=primary_lead.id)

    # GET request — prepare comparison view
    if not primary_id or not secondary_id:
        messages.error(request, 'يرجى تحديد العميلين المراد دمجهما.')
        return redirect('lead_duplicates')

    primary_lead = get_object_or_404(Lead.objects.select_related('current_stage', 'assigned_to', 'source', 'preferred_project', 'preferred_unit_type'), pk=primary_id)
    secondary_lead = get_object_or_404(Lead.objects.select_related('current_stage', 'assigned_to', 'source', 'preferred_project', 'preferred_unit_type'), pk=secondary_id)

    # Calculate counts of transferred entities
    from apps.activities.models import Activity
    from apps.payments.models import Invoice
    from apps.client_requests.models import ClientRequest

    dup_activities_count = Activity.objects.filter(lead=secondary_lead).count()
    dup_invoices_count = Invoice.objects.filter(lead=secondary_lead).count()
    dup_requests_count = ClientRequest.objects.filter(lead=secondary_lead).count()
    dup_docs_count = LeadDocument.objects.filter(lead=secondary_lead).count()

    context = {
        'title': f'دمج العميل #{secondary_lead.id} مع العميل #{primary_lead.id}',
        'primary_lead': primary_lead,
        'duplicate_lead': secondary_lead,
        'duplicate_activities_count': dup_activities_count,
        'duplicate_invoices_count': dup_invoices_count,
        'duplicate_requests_count': dup_requests_count,
        'duplicate_docs_count': dup_docs_count,
    }
    return render(request, 'leads/lead_merge.html', context)



