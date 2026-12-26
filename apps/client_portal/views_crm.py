"""
AQAR CRM - Post-Sales & Client Portal CRM Management Views
Internal Operations: Construction updates, Handover/Snagging protocol, and Customer Service Tickets.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Count, Q
from apps.accounts.permissions import internal_crm_required
from apps.client_portal.models import (
    ConstructionMilestone, HandoverSession, SnagItem, PostSaleTicket, TicketComment
)
from apps.client_portal.forms import (
    ConstructionMilestoneForm, CRMSnagResolutionForm, CRMTicketActionForm, TicketCommentForm
)
from apps.client_portal.services import HandoverService, PostSaleTicketService
from apps.projects.models import Project
from apps.payments.models import Invoice


# ═════════════════════════════════════════════════════════════════════════════
# 1. CONSTRUCTION MILESTONES (إدارة التحديثات الإنشائية للمشاريع)
# ═════════════════════════════════════════════════════════════════════════════

@login_required
@internal_crm_required(roles=['admin', 'sales_manager', 'customer_service'])
def crm_milestones_list_view(request):
    """قائمة التحديثات والمراحل الإنشائية للمشاريع"""
    project_id = request.GET.get('project_id')
    projects = Project.objects.filter(is_active=True).order_by('name')

    milestones = ConstructionMilestone.objects.select_related('project', 'created_by')
    if project_id:
        milestones = milestones.filter(project_id=project_id)
    
    milestones = milestones.order_by('-milestone_date', '-created_at')

    context = {
        'milestones': milestones,
        'projects': projects,
        'selected_project_id': project_id,
    }
    return render(request, 'client_portal/crm/milestones_list.html', context)


@login_required
@internal_crm_required(roles=['admin', 'sales_manager', 'customer_service'])
def crm_milestone_create_view(request):
    """إضافة تحديث إنشائي جديد"""
    if request.method == 'POST':
        form = ConstructionMilestoneForm(request.POST, request.FILES)
        if form.is_valid():
            milestone = form.save(commit=False)
            milestone.created_by = request.user
            milestone.save()
            messages.success(request, "تم نشر التحديث الإنشائي بنجاح في بوابة المشترين.")
            return redirect('client_portal:crm_milestones_list')
    else:
        project_id = request.GET.get('project_id')
        initial = {'project': project_id} if project_id else {}
        form = ConstructionMilestoneForm(initial=initial)

    return render(request, 'client_portal/crm/milestone_form.html', {'form': form, 'title': 'إضافة تحديث إنشائي'})


@login_required
@internal_crm_required(roles=['admin', 'sales_manager', 'customer_service'])
def crm_milestone_edit_view(request, milestone_id):
    """تعديل تحديث إنشائي"""
    milestone = get_object_or_404(ConstructionMilestone, id=milestone_id)
    if request.method == 'POST':
        form = ConstructionMilestoneForm(request.POST, request.FILES, instance=milestone)
        if form.is_valid():
            form.save()
            messages.success(request, "تم حفظ التعديلات بنجاح.")
            return redirect('client_portal:crm_milestones_list')
    else:
        form = ConstructionMilestoneForm(instance=milestone)

    return render(request, 'client_portal/crm/milestone_form.html', {
        'form': form,
        'title': f'تعديل: {milestone.title}',
        'milestone': milestone
    })


# ═════════════════════════════════════════════════════════════════════════════
# 2. HANDOVERS & DIGITAL SNAGGING (إدارة جلسات الاستلام والملاحظات الفنية)
# ═════════════════════════════════════════════════════════════════════════════

@login_required
@internal_crm_required(roles=['admin', 'sales_manager', 'customer_service'])
def crm_handovers_list_view(request):
    """قائمة جلسات استلام ومعاينة الوحدات"""
    status_filter = request.GET.get('status')
    sessions = HandoverSession.objects.select_related(
        'invoice', 'invoice__lead', 'invoice__unit', 'invoice__unit__project'
    ).annotate(
        open_snags=Count('snag_items', filter=Q(snag_items__status__in=['open', 'in_progress'])),
        total_snags=Count('snag_items')
    )

    if status_filter:
        sessions = sessions.filter(status=status_filter)

    sessions = sessions.order_by('-scheduled_date', '-created_at')

    # Metrics
    stats = {
        'total': HandoverSession.objects.count(),
        'scheduled': HandoverSession.objects.filter(status='scheduled').count(),
        'snagging': HandoverSession.objects.filter(status='snagging_pending').count(),
        'accepted': HandoverSession.objects.filter(status='accepted').count(),
    }

    context = {
        'sessions': sessions,
        'stats': stats,
        'status_filter': status_filter,
    }
    return render(request, 'client_portal/crm/handovers_list.html', context)


@login_required
@internal_crm_required(roles=['admin', 'sales_manager', 'customer_service'])
def crm_handover_detail_view(request, session_id):
    """تفاصيل جلسة الاستلام وقائمة الملاحظات الفنية"""
    session = get_object_or_404(
        HandoverSession.objects.select_related('invoice', 'invoice__lead', 'invoice__unit', 'invoice__unit__project'),
        id=session_id
    )
    snags = session.snag_items.all().order_by('status', '-created_at')

    # Schedule / Engineer update
    if request.method == 'POST' and 'update_session' in request.POST:
        session.engineer_name = request.POST.get('engineer_name', session.engineer_name)
        session.engineer_notes = request.POST.get('engineer_notes', session.engineer_notes)
        session.status = request.POST.get('status', session.status)
        scheduled_date_str = request.POST.get('scheduled_date')
        if scheduled_date_str:
            session.scheduled_date = scheduled_date_str
        session.save()
        messages.success(request, "تم تحديث بيانات جلسة الاستلام بنجاح.")
        return redirect('client_portal:crm_handover_detail', session_id=session.id)

    context = {
        'session': session,
        'snags': snags,
    }
    return render(request, 'client_portal/crm/handover_detail.html', context)


@login_required
@internal_crm_required(roles=['admin', 'sales_manager', 'customer_service'])
def crm_snag_resolve_view(request, snag_id):
    """اعتماد وإصلاح ملاحظة فنية (Snag Item)"""
    snag = get_object_or_404(SnagItem, id=snag_id)
    if request.method == 'POST':
        form = CRMSnagResolutionForm(request.POST, request.FILES, instance=snag)
        if form.is_valid():
            item = form.save(commit=False)
            if item.status == 'resolved':
                item.resolved_at = timezone.now()
            item.save()
            messages.success(request, f"تم تحديث حالة الملاحظة إلى: {item.get_status_display()}")
            return redirect('client_portal:crm_handover_detail', session_id=snag.session_id)
    else:
        form = CRMSnagResolutionForm(instance=snag)

    return render(request, 'client_portal/crm/snag_resolve_modal.html', {
        'form': form,
        'snag': snag
    })


# ═════════════════════════════════════════════════════════════════════════════
# 3. POST-SALES TICKETS (مركز تذاكر وخدمات ما بعد البيع)
# ═════════════════════════════════════════════════════════════════════════════

@login_required
@internal_crm_required(roles=['admin', 'sales_manager', 'customer_service'])
def crm_tickets_list_view(request):
    """صندوق تذاكر وطلبات ما بعد البيع"""
    status_filter = request.GET.get('status')
    type_filter = request.GET.get('type')
    priority_filter = request.GET.get('priority')

    tickets = PostSaleTicket.objects.select_related(
        'client_account', 'client_account__lead', 'invoice', 'invoice__unit', 'assigned_to'
    )

    if status_filter:
        tickets = tickets.filter(status=status_filter)
    if type_filter:
        tickets = tickets.filter(ticket_type=type_filter)
    if priority_filter:
        tickets = tickets.filter(priority=priority_filter)

    tickets = tickets.order_by('-created_at')

    # Metrics
    stats = {
        'total': PostSaleTicket.objects.count(),
        'open': PostSaleTicket.objects.filter(status='open').count(),
        'in_progress': PostSaleTicket.objects.filter(status='in_progress').count(),
        'resolved': PostSaleTicket.objects.filter(status='resolved').count(),
    }

    context = {
        'tickets': tickets,
        'stats': stats,
        'status_filter': status_filter,
        'type_filter': type_filter,
        'priority_filter': priority_filter,
    }
    return render(request, 'client_portal/crm/tickets_list.html', context)


@login_required
@internal_crm_required(roles=['admin', 'sales_manager', 'customer_service'])
def crm_ticket_detail_view(request, ticket_id):
    """تفاصيل تذكرة ما بعد البيع والرد عليها وإسنادها"""
    ticket = get_object_or_404(
        PostSaleTicket.objects.select_related(
            'client_account', 'client_account__lead', 'invoice', 'invoice__unit', 'assigned_to'
        ),
        id=ticket_id
    )
    comments = ticket.comments.all().order_by('created_at')

    # Reply form
    if request.method == 'POST' and 'add_comment' in request.POST:
        comment_form = TicketCommentForm(request.POST, request.FILES)
        if comment_form.is_valid():
            is_internal = bool(request.POST.get('is_internal_note'))
            PostSaleTicketService.add_comment(
                ticket=ticket,
                message=comment_form.cleaned_data['message'],
                attachment=request.FILES.get('attachment'),
                author_user=request.user,
                is_internal_note=is_internal
            )
            messages.success(request, "تم تسجيل الرد بنجاح.")
            return redirect('client_portal:crm_ticket_detail', ticket_id=ticket.id)
    else:
        comment_form = TicketCommentForm()

    # Status / Assignment update form
    if request.method == 'POST' and 'update_ticket' in request.POST:
        action_form = CRMTicketActionForm(request.POST, instance=ticket)
        if action_form.is_valid():
            action_form.save()
            messages.success(request, "تم تحديث حالة التذكرة بنجاح.")
            return redirect('client_portal:crm_ticket_detail', ticket_id=ticket.id)
    else:
        action_form = CRMTicketActionForm(instance=ticket)

    context = {
        'ticket': ticket,
        'comments': comments,
        'comment_form': comment_form,
        'action_form': action_form,
    }
    return render(request, 'client_portal/crm/ticket_detail.html', context)
