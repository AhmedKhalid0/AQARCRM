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

from .models import Lead, LeadSource
from .forms import LeadForm, LeadQuickForm
from apps.pipeline.models import Stage, LeadStageHistory
from apps.accounts.permissions import has_role
from apps.activities.models import Activity


def _get_lead_queryset(user):
    """Helper: Get leads filtered by user role."""
    qs = Lead.objects.select_related(
        'assigned_to', 'current_stage', 'source',
        'preferred_project', 'preferred_unit_type', 'created_by',
    )
    role = user.profile.role.name
    if role in ('admin', 'sales_manager'):
        return qs
    return qs.filter(assigned_to=user)


@login_required
def lead_list_view(request):
    """قائمة العملاء مع بحث وفلترة"""
    leads = _get_lead_queryset(request.user).filter(is_active=True)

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

    stages = Stage.objects.filter(is_active=True)
    sources = LeadSource.objects.filter(is_active=True)

    from django.contrib.auth.models import User
    is_manager = request.user.profile.role.name in ['admin', 'sales_manager']
    agents = User.objects.filter(is_active=True).order_by('first_name') if is_manager else []

    total_count = leads.count()
    paginator = Paginator(leads, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'leads': page_obj,
        'page_obj': page_obj,
        'stages': stages,
        'sources': sources,
        'search': search,
        'stage_filter': stage_filter,
        'source_filter': source_filter,
        'assigned_filter': assigned_filter,
        'total_count': total_count,
        'agents': agents,
        'is_manager': is_manager,
    }
    return render(request, 'leads/lead_list.html', context)


@login_required
def lead_create_view(request):
    """إنشاء عميل جديد"""
    if request.method == 'POST':
        form = LeadForm(request.POST)
        if form.is_valid():
            lead = form.save(commit=False)
            lead.created_by = request.user
            lead.is_active = True
            lead.save()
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

    context = {
        'lead': lead,
        'activities': activities,
        'stage_history': stage_history,
        'stages': stages,
        'suggestions': suggestions,
        'activity_types': activity_types,
        'invoices': invoices,
    }
    return render(request, 'leads/lead_detail.html', context)


@login_required
def lead_update_view(request, pk):
    """تعديل بيانات العميل"""
    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)
    old_stage = lead.current_stage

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

    # Build stage columns with lead counts
    pipeline_data = []
    for stage in stages:
        stage_leads = leads.filter(current_stage=stage)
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
    all_leads_qs = leads.order_by('current_stage__order', '-created_at')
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

    if agent_id:
        agent = get_object_or_404(User, pk=agent_id, is_active=True)
        lead.assigned_to = agent
        lead.save(update_fields=['assigned_to', 'updated_at'])
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok', 'agent_name': agent.get_full_name()})
        messages.success(request, f'تم تعيين {lead.full_name} للبائع {agent.get_full_name()}.')
    else:
        lead.assigned_to = None
        lead.save(update_fields=['assigned_to', 'updated_at'])
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok', 'agent_name': ''})
        messages.success(request, f'تم إزالة البائع من {lead.full_name}.')

    return redirect('lead_detail', pk=pk)


# ─── Lead Detail API (for Kanban popup) ───────────────────────────────────────

@login_required
def lead_detail_api(request, pk):
    """Return lead details as JSON for kanban popup."""
    lead = get_object_or_404(Lead.objects.select_related(
        'assigned_to', 'current_stage', 'source',
        'preferred_project', 'preferred_unit_type',
    ), pk=pk)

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
    }
    return JsonResponse(data)


