import urllib.parse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse, HttpResponse
from django.core.paginator import Paginator
from django.utils import timezone

from .models import ClientRequest, RequestStatus, RequestUnitProposal
from .forms import ClientRequestForm, ProposalFeedbackForm, CloseRequestLostForm
from .services import (
    match_units_for_request,
    get_request_statistics,
    propose_unit,
    record_proposal_feedback,
    close_request_won,
    close_request_lost,
    generate_whatsapp_share_text
)
from apps.projects.models import Unit, UnitType
from apps.activities.models import Activity, ActivityType


def _get_request_queryset(user):
    """Helper: Get client requests filtered by user role.
    Managers/Admins see all requests.
    Sales agents see requests for their leads or created by them.
    """
    qs = ClientRequest.objects.select_related(
        'lead', 'lead__assigned_to', 'created_by', 'status',
        'preferred_unit_type', 'preferred_project', 'selected_unit',
        'selected_unit__project', 'invoice', 'closed_by'
    )
    if not hasattr(user, 'profile'):
        return qs.filter(Q(lead__assigned_to=user) | Q(created_by=user))
    if getattr(user.profile, 'is_manager', False) or getattr(user.profile, 'is_admin', False):
        return qs
    return qs.filter(Q(lead__assigned_to=user) | Q(lead__created_by=user) | Q(created_by=user))


@login_required
def request_list_view(request):
    """قائمة طلبات العملاء مع كروت الإحصائيات والفلاتر المتقدمة"""
    requests = _get_request_queryset(request.user)
    stats = get_request_statistics(request.user)
    statuses = RequestStatus.objects.filter(is_active=True).order_by('order')
    unit_types = UnitType.objects.filter(is_active=True)

    # Status Tab / Filter
    tab = request.GET.get('tab', 'all')
    status_filter = request.GET.get('status', '')

    if tab == 'active':
        requests = requests.filter(status__name__in=['new', 'matched', 'offered', 'viewing', 'negotiation'])
    elif tab == 'viewing':
        requests = requests.filter(status__name='viewing')
    elif tab == 'won':
        requests = requests.filter(status__name='won')
    elif tab == 'lost':
        requests = requests.filter(status__name='lost')
    elif status_filter:
        requests = requests.filter(status_id=status_filter)

    # Unit type filter
    type_filter = request.GET.get('type', '')
    if type_filter:
        requests = requests.filter(preferred_unit_type_id=type_filter)

    # Search
    search = request.GET.get('search', '').strip()
    if search:
        requests = requests.filter(
            Q(lead__full_name__icontains=search) |
            Q(lead__phone__icontains=search) |
            Q(description__icontains=search) |
            Q(preferred_location__icontains=search)
        )

    # Pagination
    paginator = Paginator(requests, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Quick matched count for display on page items
    for req in page_obj:
        req.matched_count = len(match_units_for_request(req, max_results=20))

    context = {
        'requests': page_obj,
        'page_obj': page_obj,
        'stats': stats,
        'statuses': statuses,
        'unit_types': unit_types,
        'current_tab': tab,
        'status_filter': status_filter,
        'type_filter': type_filter,
        'search': search,
    }
    return render(request, 'client_requests/request_list.html', context)


@login_required
def request_detail_view(request, pk):
    """تفاصيل طلب العميل مع دورة الحياة، ترشيح الوحدات، والتقفيل"""
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)
    all_statuses = RequestStatus.objects.filter(is_active=True).order_by('order')

    # 1. Matched units
    matched_units = match_units_for_request(req, max_results=30)
    
    # Generate WhatsApp links for matched units
    phone_clean = ''.join(c for c in (req.lead.phone or '') if c.isdigit())
    if phone_clean.startswith('01'):
        phone_clean = '2' + phone_clean  # Default Egypt country code if mobile
    elif phone_clean.startswith('05'):
        phone_clean = '966' + phone_clean[1:]  # Saudi Arabia

    for u in matched_units:
        raw_text = generate_whatsapp_share_text(req, u)
        encoded_text = urllib.parse.quote(raw_text)
        u.whatsapp_url = f"https://wa.me/{phone_clean}?text={encoded_text}"

    # 2. Proposals
    proposals = req.proposals.select_related(
        'unit', 'unit__project', 'unit__unit_type', 'unit__status', 'proposed_by'
    ).order_by('-created_at')

    # 3. Activities
    activities = req.lead.activities.select_related('activity_type', 'assigned_to').order_by('-scheduled_at')[:10]

    context = {
        'req': req,
        'all_statuses': all_statuses,
        'matched_units': matched_units,
        'matched_count': len(matched_units),
        'proposals': proposals,
        'activities': activities,
        'close_lost_form': CloseRequestLostForm(),
    }
    return render(request, 'client_requests/request_detail.html', context)


@login_required
def request_create_view(request):
    """إضافة طلب عميل جديد مع إمكانية التعبئة التلقائية من ملف العميل"""
    lead_id = request.GET.get('lead')
    initial_data = {}
    lead_obj = None

    if lead_id:
        from apps.leads.models import Lead
        try:
            lead_obj = Lead.objects.get(pk=lead_id)
            initial_data['lead'] = lead_obj.pk
            if lead_obj.budget_min:
                initial_data['budget_min'] = lead_obj.budget_min
            if lead_obj.budget_max:
                initial_data['budget_max'] = lead_obj.budget_max
            if lead_obj.preferred_area_min:
                initial_data['preferred_area_min'] = lead_obj.preferred_area_min
            if lead_obj.preferred_area_max:
                initial_data['preferred_area_max'] = lead_obj.preferred_area_max
            if lead_obj.preferred_bedrooms:
                initial_data['preferred_bedrooms'] = lead_obj.preferred_bedrooms
            if lead_obj.preferred_location:
                initial_data['preferred_location'] = lead_obj.preferred_location
            if lead_obj.preferred_unit_type:
                initial_data['preferred_unit_type'] = lead_obj.preferred_unit_type_id
            if lead_obj.preferred_project:
                initial_data['preferred_project'] = lead_obj.preferred_project_id
        except Lead.DoesNotExist:
            pass

    # Default to 'new' status if not set
    default_status = RequestStatus.objects.filter(name='new').first() or RequestStatus.objects.first()
    if default_status and 'status' not in initial_data:
        initial_data['status'] = default_status.pk

    if request.method == 'POST':
        form = ClientRequestForm(request.POST, user=request.user)
        if form.is_valid():
            req = form.save(commit=False)
            req.created_by = request.user
            req.save()
            messages.success(request, 'تم إنشاء طلب العميل بنجاح.')
            return redirect('request_detail', pk=req.pk)
    else:
        form = ClientRequestForm(user=request.user, initial=initial_data)

    return render(request, 'client_requests/request_form.html', {
        'form': form,
        'title': 'إضافة طلب عميل جديد',
        'is_create': True,
        'lead_obj': lead_obj,
    })


@login_required
def request_update_view(request, pk):
    """تعديل مواصفات وبيانات الطلب"""
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)

    if request.method == 'POST':
        form = ClientRequestForm(request.POST, instance=req, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم تحديث بيانات الطلب بنجاح.')
            return redirect('request_detail', pk=req.pk)
    else:
        form = ClientRequestForm(instance=req, user=request.user)

    return render(request, 'client_requests/request_form.html', {
        'form': form,
        'title': f'تعديل طلب - {req.lead.full_name}',
        'is_create': False,
        'req': req,
    })


@login_required
def request_change_status(request, pk, status_id):
    """تغيير مرحلة/حالة الطلب مباشرة"""
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)
    status = get_object_or_404(RequestStatus, pk=status_id)

    req.status = status
    if status.name == 'won':
        req.closed_at = timezone.now()
        req.closed_by = request.user
    elif status.name == 'lost':
        req.closed_at = timezone.now()
        req.closed_by = request.user
    req.save(update_fields=['status', 'closed_at', 'closed_by', 'updated_at'])

    messages.success(request, f'تم تغيير حالة الطلب إلى "{status.name_ar}".')
    return redirect('request_detail', pk=req.pk)


@login_required
def request_propose_unit_action(request, pk, unit_id):
    """إضافة وحدة لقائمة العروض والترشيحات المقدمة للعميل"""
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)
    unit = get_object_or_404(Unit, pk=unit_id)

    notes = request.POST.get('feedback', '')
    proposal = propose_unit(req, unit, request.user, notes=notes)

    messages.success(request, f'تمت إضافة الوحدة {unit.unit_number} بمشروع {unit.project.name} إلى ترشيحات الطلب.')
    return redirect('request_detail', pk=req.pk)


@login_required
def request_proposal_feedback_action(request, pk, proposal_id):
    """تسجيل تفاعل وملاحظات العميل على وحدة معينة"""
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)
    proposal = get_object_or_404(RequestUnitProposal, pk=proposal_id, request=req)

    new_status = request.POST.get('status', proposal.status)
    feedback = request.POST.get('client_feedback', '')

    record_proposal_feedback(proposal, new_status, feedback, request.user)
    messages.success(request, 'تم تحديث موقف العميل وملاحظاته بنجاح.')
    return redirect('request_detail', pk=req.pk)


@login_required
def request_close_won_action(request, pk):
    """إغلاق الطلب كـ فوز / تعاقد ناجح"""
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)
    unit_id = request.POST.get('unit_id')
    notes = request.POST.get('notes', '')

    unit = get_object_or_404(Unit, pk=unit_id) if unit_id else None
    close_request_won(req, unit, request.user, notes=notes)

    messages.success(request, '🎉 تهانينا! تم إغلاق الطلب بنجاح وتوثيق التعاقد.')
    return redirect('request_detail', pk=req.pk)


@login_required
def request_close_lost_action(request, pk):
    """إغلاق الطلب كـ ملغى / لم يتم التوفيق مع تسجيل السبب"""
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)

    if request.method == 'POST':
        form = CloseRequestLostForm(request.POST)
        if form.is_valid():
            reason_key = form.cleaned_data['reason']
            reason_label = dict(form.fields['reason'].choices).get(reason_key, reason_key)
            notes = form.cleaned_data['notes']

            close_request_lost(req, reason_label, notes, request.user)
            messages.info(request, 'تم إغلاق وأرشفة الطلب مع توثيق الأسباب.')
            return redirect('request_detail', pk=req.pk)

    return redirect('request_detail', pk=req.pk)


@login_required
def request_schedule_viewing_action(request, pk):
    """جدولة موعد معاينة مرتبطة بالطلب والوحدة"""
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)

    if request.method == 'POST':
        unit_id = request.POST.get('unit_id')
        scheduled_at = request.POST.get('scheduled_at')
        notes = request.POST.get('notes', '')

        unit = get_object_or_404(Unit, pk=unit_id) if unit_id else None
        
        # Get or create viewing activity type
        viewing_type = ActivityType.objects.filter(name__icontains='visit').first() or \
                       ActivityType.objects.filter(name_ar__icontains='معاينة').first() or \
                       ActivityType.objects.first()

        unit_str = f"الوحدة {unit.unit_number} ({unit.project.name})" if unit else "وحدة مقترحة"
        title = f"معاينة ميدانية: {unit_str}"
        description = f"معاينة خاصة بطلب العميل #{req.pk}.\n{notes}".strip()

        activity = Activity.objects.create(
            lead=req.lead,
            activity_type=viewing_type,
            title=title,
            description=description,
            scheduled_at=scheduled_at if scheduled_at else None,
            created_by=request.user,
            assigned_to=req.lead.assigned_to or request.user,
        )

        # Advance request status to 'viewing'
        viewing_status = RequestStatus.objects.filter(name='viewing').first()
        if viewing_status:
            req.status = viewing_status
            req.save(update_fields=['status', 'updated_at'])

        # If unit specified, update proposal to 'viewed'
        if unit:
            RequestUnitProposal.objects.filter(request=req, unit=unit).update(status='viewed')

        messages.success(request, f'تمت جدولة المعاينة بنجاح وإضافتها إلى أنشطة العميل والتقويم.')
        return redirect('request_detail', pk=req.pk)

    return redirect('request_detail', pk=req.pk)


@login_required
def request_delete_view(request, pk):
    """حذف طلب عميل"""
    req = get_object_or_404(ClientRequest, pk=pk)

    if not (getattr(request.user.profile, 'is_manager', False) or getattr(request.user.profile, 'is_admin', False) or req.created_by == request.user):
        messages.error(request, 'ليس لديك صلاحية لحذف هذا الطلب.')
        return redirect('request_list')

    if request.method == 'POST':
        lead_pk = req.lead.pk
        req.delete()
        messages.success(request, 'تم حذف طلب العميل بنجاح.')
        return redirect('lead_detail', pk=lead_pk)

    return render(request, 'client_requests/request_confirm_delete.html', {
        'req': req,
        'title': 'تأكيد حذف طلب العميل'
    })
