"""Activities Views - CRUD + Calendar"""
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.template.loader import render_to_string
from django.core.paginator import Paginator
from django.utils import timezone

from .models import Activity, ActivityType
from .forms import ActivityForm, ActivityQuickForm
from apps.leads.models import Lead


def _get_activity_queryset(user):
    """Helper: Get activities filtered by user role."""
    qs = Activity.objects.select_related(
        'lead', 'activity_type', 'created_by', 'assigned_to',
    )
    role = user.profile.role.name
    if role in ('admin', 'sales_manager'):
        return qs
    return qs.filter(assigned_to=user)


@login_required
def activity_list_view(request):
    """قائمة الأنشطة"""
    activities = _get_activity_queryset(request.user)

    # Filters
    status = request.GET.get('status', 'upcoming')
    if status == 'upcoming':
        activities = activities.filter(is_completed=False).order_by('scheduled_at')
    elif status == 'completed':
        activities = activities.filter(is_completed=True).order_by('-completed_at')
    elif status == 'overdue':
        activities = activities.filter(
            is_completed=False,
            scheduled_at__lt=timezone.now()
        ).order_by('scheduled_at')
    else:
        activities = activities.order_by('-created_at')

    type_filter = request.GET.get('type', '')
    if type_filter:
        activities = activities.filter(activity_type_id=type_filter)

    # Agent/salesman filter (for managers)
    from django.contrib.auth.models import User
    role = request.user.profile.role.name
    is_manager = role in ('admin', 'sales_manager')
    agent_filter = request.GET.get('agent', '')
    agents = User.objects.filter(is_active=True).order_by('first_name') if is_manager else []
    if agent_filter and is_manager:
        activities = activities.filter(assigned_to_id=agent_filter)

    activity_types = ActivityType.objects.filter(is_active=True)

    total_count = activities.count()
    paginator = Paginator(activities, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Leads for quick-add dropdown
    from apps.leads.models import Lead
    if is_manager:
        leads_qs = Lead.objects.filter(is_active=True).order_by('-created_at')[:100]
    else:
        leads_qs = Lead.objects.filter(is_active=True, assigned_to=request.user).order_by('-created_at')[:100]

    context = {
        'activities': page_obj,
        'page_obj': page_obj,
        'activity_types': activity_types,
        'status': status,
        'type_filter': type_filter,
        'agent_filter': agent_filter,
        'agents': agents,
        'is_manager': is_manager,
        'total_count': total_count,
        'now': timezone.now(),
        'leads': leads_qs,
    }
    return render(request, 'activities/activity_list.html', context)


@login_required
def activity_create_view(request):
    """إنشاء نشاط جديد"""
    lead_id = request.GET.get('lead')

    if request.method == 'POST':
        form = ActivityForm(request.POST, lead_id=lead_id)
        if form.is_valid():
            activity = form.save(commit=False)
            activity.created_by = request.user
            if not activity.assigned_to:
                activity.assigned_to = request.user
            activity.save()
            messages.success(request, f'تم إنشاء النشاط "{activity.title}" بنجاح.')
            if activity.lead:
                return redirect('lead_detail', pk=activity.lead.pk)
            return redirect('activity_list')
    else:
        form = ActivityForm(lead_id=lead_id)
        form.fields['assigned_to'].initial = request.user

    return render(request, 'activities/activity_form.html', {
        'form': form, 'title': 'إضافة نشاط', 'is_create': True,
    })


@login_required
def activity_update_view(request, pk):
    """تعديل نشاط"""
    activity = get_object_or_404(_get_activity_queryset(request.user), pk=pk)

    if request.method == 'POST':
        form = ActivityForm(request.POST, instance=activity)
        if form.is_valid():
            activity = form.save()
            messages.success(request, 'تم تحديث النشاط بنجاح.')
            if activity.lead:
                return redirect('lead_detail', pk=activity.lead.pk)
            return redirect('activity_list')
    else:
        form = ActivityForm(instance=activity)

    return render(request, 'activities/activity_form.html', {
        'form': form, 'title': f'تعديل - {activity.title}', 'is_create': False,
    })


@login_required
def activity_complete(request, pk):
    """HTMX: إتمام نشاط"""
    if request.method != 'POST':
        return HttpResponse(status=405)

    activity = get_object_or_404(_get_activity_queryset(request.user), pk=pk)
    outcome = request.POST.get('outcome', '')
    activity.is_completed = True
    activity.completed_at = timezone.now()
    activity.outcome = outcome
    activity.save(update_fields=['is_completed', 'completed_at', 'outcome', 'updated_at'])

    html = render_to_string('activities/partials/_activity_row.html', {
        'activity': activity,
    }, request=request)
    return HttpResponse(html)


@login_required
def activity_quick_add(request, lead_id):
    """HTMX: إضافة نشاط سريع من صفحة العميل"""
    lead = get_object_or_404(Lead, pk=lead_id)

    if request.method == 'POST':
        form = ActivityQuickForm(request.POST)
        if form.is_valid():
            activity = form.save(commit=False)
            activity.lead = lead
            activity.created_by = request.user
            activity.assigned_to = request.user
            activity.save()

            # Return updated activities list
            activities = Activity.objects.filter(lead=lead).select_related(
                'activity_type', 'created_by', 'assigned_to'
            ).order_by('-created_at')[:20]

            html = render_to_string('leads/partials/_activities_list.html', {
                'activities': activities, 'lead': lead,
            }, request=request)
            return HttpResponse(html)

    form = ActivityQuickForm()
    html = render_to_string('activities/partials/_quick_add_form.html', {
        'form': form, 'lead': lead,
    }, request=request)
    return HttpResponse(html)


# ========================
# Calendar API
# ========================

@login_required
def calendar_view(request):
    """عرض التقويم"""
    activity_types = ActivityType.objects.filter(is_active=True)
    return render(request, 'activities/calendar.html', {
        'activity_types': activity_types,
    })


@login_required
def calendar_events_api(request):
    """JSON API: أحداث التقويم لـ FullCalendar"""
    start = request.GET.get('start', '')
    end = request.GET.get('end', '')

    activities = _get_activity_queryset(request.user)

    if start:
        activities = activities.filter(scheduled_at__gte=start)
    if end:
        activities = activities.filter(scheduled_at__lte=end)

    events = []
    for act in activities:
        events.append({
            'id': act.pk,
            'title': act.title,
            'start': act.scheduled_at.isoformat() if act.scheduled_at else None,
            'end': act.scheduled_at.isoformat() if act.scheduled_at else None,
            'color': act.activity_type.color if act.activity_type else '#0d6efd',
            'extendedProps': {
                'leadName': act.lead.full_name if act.lead else '',
                'leadId': act.lead.pk if act.lead else None,
                'typeName': act.activity_type.name_ar if act.activity_type else '',
                'typeIcon': act.activity_type.icon if act.activity_type else '',
                'isCompleted': act.is_completed,
                'assignedTo': act.assigned_to.get_full_name() if act.assigned_to else '',
            },
        })

    return JsonResponse(events, safe=False)
