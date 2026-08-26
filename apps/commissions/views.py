from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum
from django.core.paginator import Paginator
from django.utils import timezone
from django.contrib.auth.models import User
from django.views.decorators.http import require_POST

from apps.accounts.permissions import has_role
from apps.payments.models import Invoice
from .models import CommissionPlan, CommissionTier, SalesTarget, DealCommission
from .forms import SalesTargetForm, BulkSalesTargetForm, CommissionPlanForm, DealCommissionPayForm
from .services import (
    get_commissions_dashboard_stats,
    get_sales_leaderboard,
    approve_deal_commission,
    pay_deal_commission,
    calculate_and_record_deal_commission
)
from apps.settings_app.decorators import require_module


@login_required
@require_module('commissions')
def commission_dashboard_view(request):
    """لوحة مؤشرات العمولات ولوحة الشرف للمبيعات"""
    is_manager = has_role(request.user, ['admin', 'sales_manager', 'accountant'])
    
    # If standard sales agent, redirect to their dedicated portal
    if not is_manager:
        return redirect('my_commissions')

    stats = get_commissions_dashboard_stats(request.user)
    leaderboard = get_sales_leaderboard()
    
    # Recent deal commissions
    recent_commissions = DealCommission.objects.select_related('invoice', 'invoice__lead', 'agent', 'manager').order_by('-created_at')[:8]
    
    # Active targets for current month
    now_date = timezone.now().date()
    active_targets = SalesTarget.objects.filter(
        start_date__lte=now_date,
        end_date__gte=now_date
    ).select_related('user').order_by('-target_amount')

    target_form = SalesTargetForm(initial={
        'start_date': now_date.replace(day=1),
        'end_date': (now_date.replace(day=28) + timezone.timedelta(days=4)).replace(day=1) - timezone.timedelta(days=1),
    })

    context = {
        'stats': stats,
        'leaderboard': leaderboard,
        'recent_commissions': recent_commissions,
        'active_targets': active_targets,
        'target_form': target_form,
        'is_manager': is_manager,
    }
    return render(request, 'commissions/dashboard.html', context)


@login_required
def deal_commission_list_view(request):
    """قائمة عمولات العقود والصفقات مع الفلاتر والاعتماد"""
    is_manager = has_role(request.user, ['admin', 'sales_manager', 'accountant'])
    
    qs = DealCommission.objects.select_related('invoice', 'invoice__lead', 'invoice__unit', 'agent', 'manager', 'plan')
    
    # If not manager, only see own commissions
    if not is_manager:
        qs = qs.filter(Q(agent=request.user) | Q(manager=request.user))

    # Filters
    status_filter = request.GET.get('status', '')
    if status_filter:
        qs = qs.filter(status=status_filter)

    agent_filter = request.GET.get('agent', '')
    if agent_filter and is_manager:
        qs = qs.filter(agent_id=agent_filter)

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(
            Q(invoice__invoice_number__icontains=search) |
            Q(invoice__lead__full_name__icontains=search) |
            Q(agent__first_name__icontains=search) |
            Q(agent__last_name__icontains=search)
        )

    # Summary calculations
    total_deal_amount = qs.aggregate(Sum('deal_amount'))['deal_amount__sum'] or Decimal('0')
    total_comm_amount = qs.aggregate(Sum('total_commission'))['total_commission__sum'] or Decimal('0')

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    agents = User.objects.filter(is_active=True).order_by('first_name') if is_manager else []

    context = {
        'commissions': page_obj,
        'page_obj': page_obj,
        'status_filter': status_filter,
        'agent_filter': agent_filter,
        'search': search,
        'agents': agents,
        'is_manager': is_manager,
        'total_deal_amount': total_deal_amount,
        'total_comm_amount': total_comm_amount,
    }
    return render(request, 'commissions/deal_commission_list.html', context)


@login_required
@require_POST
def approve_commission_view(request, pk):
    """اعتماد العمولة من قبل المدير"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية اعتماد العمولات.')
        return redirect('deal_commission_list')

    deal_commission = get_object_or_404(DealCommission, pk=pk)
    approve_deal_commission(deal_commission, request.user)
    messages.success(request, f'تم اعتماد عمولة العقد #{deal_commission.invoice.invoice_number} بنجاح.')
    return redirect(request.META.get('HTTP_REFERER', 'deal_commission_list'))


@login_required
@require_POST
def pay_commission_view(request, pk):
    """تأكيد صرف وسداد العمولة"""
    if not has_role(request.user, ['admin', 'sales_manager', 'accountant']):
        messages.error(request, 'ليس لديك صلاحية تسجيل صرف العمولات.')
        return redirect('deal_commission_list')

    deal_commission = get_object_or_404(DealCommission, pk=pk)
    form = DealCommissionPayForm(request.POST)
    if form.is_valid():
        payment_ref = form.cleaned_data['payment_reference']
        notes = form.cleaned_data.get('notes', '')
        if notes:
            deal_commission.notes = (deal_commission.notes + f"\n{notes}").strip()
        pay_deal_commission(deal_commission, payment_ref, request.user)
        messages.success(request, f'تم تأكيد صرف عمولة العقد #{deal_commission.invoice.invoice_number} برقم سند: {payment_ref}')
    else:
        messages.error(request, 'يرجى إدخال رقم إيصال أو سند الصرف.')
    return redirect(request.META.get('HTTP_REFERER', 'deal_commission_list'))


@login_required
def sales_target_list_view(request):
    """إدارة المستهدفات البيعية (Sales Targets)"""
    is_manager = has_role(request.user, ['admin', 'sales_manager'])
    if not is_manager:
        return redirect('my_commissions')

    now_date = timezone.now().date()
    month_start = now_date.replace(day=1)
    next_month = (month_start.replace(day=28) + timezone.timedelta(days=4)).replace(day=1)
    month_end = next_month - timezone.timedelta(days=1)

    targets = SalesTarget.objects.select_related('user', 'created_by').order_by('-start_date', 'user__first_name')
    
    # Calculate company aggregate progress
    active_targets = targets.filter(start_date__lte=now_date, end_date__gte=now_date)
    total_target = sum(t.target_amount for t in active_targets)
    total_achieved = sum(t.achieved_amount for t in active_targets)
    total_target_units = sum(t.target_units_count for t in active_targets)
    total_achieved_units = sum(t.achieved_units_count for t in active_targets)
    company_pct = round((Decimal(str(total_achieved)) / Decimal(str(total_target)) * Decimal('100')), 1) if total_target > 0 else Decimal('0')
    company_units_pct = round((Decimal(str(total_achieved_units)) / Decimal(str(total_target_units)) * Decimal('100')), 1) if total_target_units > 0 else Decimal('0')

    paginator = Paginator(targets, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Active sales agents for bulk assignment modal
    sales_agents = User.objects.filter(is_active=True).select_related('profile', 'profile__role').order_by('first_name', 'username')

    bulk_form = BulkSalesTargetForm(initial={
        'start_date': month_start,
        'end_date': month_end,
        'period_type': 'monthly',
        'target_units_count': 2,
        'avg_unit_price': Decimal('4000000'),
        'target_amount': Decimal('8000000'),
        'selected_users': sales_agents,
        'overwrite_existing': True,
    })

    form = SalesTargetForm(initial={
        'start_date': month_start,
        'end_date': month_end,
        'target_units_count': 2,
        'avg_unit_price': Decimal('4000000'),
        'target_amount': Decimal('8000000'),
    })

    context = {
        'targets': page_obj,
        'page_obj': page_obj,
        'form': form,
        'bulk_form': bulk_form,
        'sales_agents': sales_agents,
        'total_target': total_target,
        'total_achieved': total_achieved,
        'total_target_units': total_target_units,
        'total_achieved_units': total_achieved_units,
        'company_pct': company_pct,
        'company_units_pct': company_units_pct,
        'is_manager': is_manager,
    }
    return render(request, 'commissions/sales_target_list.html', context)


@login_required
def sales_target_create_view(request):
    """إضافة تارجت جديد لمسؤول مبيعات"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية تعيين المستهدفات.')
        return redirect('my_commissions')

    if request.method == 'POST':
        form = SalesTargetForm(request.POST)
        if form.is_valid():
            target = form.save(commit=False)
            target.created_by = request.user
            target.save()
            messages.success(request, f'تم تعيين التارجت بنجاح للموظف {target.user.get_full_name() or target.user.username}.')
            return redirect('sales_target_list')
    else:
        form = SalesTargetForm()

    return render(request, 'commissions/sales_target_form.html', {'form': form, 'title': 'تعيين مستهدف بيعي جديد'})


@login_required
def sales_target_bulk_create_view(request):
    """تعيين تارجت بيعي جماعي لكافة مسؤولي المبيعات دفعة واحدة"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية تعيين المستهدفات.')
        return redirect('my_commissions')

    now_date = timezone.now().date()
    month_start = now_date.replace(day=1)
    next_month = (month_start.replace(day=28) + timezone.timedelta(days=4)).replace(day=1)
    month_end = next_month - timezone.timedelta(days=1)

    if request.method == 'POST':
        form = BulkSalesTargetForm(request.POST)
        if form.is_valid():
            users = form.cleaned_data['selected_users']
            period_type = form.cleaned_data['period_type']
            start_date = form.cleaned_data['start_date']
            end_date = form.cleaned_data['end_date']
            target_units_count = form.cleaned_data['target_units_count']
            target_amount = form.cleaned_data['target_amount']
            overwrite_existing = form.cleaned_data['overwrite_existing']
            notes = form.cleaned_data.get('notes', '')

            created_count = 0
            updated_count = 0

            for user in users:
                existing = SalesTarget.objects.filter(
                    user=user,
                    start_date=start_date,
                    end_date=end_date
                ).first()

                if existing and overwrite_existing:
                    existing.period_type = period_type
                    existing.target_units_count = target_units_count
                    existing.target_amount = target_amount
                    if notes:
                        existing.notes = notes
                    existing.save()
                    updated_count += 1
                elif not existing:
                    SalesTarget.objects.create(
                        user=user,
                        period_type=period_type,
                        start_date=start_date,
                        end_date=end_date,
                        target_units_count=target_units_count,
                        target_amount=target_amount,
                        notes=notes,
                        created_by=request.user
                    )
                    created_count += 1

            total_affected = created_count + updated_count
            total_company_target = total_affected * target_amount
            total_company_units = total_affected * target_units_count
            messages.success(
                request,
                f'تم تعيين المستهدف بنجاح لـ {total_affected} مسؤول مبيعات '
                f'(جديد: {created_count}، تحديث: {updated_count}) '
                f'بإجمالي مستهدف {total_company_target:,.0f} ج.م ({total_company_units} وحدة/بيعة).'
            )
            return redirect('sales_target_list')
        else:
            messages.error(request, 'يرجى مراجعة البيانات وتحديد مسؤولي المبيعات.')
    else:
        sales_agents = User.objects.filter(is_active=True).order_by('first_name', 'username')
        form = BulkSalesTargetForm(initial={
            'start_date': month_start,
            'end_date': month_end,
            'period_type': 'monthly',
            'target_units_count': 2,
            'avg_unit_price': Decimal('4000000'),
            'target_amount': Decimal('8000000'),
            'selected_users': sales_agents,
            'overwrite_existing': True,
        })

    active_agents = User.objects.filter(is_active=True).select_related('profile', 'profile__role').order_by('first_name', 'username')
    context = {
        'form': form,
        'active_agents': active_agents,
        'title': 'تعيين تارجت جماعي لفريق المبيعات',
    }
    return render(request, 'commissions/sales_target_bulk.html', context)


@login_required
def sales_target_edit_view(request, pk):
    """تعديل تارجت بيعي"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية تعديل المستهدفات.')
        return redirect('my_commissions')

    target = get_object_or_404(SalesTarget, pk=pk)
    if request.method == 'POST':
        form = SalesTargetForm(request.POST, instance=target)
        if form.is_valid():
            form.save()
            messages.success(request, f'تم تحديث تارجت {target.user.get_full_name() or target.user.username} بنجاح.')
            return redirect('sales_target_list')
    else:
        form = SalesTargetForm(instance=target)

    return render(request, 'commissions/sales_target_form.html', {'form': form, 'title': f'تعديل تارجت: {target.user.get_full_name() or target.user.username}'})


@login_required
@require_POST
def sales_target_delete_view(request, pk):
    """حذف تارجت بيعي"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية حذف المستهدفات.')
        return redirect('sales_target_list')

    target = get_object_or_404(SalesTarget, pk=pk)
    target.delete()
    messages.success(request, 'تم حذف المستهدف البيعي بنجاح.')
    return redirect('sales_target_list')


@login_required
@require_module('commissions')
def my_commissions_view(request):
    """شاشة عمولاتي وتارجتي المخصصة لمسؤول المبيعات"""
    user = request.user
    now_date = timezone.now().date()

    # My current target
    current_target = SalesTarget.objects.filter(
        user=user,
        start_date__lte=now_date,
        end_date__gte=now_date
    ).first()

    # My deals commissions
    my_commissions = DealCommission.objects.filter(
        Q(agent=user) | Q(manager=user)
    ).select_related('invoice', 'invoice__lead', 'invoice__unit', 'plan').order_by('-created_at')

    # Earnings summary
    pending_earnings = my_commissions.filter(status='pending').aggregate(Sum('agent_commission_amount'))['agent_commission_amount__sum'] or Decimal('0')
    approved_earnings = my_commissions.filter(status='approved').aggregate(Sum('agent_commission_amount'))['agent_commission_amount__sum'] or Decimal('0')
    paid_earnings = my_commissions.filter(status='paid').aggregate(Sum('agent_commission_amount'))['agent_commission_amount__sum'] or Decimal('0')
    total_earnings = pending_earnings + approved_earnings + paid_earnings

    paginator = Paginator(my_commissions, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'current_target': current_target,
        'commissions': page_obj,
        'page_obj': page_obj,
        'pending_earnings': pending_earnings,
        'approved_earnings': approved_earnings,
        'paid_earnings': paid_earnings,
        'total_earnings': total_earnings,
    }
    return render(request, 'commissions/my_commissions.html', context)


@login_required
def commission_plan_list_view(request):
    """إدارة وتعديل خطط وقواعد احتساب العمولات"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية الوصول لإعدادات خطط العمولات.')
        return redirect('my_commissions')

    plans = CommissionPlan.objects.prefetch_related('tiers').order_by('-is_default', 'name')
    form = CommissionPlanForm()

    if request.method == 'POST':
        form = CommissionPlanForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'تمت إضافة خطة عمولات جديدة بنجاح.')
            return redirect('commission_plan_list')

    context = {
        'plans': plans,
        'form': form,
    }
    return render(request, 'commissions/commission_plan_list.html', context)


@login_required
@require_POST
def recalculate_all_commissions_view(request):
    """إعادة احتساب العمولات لكافة العقود النشطة"""
    if not has_role(request.user, ['admin']):
        messages.error(request, 'هذا الإجراء متاح فقط لمدير النظام.')
        return redirect('commission_dashboard')

    invoices = Invoice.objects.filter(status__in=['active', 'completed'], total_amount__gt=0)
    count = 0
    for inv in invoices:
        calculate_and_record_deal_commission(inv)
        count += 1

    messages.success(request, f'تمت إعادة احتساب وتحديث عمولات {count} عقد بنجاح.')
    return redirect('commission_dashboard')
