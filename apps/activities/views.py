"""Activities Views - CRUD + Calendar"""
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.template.loader import render_to_string
from django.core.paginator import Paginator
from django.utils import timezone

from .models import Activity, ActivityType, WhatsAppTemplate
from .forms import ActivityForm, ActivityQuickForm
from apps.leads.models import Lead


from django.db.models import Q

def _get_activity_queryset(user):
    """Helper: Get activities filtered by user role.
    Managers/Admins see all activities.
    Sales agents see activities assigned to them, created by them, or on their leads.
    """
    qs = Activity.objects.select_related(
        'lead', 'activity_type', 'created_by', 'assigned_to',
    )
    if not hasattr(user, 'profile'):
        return qs.filter(Q(assigned_to=user) | Q(created_by=user))
    if user.profile.is_admin or user.profile.is_manager:
        return qs
    return qs.filter(Q(assigned_to=user) | Q(created_by=user) | Q(lead__assigned_to=user) | Q(lead__created_by=user))


@login_required
def activity_list_view(request):
    """قائمة الأنشطة ولوحة المتابعة اليومية"""
    base_qs = _get_activity_queryset(request.user)
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = now.replace(hour=23, minute=59, second=59, microsecond=999999)

    # ── Summary KPI Stats ──
    today_count = base_qs.filter(is_completed=False, scheduled_at__range=(today_start, today_end)).count()
    overdue_count = base_qs.filter(is_completed=False, scheduled_at__lt=now).count()
    upcoming_count = base_qs.filter(is_completed=False, scheduled_at__gt=now).count()
    completed_today_count = base_qs.filter(is_completed=True, completed_at__gte=today_start).count()
    completed_count = base_qs.filter(is_completed=True).count()
    visits_count = base_qs.filter(is_completed=False).filter(
        Q(activity_type__name__icontains='visit') | Q(activity_type__name_ar__icontains='معاينة')
    ).count()
    all_count = base_qs.count()

    activities = base_qs

    # ── Filter by Status Tab ──
    status = request.GET.get('status', 'today' if today_count > 0 else 'upcoming')
    if status == 'today':
        activities = activities.filter(is_completed=False, scheduled_at__range=(today_start, today_end)).order_by('scheduled_at')
    elif status == 'upcoming':
        activities = activities.filter(is_completed=False, scheduled_at__gt=now).order_by('scheduled_at')
    elif status == 'overdue':
        activities = activities.filter(is_completed=False, scheduled_at__lt=now).order_by('scheduled_at')
    elif status == 'completed':
        activities = activities.filter(is_completed=True).order_by('-completed_at')
    elif status == 'visits':
        activities = activities.filter(is_completed=False).filter(
            Q(activity_type__name__icontains='visit') | Q(activity_type__name_ar__icontains='معاينة')
        ).order_by('scheduled_at')
    else: # all
        activities = activities.order_by('-scheduled_at', '-created_at')

    # ── Search Filter ──
    q = request.GET.get('q', '').strip()
    if q:
        activities = activities.filter(
            Q(title__icontains=q) |
            Q(description__icontains=q) |
            Q(outcome__icontains=q) |
            Q(lead__full_name__icontains=q) |
            Q(lead__phone__icontains=q)
        )

    # ── Type Filter ──
    type_filter = request.GET.get('type', '')
    if type_filter:
        activities = activities.filter(activity_type_id=type_filter)

    # ── Priority Filter ──
    priority_filter = request.GET.get('priority', '')
    if priority_filter:
        activities = activities.filter(priority=priority_filter)

    # ── Agent Filter (for managers) ──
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
        'q': q,
        'type_filter': type_filter,
        'priority_filter': priority_filter,
        'agent_filter': agent_filter,
        'agents': agents,
        'is_manager': is_manager,
        'total_count': total_count,
        'now': now,
        'leads': leads_qs,
        # KPI Stats
        'today_count': today_count,
        'overdue_count': overdue_count,
        'upcoming_count': upcoming_count,
        'completed_today_count': completed_today_count,
        'completed_count': completed_count,
        'visits_count': visits_count,
        'all_count': all_count,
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
    """إتمام نشاط مع إمكانية جدولة المتابعة التالية"""
    if request.method != 'POST':
        return HttpResponse(status=405)

    is_ajax = (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 
        request.headers.get('HX-Request') or 
        'application/json' in request.headers.get('Accept', '') or
        request.GET.get('format') == 'json'
    )

    try:
        activity = get_object_or_404(_get_activity_queryset(request.user), pk=pk)
        outcome = request.POST.get('outcome', '').strip()
        activity.is_completed = True
        activity.completed_at = timezone.now()
        activity.outcome = outcome
        activity.save(update_fields=['is_completed', 'completed_at', 'outcome', 'updated_at'])

        # Optional: Automatically create next follow-up action if requested
        create_next = request.POST.get('create_next') == '1' or request.POST.get('next_activity_type')
        next_activity_type_id = request.POST.get('next_activity_type')
        next_scheduled_at = request.POST.get('next_scheduled_at')

        if create_next and next_activity_type_id and next_scheduled_at:
            try:
                next_type = ActivityType.objects.get(pk=next_activity_type_id)
                next_title = request.POST.get('next_title') or f"{next_type.name_ar} مع {activity.lead.full_name}"
                next_priority = request.POST.get('next_priority', 'normal')
                next_desc = request.POST.get('next_description', '')

                Activity.objects.create(
                    lead=activity.lead,
                    activity_type=next_type,
                    title=next_title,
                    scheduled_at=next_scheduled_at,
                    priority=next_priority,
                    description=next_desc,
                    assigned_to=activity.assigned_to or request.user,
                    created_by=request.user,
                )
            except Exception:
                pass

        if is_ajax:
            return JsonResponse({'success': True, 'message': 'تم إتمام النشاط بنجاح.', 'outcome': outcome})

        messages.success(request, 'تم إتمام النشاط بنجاح.')
        return redirect(request.META.get('HTTP_REFERER', 'activity_list'))
    except Exception as e:
        if is_ajax:
            return JsonResponse({'success': False, 'error': str(e)}, status=400)
        messages.error(request, f'تعذر إتمام النشاط: {e}')
        return redirect(request.META.get('HTTP_REFERER', 'activity_list'))


@login_required
def activity_quick_add(request, lead_id):
    """HTMX / AJAX / POST: إضافة نشاط سريع من صفحة العميل"""
    lead = get_object_or_404(Lead, pk=lead_id)

    if request.method == 'POST':
        form = ActivityQuickForm(request.POST)
        if form.is_valid():
            activity = form.save(commit=False)
            activity.lead = lead
            activity.created_by = request.user
            activity.assigned_to = request.user
            activity.save()
            messages.success(request, f'تمت إضافة النشاط "{activity.title}" بنجاح.')
        else:
            title = request.POST.get('title', '').strip()
            activity_type_id = request.POST.get('activity_type')
            if title and activity_type_id:
                try:
                    act_type = ActivityType.objects.get(pk=activity_type_id)
                    sched = request.POST.get('scheduled_at') or None
                    prio = request.POST.get('priority', 'normal')
                    desc = request.POST.get('description', '')
                    Activity.objects.create(
                        lead=lead,
                        activity_type=act_type,
                        title=title,
                        scheduled_at=sched,
                        priority=prio,
                        description=desc,
                        assigned_to=request.user,
                        created_by=request.user
                    )
                    messages.success(request, f'تمت إضافة النشاط "{title}" بنجاح.')
                except Exception:
                    messages.error(request, 'تعذر إضافة النشاط، يرجى التأكد من صحة البيانات.')

        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.headers.get('HX-Request')
        if is_ajax:
            activities = Activity.objects.filter(lead=lead).select_related(
                'activity_type', 'created_by', 'assigned_to'
            ).order_by('-scheduled_at', '-created_at')[:30]

            html = render_to_string('leads/partials/_activities_list.html', {
                'activities': activities, 'lead': lead,
            }, request=request)
            return HttpResponse(html)

        return redirect('lead_detail', pk=lead.pk)

    return redirect('lead_detail', pk=lead.pk)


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

@login_required
def activity_delete_view(request, pk):
    """حذف نشاط"""
    # Allow delete if user is manager or admin, or is the creator/assigned_to
    activity = get_object_or_404(Activity, pk=pk)
    
    if not (request.user.profile.is_manager or request.user.profile.is_admin or 
            request.user == activity.created_by or request.user == activity.assigned_to):
        messages.error(request, 'ليس لديك صلاحية لحذف هذا النشاط.')
        return redirect('activity_list')
        
    if request.method == 'POST':
        activity.delete()
        messages.success(request, 'تم حذف النشاط بنجاح.')
        return redirect('activity_list')
        
    return render(request, 'activities/activity_confirm_delete.html', {
        'activity': activity,
        'title': 'تأكيد الحذف'
    })


# ==========================================
# WhatsApp Templates & Dynamic Engine Views
# ==========================================

@login_required
def whatsapp_templates_list_view(request):
    """عرض وإدارة قوالب رسائل الواتساب"""
    from .seed_templates import seed_default_whatsapp_templates
    seed_default_whatsapp_templates()

    templates = WhatsAppTemplate.objects.all().order_by('order', 'title')
    category_filter = request.GET.get('category', '')
    if category_filter:
        templates = templates.filter(category=category_filter)

    categories = WhatsAppTemplate.CATEGORY_CHOICES

    return render(request, 'activities/whatsapp_templates_list.html', {
        'templates': templates,
        'categories': categories,
        'selected_category': category_filter,
    })


@login_required
def whatsapp_template_create_view(request):
    """إضافة قالب واتساب جديد"""
    from .forms import WhatsAppTemplateForm
    if request.method == 'POST':
        form = WhatsAppTemplateForm(request.POST)
        if form.is_valid():
            template = form.save(commit=False)
            template.created_by = request.user
            template.save()
            messages.success(request, f'✅ تم إنشاء قالب الواتساب "{template.title}" بنجاح.')
        else:
            messages.error(request, f'خطأ في البيانات: {form.errors}')
    return redirect('whatsapp_templates_list')


@login_required
def whatsapp_template_update_view(request, pk):
    """تعديل قالب واتساب"""
    from .forms import WhatsAppTemplateForm
    template = get_object_or_404(WhatsAppTemplate, pk=pk)
    if request.method == 'POST':
        form = WhatsAppTemplateForm(request.POST, instance=template)
        if form.is_valid():
            form.save()
            messages.success(request, f'✅ تم تحديث قالب الواتساب "{template.title}" بنجاح.')
        else:
            messages.error(request, f'خطأ في البيانات: {form.errors}')
    return redirect('whatsapp_templates_list')


@login_required
def whatsapp_template_delete_view(request, pk):
    """حذف قالب واتساب"""
    template = get_object_or_404(WhatsAppTemplate, pk=pk)
    if request.method == 'POST':
        title = template.title
        template.delete()
        messages.success(request, f'✅ تم حذف قالب الواتساب "{title}" بنجاح.')
    return redirect('whatsapp_templates_list')


@login_required
def whatsapp_template_render_api(request):
    """API: استبدال المتغيرات النصية في القالب المحدد وإرجاع النص النهائي"""
    import json
    from apps.leads.models import Lead
    from apps.projects.models import Project, Unit
    from apps.settings_app.models import SystemSettings

    if request.method == 'POST':
        try:
            body = json.loads(request.body.decode('utf-8'))
        except Exception:
            body = request.POST

        template_id = body.get('template_id')
        lead_id = body.get('lead_id')
        project_id = body.get('project_id')
        unit_id = body.get('unit_id')
        meeting_date = body.get('meeting_date', '')
        meeting_time = body.get('meeting_time', '')
        meeting_location = body.get('meeting_location', '')

        if not template_id or not lead_id:
            return JsonResponse({'success': False, 'error': 'المعاملات غير مكتملة.'}, status=400)

        template = get_object_or_404(WhatsAppTemplate, pk=template_id)
        lead = get_object_or_404(Lead, pk=lead_id)
        settings = SystemSettings.get_settings()

        user_name = request.user.get_full_name() or request.user.username
        user_phone = getattr(request.user.profile, 'phone', '') if hasattr(request.user, 'profile') else ''

        context = {
            'client_name': lead.full_name,
            'client_phone': lead.phone,
            'agent_name': user_name,
            'agent_phone': user_phone or settings.company_phone or '',
            'company_name': settings.company_name or 'عقاري',
            'meeting_date': meeting_date,
            'meeting_time': meeting_time,
            'meeting_location': meeting_location or settings.company_address or 'مقر الشركة',
        }

        if project_id:
            try:
                from urllib.parse import quote
                proj = Project.objects.get(pk=project_id)
                context['project_name'] = proj.name
                context['project_location_url'] = f"https://maps.google.com/?q={quote(proj.location)}" if proj.location else 'https://maps.google.com'
                context['project_brochure_url'] = ''
            except Project.DoesNotExist:
                pass

        if unit_id:
            try:
                from urllib.parse import quote
                unit = Unit.objects.select_related('unit_type', 'project').get(pk=unit_id)
                context['unit_number'] = unit.unit_number
                context['unit_type'] = unit.unit_type.name_ar if unit.unit_type else ''
                context['unit_price'] = f"{unit.price:,.0f}" if unit.price else ''
                if 'project_name' not in context and unit.project:
                    context['project_name'] = unit.project.name
                    context['project_location_url'] = f"https://maps.google.com/?q={quote(unit.project.location)}" if unit.project.location else 'https://maps.google.com'
                    context['project_brochure_url'] = ''
            except Unit.DoesNotExist:
                pass

        rendered_text = template.render(context)
        return JsonResponse({
            'success': True,
            'rendered_text': rendered_text,
            'template_title': template.title,
            'category': template.category,
        })

    return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)


@login_required
def whatsapp_send_log_api(request):
    """API: تسجيل النشاط آلياً عند إرسال رسالة واتساب وتجهيز رابط الإرسال المباشر"""
    import json
    from urllib.parse import quote
    from django.utils import timezone
    from apps.leads.models import Lead
    from .seed_templates import ensure_whatsapp_activity_type

    if request.method == 'POST':
        try:
            body = json.loads(request.body.decode('utf-8'))
        except Exception:
            body = request.POST

        lead_id = body.get('lead_id')
        message_text = body.get('message_text', '').strip()
        template_id = body.get('template_id')
        log_activity = body.get('log_activity', True)

        if not lead_id or not message_text:
            return JsonResponse({'success': False, 'error': 'نص الرسالة والعميل مطلوبان.'}, status=400)

        lead = get_object_or_404(Lead, pk=lead_id)
        template_title = ''
        if template_id:
            try:
                t = WhatsAppTemplate.objects.get(pk=template_id)
                template_title = t.title
            except WhatsAppTemplate.DoesNotExist:
                pass

        activity_id = None
        if log_activity:
            wa_type = ensure_whatsapp_activity_type()
            activity = Activity.objects.create(
                lead=lead,
                activity_type=wa_type,
                title=f"رسالة واتساب: {template_title or 'رسالة مخصصة'}",
                description=message_text,
                is_completed=True,
                completed_at=timezone.now(),
                created_by=request.user,
                assigned_to=request.user,
                priority='normal'
            )
            activity_id = activity.pk

        # Clean phone number for WhatsApp link
        phone = lead.phone.replace('+', '').replace('-', '').replace(' ', '')
        if phone.startswith('01') and len(phone) == 11:
            phone = '20' + phone
        elif phone.startswith('05') and len(phone) == 10:
            phone = '966' + phone[1:]

        whatsapp_url = f"https://api.whatsapp.com/send?phone={phone}&text={quote(message_text)}"

        return JsonResponse({
            'success': True,
            'activity_id': activity_id,
            'whatsapp_url': whatsapp_url,
            'message': 'تم تسجيل النشاط بنجاح وجاري فتح واتساب.'
        })

    return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)
