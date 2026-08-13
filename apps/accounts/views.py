"""
Accounts Views - Template-based views for web interface.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db.models import Count, Q
from django.utils import timezone

from .forms import LoginForm, UserCreateForm, UserUpdateForm
from .models import Role, UserProfile
from .permissions import has_role


def login_view(request):
    """User login page."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'مرحباً {user.get_full_name() or user.username} 👋')
            next_url = request.GET.get('next', '/')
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
    """Main dashboard - content varies by role."""
    import json
    from datetime import timedelta

    user = request.user
    profile = user.profile
    today = timezone.now().date()

    from apps.projects.models import Project, Unit
    from apps.pipeline.models import Stage
    from apps.leads.models import Lead
    from apps.activities.models import Activity

    context = {
        'today': today,
    }

    # Common for all roles
    stages = Stage.objects.filter(is_active=True).order_by('order')

    if profile.is_admin or profile.is_manager:
        # Manager/Admin dashboard
        context['total_projects'] = Project.objects.filter(is_active=True).count()
        context['total_units'] = Unit.objects.filter(is_active=True).count()
        total_leads = Lead.objects.filter(is_active=True).count()
        context['total_leads'] = total_leads

        # Sales team stats
        sales_profiles = UserProfile.objects.filter(
            is_active=True,
            role__name='sales_agent'
        ).select_related('user', 'role')
        context['sales_team'] = sales_profiles
        context['total_sales_agents'] = sales_profiles.count()

        # Conversion rate
        won_stage = Stage.objects.filter(is_won=True).first()
        won_count = Lead.objects.filter(is_active=True, current_stage=won_stage).count() if won_stage else 0
        context['won_count'] = won_count
        context['conversion_rate'] = round((won_count / total_leads * 100), 1) if total_leads > 0 else 0

        # Stage stats with lead counts + chart data
        stage_data = []
        chart_labels = []
        chart_values = []
        chart_colors = []
        for stage in stages:
            count = Lead.objects.filter(is_active=True, current_stage=stage).count()
            stage_data.append({'stage': stage, 'count': count})
            chart_labels.append(stage.name_ar)
            chart_values.append(count)
            chart_colors.append(stage.color)
        context['stage_data'] = stage_data
        context['stage_labels'] = json.dumps(chart_labels)
        context['stage_values'] = json.dumps(chart_values)
        context['stage_colors'] = json.dumps(chart_colors)

        # Today's activities
        context['today_activities'] = Activity.objects.filter(
            scheduled_at__date=today, is_completed=False
        ).select_related('lead', 'activity_type', 'assigned_to').order_by('scheduled_at')[:10]

        # Overdue activities
        context['overdue_count'] = Activity.objects.filter(
            is_completed=False, scheduled_at__lt=timezone.now()
        ).count()

        # Recent leads (last 5)
        context['recent_leads'] = Lead.objects.filter(
            is_active=True
        ).select_related('assigned_to', 'current_stage', 'source').order_by('-created_at')[:5]

        # Weekly trend (last 8 weeks)
        from django.db.models.functions import TruncWeek
        eight_weeks_ago = timezone.now() - timedelta(weeks=8)
        weekly_trend = list(
            Lead.objects.filter(created_at__gte=eight_weeks_ago)
            .annotate(week=TruncWeek('created_at'))
            .values('week')
            .annotate(count=Count('id'))
            .order_by('week')
        )
        context['weekly_labels'] = json.dumps([w['week'].strftime('%m/%d') for w in weekly_trend])
        context['weekly_values'] = json.dumps([w['count'] for w in weekly_trend])

    else:
        # Sales agent dashboard
        total_leads = Lead.objects.filter(is_active=True, assigned_to=user).count()
        context['total_leads'] = total_leads
        context['total_projects'] = Project.objects.filter(is_active=True).count()
        context['total_units'] = Unit.objects.filter(is_active=True).count()
        context['total_sales_agents'] = 0

        won_stage = Stage.objects.filter(is_won=True).first()
        won_count = Lead.objects.filter(is_active=True, assigned_to=user, current_stage=won_stage).count() if won_stage else 0
        context['won_count'] = won_count
        context['conversion_rate'] = round((won_count / total_leads * 100), 1) if total_leads > 0 else 0

        stage_data = []
        chart_labels = []
        chart_values = []
        chart_colors = []
        for stage in stages:
            count = Lead.objects.filter(
                is_active=True, current_stage=stage, assigned_to=user
            ).count()
            stage_data.append({'stage': stage, 'count': count})
            chart_labels.append(stage.name_ar)
            chart_values.append(count)
            chart_colors.append(stage.color)
        context['stage_data'] = stage_data
        context['stage_labels'] = json.dumps(chart_labels)
        context['stage_values'] = json.dumps(chart_values)
        context['stage_colors'] = json.dumps(chart_colors)

        context['today_activities'] = Activity.objects.filter(
            assigned_to=user, scheduled_at__date=today, is_completed=False
        ).select_related('lead', 'activity_type').order_by('scheduled_at')[:10]

        context['overdue_count'] = Activity.objects.filter(
            assigned_to=user, is_completed=False, scheduled_at__lt=timezone.now()
        ).count()

        context['recent_leads'] = Lead.objects.filter(
            is_active=True, assigned_to=user
        ).select_related('assigned_to', 'current_stage', 'source').order_by('-created_at')[:5]

        context['weekly_labels'] = '[]'
        context['weekly_values'] = '[]'

    return render(request, 'accounts/dashboard.html', context)


@login_required
def user_list_view(request):
    """List all users (Admin only)."""
    if not has_role(request.user, 'admin'):
        messages.error(request, 'ليس لديك صلاحية الوصول.')
        return redirect('dashboard')

    users = UserProfile.objects.select_related(
        'user', 'role', 'manager__user'
    ).order_by('-created_at')

    # Search
    search = request.GET.get('search', '')
    if search:
        users = users.filter(
            Q(user__first_name__icontains=search) |
            Q(user__last_name__icontains=search) |
            Q(user__username__icontains=search) |
            Q(phone__icontains=search)
        )

    # Filter by role
    role_filter = request.GET.get('role', '')
    if role_filter:
        users = users.filter(role_id=role_filter)

    context = {
        'profiles': users,
        'roles': Role.objects.filter(is_active=True),
        'search': search,
        'role_filter': role_filter,
    }
    return render(request, 'accounts/user_list.html', context)


@login_required
def user_create_view(request):
    """Create new user (Admin only)."""
    if not has_role(request.user, 'admin'):
        messages.error(request, 'ليس لديك صلاحية الوصول.')
        return redirect('dashboard')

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
    """Update existing user (Admin only)."""
    if not has_role(request.user, 'admin'):
        messages.error(request, 'ليس لديك صلاحية الوصول.')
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
