"""
Accounts Views - Template-based views for web interface and permissions management.
"""
import json
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.http import JsonResponse, HttpResponseForbidden

from .forms import (
    LoginForm, UserCreateForm, UserUpdateForm, RoleForm,
    UserProfileSelfUpdateForm, UserPasswordChangeCustomForm
)
from .models import Role, UserProfile
from .permissions import has_role, is_broker_user, MODULES_REGISTRY, ROLE_PRESETS


def login_view(request):
    """User login page."""
    if request.user.is_authenticated:
        if hasattr(request.user, 'broker_employee_profile'):
            return redirect('broker_portal_dashboard')
        return redirect('dashboard')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'مرحباً {user.get_full_name() or user.username} 👋')

            # If user is a broker partner/employee, redirect directly to broker portal
            if hasattr(user, 'broker_employee_profile'):
                return redirect('broker_portal_dashboard')

            next_url = request.POST.get('next') or request.GET.get('next') or '/'
            if not url_has_allowed_host_and_scheme(
                url=next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                next_url = '/'
            return redirect(next_url)
        else:
            messages.error(request, 'اسم المستخدم أو كلمة المرور غير صحيحة.')
    else:
        form = LoginForm()

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    """User logout."""
    logout(request)
    messages.info(request, 'تم تسجيل الخروج بنجاح.')
    return redirect('login')


@login_required
def dashboard_view(request):
    """Main dashboard with comprehensive financial, sales, pipeline, and inventory intelligence."""
    # If user is a broker partner/employee, redirect directly to broker portal dashboard
    if hasattr(request.user, 'broker_employee_profile'):
        return redirect('broker_portal_dashboard')

    from django.db.models.functions import TruncWeek

    user = request.user
    profile = getattr(user, 'profile', None)
    if not profile:
        from .models import Role, UserProfile
        if user.is_superuser:
            default_role = Role.objects.filter(name='admin', is_active=True).first()
        else:
            default_role = Role.objects.filter(name='sales_agent', is_active=True).first()
            if not default_role:
                candidates = Role.objects.filter(is_active=True).exclude(
                    name__in=['admin', 'sales_manager']
                ).order_by('-id')
                default_role = next((r for r in candidates if not r.has_full_access), None)
        if not default_role:
            messages.error(request, 'حسابك غير مرتبط بدور وظيفي نشط. يرجى التواصل مع مدير النظام.')
            logout(request)
            return redirect('login')
        profile, _ = UserProfile.objects.get_or_create(user=user, defaults={'role': default_role})
    now = timezone.now()
    today = now.date()

    from apps.projects.models import Project, Unit
    from apps.pipeline.models import Stage
    from apps.leads.models import Lead
    from apps.activities.models import Activity
    from apps.payments.models import Invoice
    from apps.client_requests.models import ClientRequest

    is_manager = profile.is_manager

    # ── Timeframe Filter ──
    period = request.GET.get('period', 'all')
    start_dt = None
    if period == 'today':
        start_dt = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == 'week':
        start_dt = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == 'month':
        start_dt = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    elif period == 'year':
        start_dt = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)

    # ── Base QuerySets scoped by Role & Scope ──
    leads_scope = profile.get_scope('leads')
    if is_manager or leads_scope == 'all':
        lead_base = Lead.objects.filter(is_active=True)
        inv_base = Invoice.objects.filter(status__in=['active', 'completed'])
        req_base = ClientRequest.objects.all()
        act_base = Activity.objects.all()
    else:
        lead_base = Lead.objects.filter(is_active=True).filter(Q(assigned_to=user) | Q(created_by=user))
        inv_base = Invoice.objects.filter(status__in=['active', 'completed']).filter(Q(lead__assigned_to=user) | Q(lead__created_by=user) | Q(created_by=user))
        req_base = ClientRequest.objects.filter(Q(lead__assigned_to=user) | Q(lead__created_by=user) | Q(created_by=user))
        act_base = Activity.objects.filter(Q(assigned_to=user) | Q(created_by=user) | Q(lead__assigned_to=user) | Q(lead__created_by=user))

    # ── Filter by Period if selected ──
    inv_period = inv_base.filter(created_at__gte=start_dt) if start_dt else inv_base
    lead_period = lead_base.filter(created_at__gte=start_dt) if start_dt else lead_base
    req_period = req_base.filter(created_at__gte=start_dt) if start_dt else req_base

    # ── Financial & Sales KPIs ──
    sales_volume = inv_period.aggregate(total=Sum('total_amount'))['total'] or 0
    collected_amount = inv_period.aggregate(paid=Sum('paid_amount'))['paid'] or 0
    remaining_amount = sales_volume - collected_amount
    collection_rate = round((collected_amount / sales_volume * 100), 1) if sales_volume > 0 else 0
    contracts_count = inv_period.count()

    # ── Leads & Conversion KPIs ──
    total_leads = lead_base.count()
    period_leads_count = lead_period.count()
    won_stage = Stage.objects.filter(is_won=True).first()
    won_count = lead_period.filter(current_stage=won_stage).count() if won_stage else 0
    conversion_rate = round((won_count / period_leads_count * 100), 1) if period_leads_count > 0 else 0

    # ── Client Requests KPIs ──
    total_requests = req_period.count()
    active_requests = req_period.filter(closed_at__isnull=True).count()
    won_requests = req_period.filter(Q(status__name__iexact='won') | Q(status__name_ar='ناجح') | Q(selected_unit__isnull=False)).count()
    requests_won_rate = round((won_requests / total_requests * 100), 1) if total_requests > 0 else 0

    # ── Inventory Units Stats ──
    total_units = Unit.objects.filter(is_active=True).count()
    available_units = Unit.objects.filter(is_active=True).filter(Q(status__name__iexact='available') | Q(status__name_ar='متاح')).count()
    reserved_units = Unit.objects.filter(is_active=True).filter(Q(status__name__iexact='reserved') | Q(status__name_ar='محجوز')).count()
    sold_units = Unit.objects.filter(is_active=True).filter(Q(status__name__iexact='sold') | Q(status__name_ar='مباع')).count()
    available_pct = round((available_units / total_units * 100), 1) if total_units > 0 else 0
    total_projects = Project.objects.filter(is_active=True).count()

    # ── Pipeline Stages Funnel Data ──
    stages = Stage.objects.filter(is_active=True).order_by('order')
    stage_data = []
    chart_labels = []
    chart_values = []
    chart_colors = []
    for stage in stages:
        count = lead_base.filter(current_stage=stage).count()
        pct = round((count / total_leads * 100), 1) if total_leads > 0 else 0
        stage_data.append({'stage': stage, 'count': count, 'pct': pct})
        chart_labels.append(stage.name_ar)
        chart_values.append(count)
        chart_colors.append(stage.color)

    # ── Activities & Today's Actions ──
    today_activities = act_base.filter(
        scheduled_at__date=today, is_completed=False
    ).select_related('lead', 'activity_type', 'assigned_to').order_by('scheduled_at')[:10]

    overdue_count = act_base.filter(
        is_completed=False, scheduled_at__lt=now
    ).count()

    # ── Sales Leaderboard (for managers) ──
    leaderboard = []
    if is_manager:
        sales_agents = User.objects.filter(is_active=True, profile__role__name='sales_agent')
        for agent in sales_agents:
            agent_invs = Invoice.objects.filter(status__in=['active', 'completed'], lead__assigned_to=agent)
            agent_sales = agent_invs.aggregate(s=Sum('total_amount'))['s'] or 0
            deals_count = agent_invs.count()
            agent_acts = Activity.objects.filter(assigned_to=agent, is_completed=True).count()
            agent_leads = Lead.objects.filter(is_active=True, assigned_to=agent).count()

            leaderboard.append({
                'agent': agent,
                'sales_volume': agent_sales,
                'deals_count': deals_count,
                'completed_acts': agent_acts,
                'leads_count': agent_leads,
            })
        leaderboard.sort(key=lambda x: (x['sales_volume'], x['deals_count']), reverse=True)

    # ── Recent Highlights ──
    recent_won_deals = inv_base.select_related('lead', 'unit', 'unit__project').order_by('-created_at')[:5]
    recent_requests = req_base.select_related('lead', 'status', 'preferred_unit_type', 'preferred_project').order_by('-created_at')[:5]
    recent_leads = lead_base.select_related('assigned_to', 'current_stage', 'source').order_by('-created_at')[:5]

    # ── Weekly Leads Trend Chart ──
    eight_weeks_ago = now - timedelta(weeks=8)
    weekly_trend = list(
        lead_base.filter(created_at__gte=eight_weeks_ago)
        .annotate(week=TruncWeek('created_at'))
        .values('week')
        .annotate(count=Count('id'))
        .order_by('week')
    )
    weekly_labels = [w['week'].strftime('%m/%d') for w in weekly_trend]
    weekly_values = [w['count'] for w in weekly_trend]

    # ── Stale Leads Alert ──
    from apps.leads.services import get_stale_leads_queryset
    from apps.settings_app.models import SystemSettings
    sys_settings = SystemSettings.get_settings()
    stale_days = sys_settings.stale_lead_days or 5
    stale_alert_enabled = sys_settings.stale_lead_alert_enabled
    stale_leads_qs = get_stale_leads_queryset(lead_base, days=stale_days)
    stale_leads_count = stale_leads_qs.count()

    context = {
        'today': today,
        'period': period,
        'is_manager': is_manager,
        # Financials
        'sales_volume': sales_volume,
        'collected_amount': collected_amount,
        'remaining_amount': remaining_amount,
        'collection_rate': collection_rate,
        'contracts_count': contracts_count,
        # Leads & Conversion
        'total_leads': total_leads,
        'period_leads_count': period_leads_count,
        'won_count': won_count,
        'conversion_rate': conversion_rate,
        'stale_leads_count': stale_leads_count,
        'stale_days': stale_days,
        'stale_alert_enabled': stale_alert_enabled,
        # Client Requests
        'total_requests': total_requests,
        'active_requests': active_requests,
        'won_requests': won_requests,
        'requests_won_rate': requests_won_rate,
        # Inventory
        'total_projects': total_projects,
        'total_units': total_units,
        'available_units': available_units,
        'reserved_units': reserved_units,
        'sold_units': sold_units,
        'available_pct': available_pct,
        # Pipeline & Funnel
        'stage_data': stage_data,
        'stage_labels': json.dumps(chart_labels),
        'stage_values': json.dumps(chart_values),
        'stage_colors': json.dumps(chart_colors),
        'weekly_labels': json.dumps(weekly_labels),
        'weekly_values': json.dumps(weekly_values),
        # Operations
        'today_activities': today_activities,
        'overdue_count': overdue_count,
        # Feeds & Leaderboard
        'total_sales_agents': len(leaderboard) if is_manager else 0,
        'leaderboard': leaderboard,
        'recent_won_deals': recent_won_deals,
        'recent_requests': recent_requests,
        'recent_leads': recent_leads,
    }

    return render(request, 'accounts/dashboard.html', context)


# ══════════════════════════════════════════════════════════════════
# USER MANAGEMENT VIEWS
# ══════════════════════════════════════════════════════════════════

@login_required
def user_list_view(request):
    """List all users (Admin/Manage Users only)."""
    if is_broker_user(request.user):
        return HttpResponseForbidden('غير مصرح لشركاء البروكر بالوصول إلى إدارة المستخدمين.')
    profile = getattr(request.user, 'profile', None)
    if not (request.user.is_superuser or (profile and (profile.is_admin or profile.has_perm('settings', 'manage_users')))):
        messages.error(request, 'ليس لديك صلاحية الوصول لإدارة المستخدمين.')
        return redirect('dashboard')

    users = UserProfile.objects.select_related(
        'user', 'role', 'manager__user'
    ).order_by('-created_at')

    search = request.GET.get('search', '')
    if search:
        users = users.filter(
            Q(user__first_name__icontains=search) |
            Q(user__last_name__icontains=search) |
            Q(user__username__icontains=search) |
            Q(phone__icontains=search)
        )

    role_filter = request.GET.get('role', '')
    if role_filter:
        users = users.filter(role_id=role_filter)

    all_profiles = UserProfile.objects.select_related('user', 'role')
    total_users = all_profiles.count()
    active_users = all_profiles.filter(is_active=True).count()
    managers_count = all_profiles.filter(role__name__in=['sales_manager', 'admin'], is_active=True).count()
    agents_count = all_profiles.filter(role__name='sales_agent', is_active=True).count()

    from apps.settings_app.models import SystemSettings
    sys_settings = SystemSettings.get_settings()
    plan = sys_settings.subscription_plan
    max_users = plan.max_users if plan else 0
    is_limit_reached = bool(plan and max_users > 0 and active_users >= max_users)

    context = {
        'profiles': users,
        'roles': Role.objects.filter(is_active=True),
        'search': search,
        'role_filter': role_filter,
        'total_users': total_users,
        'active_users': active_users,
        'managers_count': managers_count,
        'agents_count': agents_count,
        'plan': plan,
        'max_users': max_users,
        'is_limit_reached': is_limit_reached,
        'create_form': UserCreateForm(),
    }
    return render(request, 'accounts/user_list.html', context)


@login_required
def user_create_view(request):
    """Create new user."""
    if is_broker_user(request.user):
        return HttpResponseForbidden('غير مصرح لشركاء البروكر بالوصول إلى إدارة المستخدمين.')
    profile = getattr(request.user, 'profile', None)
    if not (request.user.is_superuser or (profile and (profile.is_admin or profile.has_perm('settings', 'manage_users')))):
        messages.error(request, 'ليس لديك صلاحية لإضافة مستخدمين.')
        return redirect('dashboard')

    from apps.settings_app.models import SystemSettings
    sys_settings = SystemSettings.get_settings()
    plan = sys_settings.subscription_plan
    active_users = UserProfile.objects.filter(is_active=True).count()
    if plan and plan.max_users > 0 and active_users >= plan.max_users:
        messages.error(
            request,
            f'⚠️ لقد وصلت إلى الحد الأقصى للمستخدمين المسموح به في باقتك الحالية ({plan.name_ar}: {plan.max_users} مستخدمين). يرجى الترقية لإضافة مستخدمين جدد.'
        )
        return redirect('user_list')

    if request.method == 'POST':
        form = UserCreateForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()

            UserProfile.objects.create(
                user=user,
                role=form.cleaned_data['role'],
                phone=form.cleaned_data.get('phone', ''),
                manager=form.cleaned_data.get('manager'),
            )

            messages.success(request, f'تم إنشاء المستخدم {user.get_full_name()} بنجاح.')
            return redirect('user_list')
    else:
        form = UserCreateForm()

    return render(request, 'accounts/user_form.html', {
        'form': form,
        'title': 'إضافة مستخدم جديد',
        'is_create': True,
    })


@login_required
def user_update_view(request, pk):
    """Update existing user."""
    if is_broker_user(request.user):
        return HttpResponseForbidden('غير مصرح لشركاء البروكر بالوصول إلى إدارة المستخدمين.')
    req_profile = getattr(request.user, 'profile', None)
    if not (request.user.is_superuser or (req_profile and (req_profile.is_admin or req_profile.has_perm('settings', 'manage_users')))):
        messages.error(request, 'ليس لديك صلاحية لتعديل المستخدمين.')
        return redirect('dashboard')

    profile = get_object_or_404(UserProfile.objects.select_related('user', 'role'), pk=pk)
    user = profile.user

    if request.method == 'POST':
        form = UserUpdateForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            profile.role = form.cleaned_data['role']
            profile.phone = form.cleaned_data.get('phone', '')
            profile.manager = form.cleaned_data.get('manager')
            profile.is_active = form.cleaned_data.get('is_active', True)
            profile.save()

            messages.success(request, f'تم تحديث بيانات {user.get_full_name()} بنجاح.')
            return redirect('user_list')
    else:
        form = UserUpdateForm(instance=user, initial={
            'role': profile.role,
            'phone': profile.phone,
            'manager': profile.manager,
            'is_active': profile.is_active,
        })

    return render(request, 'accounts/user_form.html', {
        'form': form,
        'title': f'تعديل - {user.get_full_name()}',
        'is_create': False,
        'profile': profile,
    })


# ══════════════════════════════════════════════════════════════════
# ROLE & PERMISSIONS MANAGEMENT (NEW)
# ══════════════════════════════════════════════════════════════════

def _parse_permissions_from_post(post_data):
    """Helper to convert permission matrix checkboxes from POST into structured JSON."""
    is_full_access = post_data.get('full_access') in ['on', 'true', '1']
    if is_full_access:
        return {'full_access': True, 'modules': {}}

    modules_cfg = {}
    for module in MODULES_REGISTRY:
        mod_id = module['id']
        is_mod_enabled = post_data.get(f'module_{mod_id}_enabled') in ['on', 'true', '1']
        scope = post_data.get(f'module_{mod_id}_scope', 'assigned_only')

        mod_dict = {
            'enabled': is_mod_enabled,
            'scope': scope,
        }

        for action in module['actions']:
            act_id = action['id']
            is_act_granted = post_data.get(f'perm_{mod_id}_{act_id}') in ['on', 'true', '1']
            mod_dict[act_id] = is_act_granted and is_mod_enabled

        modules_cfg[mod_id] = mod_dict

    return {
        'full_access': False,
        'modules': modules_cfg,
    }


@login_required
def role_list_view(request):
    """List all user roles with active user counts and enabled modules."""
    if is_broker_user(request.user):
        return HttpResponseForbidden('غير مصرح لشركاء البروكر بالوصول إلى إدارة الأدوار.')
    profile = getattr(request.user, 'profile', None)
    if not (request.user.is_superuser or (profile and (profile.is_admin or profile.has_perm('settings', 'manage_roles')))):
        messages.error(request, 'ليس لديك صلاحية الوصول لإدارة الأدوار والصلاحيات.')
        return redirect('dashboard')

    roles = Role.objects.annotate(users_count=Count('users')).order_by('name')

    context = {
        'roles': roles,
        'total_roles': roles.count(),
        'active_roles': roles.filter(is_active=True).count(),
        'modules_registry': MODULES_REGISTRY,
        'role_presets': ROLE_PRESETS,
    }
    return render(request, 'accounts/role_list.html', context)


@login_required
def role_create_view(request):
    """Create a new role with dynamic permissions matrix."""
    if is_broker_user(request.user):
        return HttpResponseForbidden('غير مصرح لشركاء البروكر بالوصول إلى إدارة الأدوار.')
    profile = getattr(request.user, 'profile', None)
    if not (request.user.is_superuser or (profile and (profile.is_admin or profile.has_perm('settings', 'manage_roles')))):
        messages.error(request, 'ليس لديك صلاحية لإنشاء أدوار جديدة.')
        return redirect('dashboard')

    if request.method == 'POST':
        form = RoleForm(request.POST)
        if form.is_valid():
            role = form.save(commit=False)
            role.permissions = _parse_permissions_from_post(request.POST)
            role.save()

            messages.success(request, f'تم إنشاء الدور "{role.name_ar}" وتعيين صلاحياته بنجاح.')
            return redirect('role_list')
    else:
        form = RoleForm()

    context = {
        'form': form,
        'title': 'إضافة دور وصلاحيات جديدة',
        'is_create': True,
        'modules_registry': MODULES_REGISTRY,
        'role_presets_json': json.dumps(ROLE_PRESETS),
        'role_permissions': {},
    }
    return render(request, 'accounts/role_form.html', context)


@login_required
def role_update_view(request, pk):
    """Edit existing role and its permissions matrix."""
    if is_broker_user(request.user):
        return HttpResponseForbidden('غير مصرح لشركاء البروكر بالوصول إلى إدارة الأدوار.')
    profile = getattr(request.user, 'profile', None)
    if not (request.user.is_superuser or (profile and (profile.is_admin or profile.has_perm('settings', 'manage_roles')))):
        messages.error(request, 'ليس لديك صلاحية لتعديل هذا الدور.')
        return redirect('dashboard')

    role = get_object_or_404(Role, pk=pk)

    if request.method == 'POST':
        form = RoleForm(request.POST, instance=role)
        if form.is_valid():
            role = form.save(commit=False)
            # Admin role always preserves full access
            if role.name == 'admin':
                role.permissions = {'full_access': True}
            else:
                role.permissions = _parse_permissions_from_post(request.POST)
            role.save()

            messages.success(request, f'تم تحديث صلاحيات دور "{role.name_ar}" بنجاح.')
            return redirect('role_list')
    else:
        form = RoleForm(instance=role)

    context = {
        'form': form,
        'role': role,
        'title': f'تعديل صلاحيات: {role.name_ar}',
        'is_create': False,
        'modules_registry': MODULES_REGISTRY,
        'role_presets_json': json.dumps(ROLE_PRESETS),
        'role_permissions': role.permissions or {},
    }
    return render(request, 'accounts/role_form.html', context)


@login_required
def role_delete_view(request, pk):
    """Deactivate or delete a role if no users are attached."""
    if is_broker_user(request.user):
        return HttpResponseForbidden('غير مصرح لشركاء البروكر بالوصول إلى إدارة الأدوار.')
    profile = getattr(request.user, 'profile', None)
    if not (request.user.is_superuser or (profile and (profile.is_admin or profile.has_perm('settings', 'manage_roles')))):
        messages.error(request, 'ليس لديك صلاحية لحذف الأدوار.')
        return redirect('dashboard')

    role = get_object_or_404(Role, pk=pk)
    if role.name in ['admin', 'sales_manager', 'sales_agent']:
        messages.error(request, 'لا يمكن حذف الأدوار الأساسية للنظام.')
        return redirect('role_list')

    assigned_users_count = role.users.count()
    if assigned_users_count > 0:
        messages.error(request, f'لا يمكن حذف الدور "{role.name_ar}" لأنه مرتبط بـ {assigned_users_count} مستخدم. يرجى نقلهم لدور آخر أولاً.')
        return redirect('role_list')

    if request.method == 'POST':
        role_name = role.name_ar
        role.delete()
        messages.success(request, f'تم حذف الدور "{role_name}" بنجاح.')
        return redirect('role_list')

    return render(request, 'accounts/role_confirm_delete.html', {'role': role})


# ─── Self Profile View (ACC-01 & ACC-02) ──────────────────────────────────────

@login_required
def profile_view(request):
    """
    عرض وتعديل الملف الشخصي للمستخدم وتغيير كلمة المرور واستعراض الصلاحيات والأداء.
    """
    if is_broker_user(request.user):
        return HttpResponseForbidden('غير مصرح لشركاء البروكر بالوصول إلى ملف الموظف الداخلي.')
    user = request.user
    profile = getattr(user, 'profile', None)
    active_tab = request.POST.get('active_tab', 'profile_info') if request.method == 'POST' else 'profile_info'

    if request.method == 'POST':
        action = request.POST.get('action', 'update_profile')

        if action == 'update_profile':
            profile_form = UserProfileSelfUpdateForm(request.POST, request.FILES, instance=user, profile=profile)
            password_form = UserPasswordChangeCustomForm(user=user)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, 'تم حفظ وتحديث بياناتك الشخصية بنجاح.')
                return redirect('profile')
            else:
                messages.error(request, 'يرجى تصحيح الأخطاء الموضحة في بيانات الملف الشخصي.')
                active_tab = 'profile_info'

        elif action == 'change_password':
            profile_form = UserProfileSelfUpdateForm(instance=user, profile=profile)
            password_form = UserPasswordChangeCustomForm(user=user, data=request.POST)
            if password_form.is_valid():
                password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'تم تغيير كلمة المرور بنجاح والحفاظ على أمان جلستك.')
                return redirect('profile')
            else:
                messages.error(request, 'تعذر تغيير كلمة المرور. يرجى مراجعة وتصحيح الحقول الموضحة.')
                active_tab = 'security'
        else:
            profile_form = UserProfileSelfUpdateForm(instance=user, profile=profile)
            password_form = UserPasswordChangeCustomForm(user=user)
    else:
        profile_form = UserProfileSelfUpdateForm(instance=user, profile=profile)
        password_form = UserPasswordChangeCustomForm(user=user)

    # ── User Performance & Activity KPIs ──
    from apps.leads.models import Lead
    from apps.activities.models import Activity
    from apps.payments.models import Invoice

    assigned_leads_count = Lead.objects.filter(assigned_to=user, is_active=True).count()
    completed_activities_count = Activity.objects.filter(assigned_to=user, is_completed=True).count()
    closed_invoices_count = Invoice.objects.filter(lead__assigned_to=user, status__in=['active', 'completed']).count()
    total_sales_volume = Invoice.objects.filter(
        lead__assigned_to=user, status__in=['active', 'completed']
    ).aggregate(s=Sum('total_amount'))['s'] or 0

    recent_activities = Activity.objects.filter(
        Q(assigned_to=user) | Q(created_by=user)
    ).select_related('lead').order_by('-created_at')[:8]

    context = {
        'profile_form': profile_form,
        'password_form': password_form,
        'active_tab': active_tab,
        'profile': profile,
        'assigned_leads_count': assigned_leads_count,
        'completed_activities_count': completed_activities_count,
        'closed_invoices_count': closed_invoices_count,
        'total_sales_volume': total_sales_volume,
        'recent_activities': recent_activities,
        'modules_registry': MODULES_REGISTRY,
        'title': 'الملف الشخصي والحساب',
    }
    return render(request, 'accounts/profile.html', context)

