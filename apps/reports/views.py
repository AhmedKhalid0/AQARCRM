"""Reports Views — Advanced analytics and reporting."""
import json
from datetime import timedelta
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum, Avg, Q, F, Min, Max
from django.db.models.functions import TruncMonth, TruncWeek
from django.utils import timezone
from django.http import HttpResponse

from apps.leads.models import Lead, LeadSource
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.pipeline.models import Stage, LeadStageHistory
from apps.activities.models import Activity, ActivityType
from apps.accounts.models import UserProfile
from apps.accounts.permissions import has_role


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _parse_period(request):
    """Parse date range from request params. Defaults to 'this_month'."""
    period = request.GET.get('period', 'this_month')
    now = timezone.now()
    today = now.date()

    if period == 'this_month':
        date_from = today.replace(day=1)
        date_to = today
    elif period == 'last_month':
        first = today.replace(day=1)
        last_day = first - timedelta(days=1)
        date_from = last_day.replace(day=1)
        date_to = last_day
    elif period == 'this_quarter':
        q_month = ((today.month - 1) // 3) * 3 + 1
        date_from = today.replace(month=q_month, day=1)
        date_to = today
    elif period == 'this_year':
        date_from = today.replace(month=1, day=1)
        date_to = today
    elif period == 'custom':
        from django.utils.dateparse import parse_date
        date_from = parse_date(request.GET.get('date_from', '')) or today.replace(day=1)
        date_to = parse_date(request.GET.get('date_to', '')) or today
    else:  # 'all'
        date_from = None
        date_to = None

    return period, date_from, date_to


def _filter_by_date(qs, field, date_from, date_to):
    """Apply date range filter to queryset."""
    if date_from:
        qs = qs.filter(**{f'{field}__date__gte': date_from})
    if date_to:
        qs = qs.filter(**{f'{field}__date__lte': date_to})
    return qs


def _get_agents():
    """Get active sales agent profiles."""
    return UserProfile.objects.filter(
        is_active=True,
        role__name__in=['sales_agent', 'sales_manager'],
    ).select_related('user', 'role')


def _base_context(request):
    """Shared context for all report views."""
    period, date_from, date_to = _parse_period(request)
    return {
        'period': period,
        'date_from': date_from,
        'date_to': date_to,
        'show_agent_filter': True,
        'show_project_filter': True,
        'agents': _get_agents(),
        'projects_list': Project.objects.filter(is_active=True),
        'selected_agent': request.GET.get('agent', ''),
        'selected_project': request.GET.get('project', ''),
    }


# ─── Report 1: Overview Dashboard ─────────────────────────────────────────────

@login_required
def dashboard_view(request):
    if not has_role(request.user, 'admin', 'sales_manager'):
        return render(request, 'reports/unauthorized.html')

    ctx = _base_context(request)
    period, date_from, date_to = ctx['period'], ctx['date_from'], ctx['date_to']
    agent_id = ctx['selected_agent']
    project_id = ctx['selected_project']

    # KPIs
    leads_qs = Lead.objects.filter(is_active=True)
    if agent_id:
        leads_qs = leads_qs.filter(assigned_to_id=agent_id)
    if date_from:
        leads_period = leads_qs.filter(created_at__date__gte=date_from, created_at__date__lte=date_to)
    else:
        leads_period = leads_qs

    total_leads = leads_period.count()
    won_stage = Stage.objects.filter(is_won=True).first()
    lost_stage = Stage.objects.filter(is_lost=True).first()
    won_count = leads_period.filter(current_stage=won_stage).count() if won_stage else 0
    lost_count = leads_period.filter(current_stage=lost_stage).count() if lost_stage else 0
    conversion_rate = round((won_count / total_leads * 100), 1) if total_leads > 0 else 0

    # Revenue
    try:
        from apps.payments.models import Payment
        payments_qs = Payment.objects.all()
        if agent_id:
            payments_qs = payments_qs.filter(lead__assigned_to_id=agent_id)
        if project_id:
            payments_qs = payments_qs.filter(unit__project_id=project_id)
        if date_from:
            payments_qs = payments_qs.filter(paid_date__gte=date_from, paid_date__lte=date_to)
        total_revenue = payments_qs.filter(status__name='paid').aggregate(t=Sum('amount'))['t'] or 0
        pending_qs = Payment.objects.filter(status__name='pending')
        if agent_id:
            pending_qs = pending_qs.filter(lead__assigned_to_id=agent_id)
        if project_id:
            pending_qs = pending_qs.filter(unit__project_id=project_id)
        pending_payments = pending_qs.aggregate(t=Sum('amount'))['t'] or 0
    except Exception:
        total_revenue = 0
        pending_payments = 0

    # Leads by stage (for donut chart)
    stage_data = list(
        leads_qs.values('current_stage__name_ar', 'current_stage__color')
        .annotate(count=Count('id'))
        .order_by('-count')
    )

    # Leads by source (for bar chart)
    source_data = list(
        leads_period.values('source__name_ar')
        .annotate(count=Count('id'))
        .order_by('-count')[:8]
    )

    # Monthly trend (last 6 months)
    six_months_ago = timezone.now() - timedelta(days=180)
    trend_qs = Lead.objects.filter(created_at__gte=six_months_ago)
    if agent_id:
        trend_qs = trend_qs.filter(assigned_to_id=agent_id)
    monthly_trend = list(
        trend_qs.annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(count=Count('id'))
        .order_by('month')
    )

    # Active projects
    projects_qs = Project.objects.filter(is_active=True)
    units_qs = Unit.objects.filter(is_active=True)
    if project_id:
        projects_qs = projects_qs.filter(pk=project_id)
        units_qs = units_qs.filter(project_id=project_id)
    total_projects = projects_qs.count()
    total_units = units_qs.count()
    units_by_status = list(
        units_qs.values('status__name_ar', 'status__color')
        .annotate(count=Count('id'))
        .order_by('-count')
    )

    ctx.update({
        'total_leads': total_leads,
        'won_count': won_count,
        'lost_count': lost_count,
        'conversion_rate': conversion_rate,
        'total_revenue': total_revenue,
        'pending_payments': pending_payments,
        'total_projects': total_projects,
        'total_units': total_units,
        # Chart data as JSON
        'stage_labels': json.dumps([s['current_stage__name_ar'] or 'غير محدد' for s in stage_data]),
        'stage_values': json.dumps([s['count'] for s in stage_data]),
        'stage_colors': json.dumps([s['current_stage__color'] or '#6c757d' for s in stage_data]),
        'source_labels': json.dumps([s['source__name_ar'] or 'غير محدد' for s in source_data]),
        'source_values': json.dumps([s['count'] for s in source_data]),
        'monthly_labels': json.dumps([m['month'].strftime('%Y/%m') for m in monthly_trend]),
        'monthly_values': json.dumps([m['count'] for m in monthly_trend]),
        'units_by_status': units_by_status,
    })
    return render(request, 'reports/dashboard.html', ctx)


# ─── Report 2: Sales Performance ──────────────────────────────────────────────

@login_required
def sales_performance_view(request):
    if not has_role(request.user, 'admin', 'sales_manager'):
        return render(request, 'reports/unauthorized.html')

    ctx = _base_context(request)
    period, date_from, date_to = ctx['period'], ctx['date_from'], ctx['date_to']
    agent_id = ctx['selected_agent']

    won_stage = Stage.objects.filter(is_won=True).first()
    lost_stage = Stage.objects.filter(is_lost=True).first()

    agents = UserProfile.objects.filter(
        is_active=True, role__name='sales_agent'
    ).select_related('user', 'role')
    if agent_id:
        agents = agents.filter(user_id=agent_id)

    leaderboard = []
    for agent in agents:
        leads_qs = Lead.objects.filter(assigned_to=agent.user, is_active=True)
        if date_from:
            leads_qs = leads_qs.filter(created_at__date__gte=date_from, created_at__date__lte=date_to)

        total = leads_qs.count()
        won = leads_qs.filter(current_stage=won_stage).count() if won_stage else 0
        lost = leads_qs.filter(current_stage=lost_stage).count() if lost_stage else 0
        rate = round((won / total * 100), 1) if total > 0 else 0

        # Revenue from payments
        try:
            from apps.payments.models import Payment
            rev_qs = Payment.objects.filter(lead__assigned_to=agent.user, status__name='paid')
            if date_from:
                rev_qs = rev_qs.filter(paid_date__gte=date_from, paid_date__lte=date_to)
            revenue = rev_qs.aggregate(t=Sum('amount'))['t'] or 0
        except Exception:
            revenue = 0

        # Activity count
        activities_count = Activity.objects.filter(assigned_to=agent.user)
        if date_from:
            activities_count = activities_count.filter(created_at__date__gte=date_from, created_at__date__lte=date_to)

        leaderboard.append({
            'agent': agent,
            'total_leads': total,
            'won': won,
            'lost': lost,
            'conversion_rate': rate,
            'revenue': revenue,
            'activities': activities_count.count(),
        })

    leaderboard.sort(key=lambda x: (-x['won'], -x['conversion_rate']))

    # Chart data
    ctx.update({
        'leaderboard': leaderboard,
        'agent_names': json.dumps([a['agent'].full_name for a in leaderboard]),
        'agent_won': json.dumps([a['won'] for a in leaderboard]),
        'agent_lost': json.dumps([a['lost'] for a in leaderboard]),
        'agent_leads': json.dumps([a['total_leads'] for a in leaderboard]),
    })
    return render(request, 'reports/sales_performance.html', ctx)


# ─── Report 3: Pipeline Analytics ─────────────────────────────────────────────

@login_required
def pipeline_analytics_view(request):
    if not has_role(request.user, 'admin', 'sales_manager'):
        return render(request, 'reports/unauthorized.html')

    ctx = _base_context(request)
    agent_id = ctx['selected_agent']
    stages = Stage.objects.filter(is_active=True).order_by('order')

    # Funnel data
    funnel = []
    for stage in stages:
        leads_f = Lead.objects.filter(is_active=True, current_stage=stage)
        if agent_id:
            leads_f = leads_f.filter(assigned_to_id=agent_id)
        count = leads_f.count()
        funnel.append({
            'stage': stage,
            'count': count,
        })

    # Calculate drop-off rates
    for i in range(1, len(funnel)):
        prev = funnel[i - 1]['count']
        curr = funnel[i]['count']
        if prev > 0:
            funnel[i]['dropoff'] = round((1 - curr / prev) * 100, 1)
        else:
            funnel[i]['dropoff'] = 0

    # Stage duration (average days in each stage from LeadStageHistory)
    # Computed in Python to avoid SQLite datetime aggregation limitations
    stage_durations = []
    for stage in stages:
        # Get paired enter/exit events per lead
        entries = dict(
            LeadStageHistory.objects.filter(to_stage=stage)
            .values_list('lead_id', 'changed_at')
        )
        exits = dict(
            LeadStageHistory.objects.filter(from_stage=stage)
            .values_list('lead_id', 'changed_at')
        )
        durations = []
        for lead_id, enter_time in entries.items():
            exit_time = exits.get(lead_id)
            if exit_time and enter_time:
                delta = (exit_time - enter_time).total_seconds() / 86400  # days
                if delta >= 0:
                    durations.append(delta)
        avg_days = round(sum(durations) / len(durations), 1) if durations else 0
        stage_durations.append({'stage': stage, 'days': avg_days})

    # Stale leads (no stage change in 7+ days)
    seven_days_ago = timezone.now() - timedelta(days=7)
    stale_qs = Lead.objects.filter(
        is_active=True,
        updated_at__lt=seven_days_ago,
    ).exclude(
        current_stage__is_won=True,
    ).exclude(
        current_stage__is_lost=True,
    )
    if agent_id:
        stale_qs = stale_qs.filter(assigned_to_id=agent_id)
    stale_leads = stale_qs.select_related('assigned_to', 'current_stage').order_by('updated_at')[:20]

    ctx.update({
        'funnel': funnel,
        'stage_durations': stage_durations,
        'stale_leads': stale_leads,
        'funnel_labels': json.dumps([f['stage'].name_ar for f in funnel]),
        'funnel_values': json.dumps([f['count'] for f in funnel]),
        'funnel_colors': json.dumps([f['stage'].color for f in funnel]),
        'duration_labels': json.dumps([d['stage'].name_ar for d in stage_durations]),
        'duration_values': json.dumps([d['days'] for d in stage_durations]),
    })
    return render(request, 'reports/pipeline_analytics.html', ctx)


# ─── Report 4: Project & Unit Reports ─────────────────────────────────────────

@login_required
def project_report_view(request):
    if not has_role(request.user, 'admin', 'sales_manager'):
        return render(request, 'reports/unauthorized.html')

    ctx = _base_context(request)
    project_id = ctx['selected_project']
    projects = Project.objects.filter(is_active=True).prefetch_related('units', 'units__status')
    if project_id:
        projects = projects.filter(pk=project_id)

    project_data = []
    for proj in projects:
        units = proj.units.filter(is_active=True)
        total = units.count()
        by_status = {}
        for unit in units:
            status_name = unit.status.name_ar if unit.status else 'غير محدد'
            by_status[status_name] = by_status.get(status_name, 0) + 1

        revenue = 0
        try:
            from apps.payments.models import Payment
            revenue = Payment.objects.filter(
                unit__project=proj, status__name='paid'
            ).aggregate(t=Sum('amount'))['t'] or 0
        except Exception:
            pass

        price_stats = units.aggregate(
            min_price=Min('price'), max_price=Max('price'), avg_price=Avg('price')
        )

        project_data.append({
            'project': proj,
            'total_units': total,
            'by_status': by_status,
            'available': by_status.get('متاح', by_status.get('Available', 0)),
            'sold': by_status.get('مباع', by_status.get('Sold', 0)),
            'reserved': by_status.get('محجوز', by_status.get('Reserved', 0)),
            'occupancy': round(
                (total - by_status.get('متاح', by_status.get('Available', 0))) / total * 100, 1
            ) if total > 0 else 0,
            'revenue': revenue,
            'min_price': price_stats['min_price'] or 0,
            'max_price': price_stats['max_price'] or 0,
            'avg_price': round(price_stats['avg_price'] or 0, 0),
        })

    # Unit type analysis
    units_report_qs = Unit.objects.filter(is_active=True)
    if project_id:
        units_report_qs = units_report_qs.filter(project_id=project_id)
    type_data = list(
        units_report_qs.values('unit_type__name_ar')
        .annotate(count=Count('id'))
        .order_by('-count')
    )

    # Overall unit status
    status_data = list(
        units_report_qs.values('status__name_ar', 'status__color')
        .annotate(count=Count('id'))
        .order_by('-count')
    )

    ctx.update({
        'project_data': project_data,
        'type_data': type_data,
        'status_labels': json.dumps([s['status__name_ar'] or 'غير محدد' for s in status_data]),
        'status_values': json.dumps([s['count'] for s in status_data]),
        'status_colors': json.dumps([s['status__color'] or '#6c757d' for s in status_data]),
        'project_names': json.dumps([p['project'].name for p in project_data]),
        'project_available': json.dumps([p['available'] for p in project_data]),
        'project_sold': json.dumps([p['sold'] for p in project_data]),
        'project_reserved': json.dumps([p['reserved'] for p in project_data]),
    })
    return render(request, 'reports/project_report.html', ctx)


# ─── Report 6: Activity Reports ───────────────────────────────────────────────

@login_required
def activity_report_view(request):
    if not has_role(request.user, 'admin', 'sales_manager'):
        return render(request, 'reports/unauthorized.html')

    ctx = _base_context(request)
    period, date_from, date_to = ctx['period'], ctx['date_from'], ctx['date_to']
    agent_id = ctx['selected_agent']

    activities = Activity.objects.all()
    if agent_id:
        activities = activities.filter(assigned_to_id=agent_id)
    if date_from:
        activities = activities.filter(created_at__date__gte=date_from, created_at__date__lte=date_to)

    total = activities.count()
    completed = activities.filter(is_completed=True).count()
    overdue = activities.filter(
        is_completed=False, scheduled_at__lt=timezone.now()
    ).count()
    completion_rate = round((completed / total * 100), 1) if total > 0 else 0

    # Per-agent breakdown
    agents = UserProfile.objects.filter(
        is_active=True, role__name='sales_agent'
    ).select_related('user')

    agent_data = []
    for agent in agents:
        a_qs = activities.filter(assigned_to=agent.user)
        a_total = a_qs.count()
        a_done = a_qs.filter(is_completed=True).count()
        a_overdue = a_qs.filter(is_completed=False, scheduled_at__lt=timezone.now()).count()
        agent_data.append({
            'agent': agent,
            'total': a_total,
            'completed': a_done,
            'pending': a_total - a_done,
            'overdue': a_overdue,
            'rate': round((a_done / a_total * 100), 1) if a_total > 0 else 0,
        })

    agent_data.sort(key=lambda x: -x['rate'])

    # By type
    type_data = list(
        activities.values('activity_type__name_ar', 'activity_type__color')
        .annotate(count=Count('id'))
        .order_by('-count')
    )

    # Trend
    trend = list(
        activities.annotate(week=TruncWeek('created_at'))
        .values('week')
        .annotate(count=Count('id'))
        .order_by('week')
    )[-12:]

    ctx.update({
        'total_activities': total,
        'completed_activities': completed,
        'overdue_activities': overdue,
        'completion_rate': completion_rate,
        'agent_data': agent_data,
        'type_labels': json.dumps([t['activity_type__name_ar'] or 'غير محدد' for t in type_data]),
        'type_values': json.dumps([t['count'] for t in type_data]),
        'type_colors': json.dumps([t['activity_type__color'] or '#6c757d' for t in type_data]),
        'trend_labels': json.dumps([t['week'].strftime('%m/%d') for t in trend]),
        'trend_values': json.dumps([t['count'] for t in trend]),
        'agent_names': json.dumps([a['agent'].full_name for a in agent_data]),
        'agent_completed': json.dumps([a['completed'] for a in agent_data]),
        'agent_pending': json.dumps([a['pending'] for a in agent_data]),
    })
    return render(request, 'reports/activity_report.html', ctx)


# ─── Excel Exports ────────────────────────────────────────────────────────────

@login_required
def reports_export_view(request):
    """Generic financial export."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        return HttpResponse(status=403)

    import openpyxl
    from django.utils.timezone import now

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = 'Payments'
    worksheet.sheet_view.rightToLeft = True

    columns = ['الدفعة', 'العميل', 'المبلغ', 'النوع', 'تاريخ الاستحقاق', 'الحالة']
    worksheet.append(columns)

    try:
        from apps.payments.models import Payment
        payments = Payment.objects.all().select_related('lead', 'status', 'payment_type')
        for payment in payments:
            worksheet.append([
                payment.title,
                payment.lead.full_name,
                float(payment.amount),
                payment.payment_type.name_ar if payment.payment_type else '',
                payment.due_date.strftime("%Y-%m-%d") if payment.due_date else '',
                payment.status.name_ar if payment.status else '',
            ])
    except Exception:
        pass

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="financial_report_{now().strftime("%Y%m%d")}.xlsx"'
    workbook.save(response)
    return response


@login_required
def export_sales_performance(request):
    """Export sales agent leaderboard to Excel."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        return HttpResponse(status=403)

    import openpyxl
    from django.utils.timezone import now

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'أداء المبيعات'
    ws.sheet_view.rightToLeft = True

    ws.append(['البائع', 'العملاء', 'صفقات رابحة', 'خسائر', 'نسبة التحويل %', 'الأنشطة'])

    agents = UserProfile.objects.filter(is_active=True, role__name='sales_agent').select_related('user')
    won_stage = Stage.objects.filter(is_won=True).first()
    lost_stage = Stage.objects.filter(is_lost=True).first()

    for agent in agents:
        leads = Lead.objects.filter(assigned_to=agent.user, is_active=True)
        total = leads.count()
        won = leads.filter(current_stage=won_stage).count() if won_stage else 0
        lost = leads.filter(current_stage=lost_stage).count() if lost_stage else 0
        rate = round((won / total * 100), 1) if total > 0 else 0
        acts = Activity.objects.filter(assigned_to=agent.user).count()
        ws.append([agent.full_name, total, won, lost, rate, acts])

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="sales_performance_{now().strftime("%Y%m%d")}.xlsx"'
    wb.save(response)
    return response


@login_required
def export_pipeline_analytics(request):
    """Export pipeline data to Excel."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        return HttpResponse(status=403)

    import openpyxl
    from django.utils.timezone import now

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Pipeline'
    ws.sheet_view.rightToLeft = True

    ws.append(['المرحلة', 'عدد العملاء', 'الترتيب'])
    for stage in Stage.objects.filter(is_active=True).order_by('order'):
        count = Lead.objects.filter(is_active=True, current_stage=stage).count()
        ws.append([stage.name_ar, count, stage.order])

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="pipeline_{now().strftime("%Y%m%d")}.xlsx"'
    wb.save(response)
    return response


@login_required
def export_project_report(request):
    """Export project/unit report to Excel."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        return HttpResponse(status=403)

    import openpyxl
    from django.utils.timezone import now

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'المشاريع'
    ws.sheet_view.rightToLeft = True

    ws.append(['المشروع', 'الوحدات', 'متاح', 'مباع', 'محجوز', 'أقل سعر', 'أعلى سعر', 'متوسط السعر'])
    for proj in Project.objects.filter(is_active=True).prefetch_related('units'):
        units = proj.units.filter(is_active=True)
        total = units.count()
        avail = units.filter(status__name__in=['Available', 'متاح']).count()
        sold = units.filter(status__name__in=['Sold', 'مباع']).count()
        reserved = units.filter(status__name__in=['Reserved', 'محجوز']).count()
        stats = units.aggregate(mn=Min('price'), mx=Max('price'), av=Avg('price'))
        ws.append([
            proj.name, total, avail, sold, reserved,
            float(stats['mn'] or 0), float(stats['mx'] or 0), round(float(stats['av'] or 0)),
        ])

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="projects_{now().strftime("%Y%m%d")}.xlsx"'
    wb.save(response)
    return response


@login_required
def export_activity_report(request):
    """Export activity report to Excel."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        return HttpResponse(status=403)

    import openpyxl
    from django.utils.timezone import now

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'الأنشطة'
    ws.sheet_view.rightToLeft = True

    ws.append(['البائع', 'إجمالي', 'مكتملة', 'معلقة', 'متأخرة', 'نسبة الإنجاز %'])
    agents = UserProfile.objects.filter(is_active=True, role__name='sales_agent').select_related('user')
    for agent in agents:
        a = Activity.objects.filter(assigned_to=agent.user)
        total = a.count()
        done = a.filter(is_completed=True).count()
        overdue = a.filter(is_completed=False, scheduled_at__lt=timezone.now()).count()
        pending = total - done
        rate = round((done / total * 100), 1) if total > 0 else 0
        ws.append([agent.full_name, total, done, pending, overdue, rate])

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="activities_{now().strftime("%Y%m%d")}.xlsx"'
    wb.save(response)
    return response


# ─── Financial Report ──────────────────────────────────────────────────────────

@login_required
def financial_report_view(request):
    """تقرير مالي شامل — المحصّل / المستقبلي / المتأخرات / المتعثرين."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        return render(request, 'reports/unauthorized.html')

    from apps.payments.models import Invoice, Installment, InstallmentPayment

    ctx = _base_context(request)
    today = timezone.now().date()
    agent_id = ctx['selected_agent']
    project_filter = ctx['selected_project']

    # Base querysets
    active_invoices = Invoice.objects.filter(status__in=['active', 'completed']).select_related(
        'lead', 'unit', 'unit__project',
    )
    all_installments = Installment.objects.filter(
        invoice__status__in=['active', 'completed'],
    ).select_related('invoice', 'invoice__lead', 'invoice__unit', 'invoice__unit__project')

    # Apply filters
    if project_filter:
        active_invoices = active_invoices.filter(unit__project_id=project_filter)
        all_installments = all_installments.filter(invoice__unit__project_id=project_filter)
    if agent_id:
        active_invoices = active_invoices.filter(lead__assigned_to_id=agent_id)
        all_installments = all_installments.filter(invoice__lead__assigned_to_id=agent_id)

    # === KPIs ===
    total_collected = active_invoices.aggregate(t=Sum('paid_amount'))['t'] or 0
    total_amount = active_invoices.aggregate(t=Sum('total_amount'))['t'] or 0
    total_remaining = total_amount - total_collected

    # Future installments
    future_installments = all_installments.filter(status__in=['pending', 'partial'], due_date__gt=today)
    total_future = future_installments.aggregate(total=Sum('amount'), paid=Sum('paid_amount'))
    future_amount = (total_future['total'] or 0) - (total_future['paid'] or 0)

    # Overdue
    overdue_installments = all_installments.filter(status__in=['pending', 'partial'], due_date__lt=today)
    overdue_agg = overdue_installments.aggregate(total=Sum('amount'), paid=Sum('paid_amount'))
    overdue_amount = (overdue_agg['total'] or 0) - (overdue_agg['paid'] or 0)
    overdue_count = overdue_installments.count()

    # Defaulters (>30 days)
    thirty_days_ago = today - timedelta(days=30)
    defaulter_installments = all_installments.filter(
        status__in=['pending', 'partial'], due_date__lt=thirty_days_ago,
    ).values('invoice__lead__full_name', 'invoice__lead_id').annotate(
        total_overdue=Sum(F('amount') - F('paid_amount')),
        count=Count('id'),
    ).order_by('-total_overdue')

    # Per-project breakdown
    per_project = active_invoices.values('unit__project__name').annotate(
        total=Sum('total_amount'), paid=Sum('paid_amount'),
    ).order_by('-total')

    # Monthly collection trend
    monthly_collections = InstallmentPayment.objects.filter(
        installment__invoice__status__in=['active', 'completed'],
    )
    if project_filter:
        monthly_collections = monthly_collections.filter(
            installment__invoice__unit__project_id=project_filter,
        )
    if agent_id:
        monthly_collections = monthly_collections.filter(
            installment__invoice__lead__assigned_to_id=agent_id,
        )
    monthly_data = monthly_collections.annotate(
        month=TruncMonth('payment_date')
    ).values('month').annotate(total=Sum('amount')).order_by('month')

    monthly_labels = json.dumps([d['month'].strftime('%Y/%m') for d in monthly_data] if monthly_data else [])
    monthly_values = json.dumps([float(d['total']) for d in monthly_data] if monthly_data else [])

    ctx.update({
        'total_collected': total_collected,
        'total_amount': total_amount,
        'total_remaining': total_remaining,
        'future_amount': future_amount,
        'overdue_amount': overdue_amount,
        'overdue_count': overdue_count,
        'defaulters': list(defaulter_installments[:20]),
        'per_project': list(per_project),
        'monthly_labels': monthly_labels,
        'monthly_values': monthly_values,
        'collection_rate': round(total_collected / total_amount * 100, 1) if total_amount > 0 else 0,
        'overdue_installments': overdue_installments[:20],
    })
    return render(request, 'reports/financial_report.html', ctx)


@login_required
def reports_export_view(request):
    """Export financial report to Excel."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        return HttpResponse(status=403)

    from apps.payments.models import Invoice, Installment
    import openpyxl
    from django.utils.timezone import now

    wb = openpyxl.Workbook()

    ws1 = wb.active
    ws1.title = 'الفواتير'
    ws1.sheet_view.rightToLeft = True
    ws1.append(['رقم الفاتورة', 'العميل', 'الوحدة', 'المشروع', 'الإجمالي', 'المحصّل', 'المتبقي', 'الحالة', 'التاريخ'])

    for inv in Invoice.objects.filter(status__in=['active', 'completed']).select_related('lead', 'unit', 'unit__project'):
        ws1.append([
            inv.invoice_number, inv.lead.full_name, inv.unit.unit_number,
            inv.unit.project.name, float(inv.total_amount), float(inv.paid_amount),
            float(inv.remaining_amount), inv.get_status_display(),
            inv.created_at.strftime('%Y/%m/%d'),
        ])

    ws2 = wb.create_sheet('المتأخرات')
    ws2.sheet_view.rightToLeft = True
    ws2.append(['الفاتورة', 'العميل', 'القسط', 'المبلغ', 'المدفوع', 'المتبقي', 'تاريخ الاستحقاق'])

    today = timezone.now().date()
    for inst in Installment.objects.filter(
        invoice__status='active', status__in=['pending', 'partial'], due_date__lt=today,
    ).select_related('invoice', 'invoice__lead'):
        ws2.append([
            inst.invoice.invoice_number, inst.invoice.lead.full_name, inst.label,
            float(inst.amount), float(inst.paid_amount), float(inst.remaining),
            inst.due_date.strftime('%Y/%m/%d'),
        ])

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="financial_{now().strftime("%Y%m%d")}.xlsx"'
    wb.save(response)
    return response

