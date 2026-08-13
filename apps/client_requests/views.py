from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import ClientRequest, RequestStatus
from .forms import ClientRequestForm


def _get_request_queryset(user):
    qs = ClientRequest.objects.select_related(
        'lead', 'created_by', 'status', 'preferred_unit_type'
    )
    if getattr(user.profile, 'is_manager', False) or getattr(user.profile, 'is_admin', False):
        return qs
    return qs.filter(lead__assigned_to=user)


def _get_matched_units(req):
    """Find available units matching the client request criteria."""
    from apps.projects.models import Unit
    units = Unit.objects.filter(
        is_active=True,
        status__name__in=['Available', 'متاح'],
    ).select_related('project', 'unit_type', 'status')

    if req.preferred_unit_type:
        units = units.filter(unit_type=req.preferred_unit_type)
    if req.budget_min:
        units = units.filter(price__gte=req.budget_min)
    if req.budget_max:
        units = units.filter(price__lte=req.budget_max)
    if req.preferred_area_min:
        units = units.filter(area__gte=req.preferred_area_min)
    if req.preferred_area_max:
        units = units.filter(area__lte=req.preferred_area_max)
    if req.preferred_bedrooms:
        units = units.filter(bedrooms=req.preferred_bedrooms)
    if req.preferred_location:
        units = units.filter(project__location__icontains=req.preferred_location)

    return units


@login_required
def request_list_view(request):
    requests = _get_request_queryset(request.user)
    statuses = RequestStatus.objects.filter(is_active=True)

    status_filter = request.GET.get('status', '')
    if status_filter:
        requests = requests.filter(status_id=status_filter)

    search = request.GET.get('search', '')
    if search:
        requests = requests.filter(
            Q(lead__first_name__icontains=search) |
            Q(lead__last_name__icontains=search) |
            Q(description__icontains=search)
        )

    # Annotate matched count
    request_list = []
    for req in requests:
        req.matched_count = _get_matched_units(req).count()
        request_list.append(req)

    context = {
        'requests': request_list,
        'statuses': statuses,
        'status_filter': status_filter,
        'search': search,
    }
    return render(request, 'client_requests/request_list.html', context)


@login_required
def request_detail_view(request, pk):
    """تفاصيل طلب العميل مع الوحدات المتطابقة."""
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)
    matched_units = _get_matched_units(req)

    context = {
        'req': req,
        'matched_units': matched_units,
        'matched_count': matched_units.count(),
    }
    return render(request, 'client_requests/request_detail.html', context)


@login_required
def request_create_view(request):
    lead_id = request.GET.get('lead')
    initial_data = {}
    if lead_id:
        initial_data['lead'] = lead_id
        # Auto-fill from lead preferences
        from apps.leads.models import Lead
        try:
            lead_obj = Lead.objects.get(pk=lead_id)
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
        except Lead.DoesNotExist:
            pass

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
        'is_create': True
    })


@login_required
def request_update_view(request, pk):
    req = get_object_or_404(_get_request_queryset(request.user), pk=pk)

    if request.method == 'POST':
        form = ClientRequestForm(request.POST, instance=req, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'تم تحديث طلب العميل بنجاح.')
            return redirect('request_detail', pk=req.pk)
    else:
        form = ClientRequestForm(instance=req, user=request.user)

    return render(request, 'client_requests/request_form.html', {
        'form': form,
        'title': f'تعديل الطلب - {req.lead.full_name}',
        'is_create': False,
        'req': req
    })

