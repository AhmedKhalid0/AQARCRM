"""Leads Views - CRUD + Kanban Pipeline"""
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.db.models import Q, Count
from django.template.loader import render_to_string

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

    context = {
        'leads': leads[:100],
        'stages': stages,
        'sources': sources,
        'search': search,
        'stage_filter': stage_filter,
        'source_filter': source_filter,
        'assigned_filter': assigned_filter,
        'total_count': leads.count(),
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
    activities = Activity.objects.filter(lead=lead).select_related(
        'activity_type', 'created_by', 'assigned_to'
    ).order_by('-created_at')[:20]
    stage_history = LeadStageHistory.objects.filter(lead=lead).select_related(
        'from_stage', 'to_stage', 'changed_by'
    ).order_by('-changed_at')[:20]
    stages = Stage.objects.filter(is_active=True)

    context = {
        'lead': lead,
        'activities': activities,
        'stage_history': stage_history,
        'stages': stages,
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
    """عرض Kanban لمسار المبيعات"""
    stages = Stage.objects.filter(is_active=True)
    leads = _get_lead_queryset(request.user).filter(is_active=True)

    # Build stage columns with lead counts
    pipeline_data = []
    for stage in stages:
        stage_leads = leads.filter(current_stage=stage)
        pipeline_data.append({
            'stage': stage,
            'leads': stage_leads[:50],
            'count': stage_leads.count(),
        })

    # Sources for quick-add modal
    sources = LeadSource.objects.filter(is_active=True)
    quick_form = LeadQuickForm()

    context = {
        'pipeline_data': pipeline_data,
        'stages': stages,
        'sources': sources,
        'quick_form': quick_form,
    }
    return render(request, 'pipeline/kanban.html', context)


@login_required
def pipeline_move_lead(request, pk):
    """HTMX: نقل عميل بين المراحل (Drag & Drop)"""
    if request.method != 'POST':
        return HttpResponse(status=405)

    lead = get_object_or_404(_get_lead_queryset(request.user), pk=pk)
    new_stage_id = request.POST.get('stage_id')

    if not new_stage_id:
        return HttpResponse(status=400)

    new_stage = get_object_or_404(Stage, pk=new_stage_id, is_active=True)
    old_stage = lead.current_stage

    if old_stage != new_stage:
        lead.current_stage = new_stage
        lead.save(update_fields=['current_stage', 'updated_at'])
        LeadStageHistory.objects.create(
            lead=lead,
            from_stage=old_stage,
            to_stage=new_stage,
            changed_by=request.user,
        )

    # Return updated lead card HTML
    html = render_to_string('pipeline/partials/_lead_card.html', {
        'lead': lead,
    }, request=request)
    return HttpResponse(html)


@login_required
def pipeline_quick_add(request):
    """HTMX: إضافة عميل سريع من الـ Kanban"""
    if request.method != 'POST':
        return HttpResponse(status=405)

    form = LeadQuickForm(request.POST)
    if form.is_valid():
        lead = form.save(commit=False)
        lead.created_by = request.user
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

    if not new_stage_id:
        return HttpResponse(status=400)

    new_stage = get_object_or_404(Stage, pk=new_stage_id, is_active=True)
    old_stage = lead.current_stage

    if old_stage != new_stage:
        lead.current_stage = new_stage
        lead.save(update_fields=['current_stage', 'updated_at'])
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
