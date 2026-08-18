from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum, Count, Q
from django.contrib.auth.models import User

from .models import CommissionPlan, CommissionTier, SalesTarget, DealCommission


def calculate_and_record_deal_commission(invoice, plan=None):
    """احتساب وإنشاء سجل العمولة تلقائياً لعقد بيع محدد"""
    # 1. Determine Agent
    agent = getattr(invoice.lead, 'assigned_to', None) or invoice.created_by
    if not agent:
        return None

    # 2. Determine Manager (if applicable via profile/team)
    manager = None
    if hasattr(agent, 'profile'):
        manager = getattr(agent.profile, 'manager', None)
        if not manager and getattr(agent.profile, 'team', None):
            manager = getattr(agent.profile.team, 'leader', None)

    # 3. Determine Plan
    if not plan:
        plan = CommissionPlan.get_default_plan()

    deal_amount = Decimal(str(invoice.total_amount))
    agent_rate = Decimal('0.00')
    agent_amount = Decimal('0')
    manager_rate = Decimal('0.00')
    manager_amount = Decimal('0')

    # 4. Calculation based on plan type
    if plan.calculation_type == 'fixed':
        agent_amount = plan.fixed_amount
        agent_rate = Decimal('0.00')
    elif plan.calculation_type == 'tiered':
        # Check agent target achievement
        now_date = timezone.now().date()
        target = SalesTarget.objects.filter(
            user=agent,
            start_date__lte=now_date,
            end_date__gte=now_date
        ).first()

        achieved_pct = target.achievement_percentage if target else Decimal('0.0')
        tier = CommissionTier.objects.filter(
            plan=plan,
            min_achievement_percent__lte=achieved_pct,
            max_achievement_percent__gte=achieved_pct
        ).first()

        agent_rate = tier.commission_rate if tier else plan.default_rate
        agent_amount = (deal_amount * agent_rate) / Decimal('100')
    else:
        # Standard Percentage
        agent_rate = plan.default_rate
        agent_amount = (deal_amount * agent_rate) / Decimal('100')

    # 5. Manager Override Commission
    if manager and manager != agent and plan.manager_override_rate > 0:
        manager_rate = plan.manager_override_rate
        manager_amount = (deal_amount * manager_rate) / Decimal('100')

    total_commission = agent_amount + manager_amount

    # 6. Save or update DealCommission
    deal_comm, _ = DealCommission.objects.update_or_create(
        invoice=invoice,
        defaults={
            'agent': agent,
            'manager': manager,
            'plan': plan,
            'deal_amount': deal_amount,
            'agent_commission_rate': agent_rate,
            'agent_commission_amount': round(agent_amount, 0),
            'manager_commission_rate': manager_rate,
            'manager_commission_amount': round(manager_amount, 0),
            'total_commission': round(total_commission, 0),
            'status': 'pending',
        }
    )
    return deal_comm


def get_commissions_dashboard_stats(user=None):
    """إحصائيات لوحة مؤشرات العمولات"""
    qs = DealCommission.objects.all()
    if user and hasattr(user, 'profile') and not (user.profile.is_admin or user.profile.is_manager):
        qs = qs.filter(Q(agent=user) | Q(manager=user))

    pending_sum = qs.filter(status='pending').aggregate(Sum('total_commission'))['total_commission__sum'] or Decimal('0')
    approved_sum = qs.filter(status='approved').aggregate(Sum('total_commission'))['total_commission__sum'] or Decimal('0')
    paid_sum = qs.filter(status='paid').aggregate(Sum('total_commission'))['total_commission__sum'] or Decimal('0')
    total_deals = qs.count()

    return {
        'pending_amount': pending_sum,
        'approved_amount': approved_sum,
        'paid_amount': paid_sum,
        'total_deals_count': total_deals,
    }


def get_sales_leaderboard(start_date=None, end_date=None):
    """لوحة الشرف وتصنيف أفضل مسؤولي المبيعات"""
    from apps.payments.models import Invoice

    now_date = timezone.now().date()
    if not start_date:
        start_date = now_date.replace(day=1)
    if not end_date:
        import calendar
        _, last_day = calendar.monthrange(start_date.year, start_date.month)
        end_date = start_date.replace(day=last_day)

    # Get active sales agents
    agents = User.objects.filter(is_active=True).exclude(username='AnonymousUser')

    leaderboard = []
    for agent in agents:
        invoices = Invoice.objects.filter(
            lead__assigned_to=agent,
            status__in=['active', 'completed'],
            created_at__date__gte=start_date,
            created_at__date__lte=end_date
        )
        total_sales = invoices.aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0')
        deals_count = invoices.count()

        # Target in this period
        target = SalesTarget.objects.filter(
            user=agent,
            start_date__lte=end_date,
            end_date__gte=start_date
        ).first()

        target_amount = target.target_amount if target else Decimal('0')
        achievement_pct = round((total_sales / target_amount * Decimal('100')), 1) if target_amount > 0 else Decimal('0')

        # Total earned commissions in this period
        commissions_qs = DealCommission.objects.filter(
            agent=agent,
            created_at__date__gte=start_date,
            created_at__date__lte=end_date,
            status__in=['approved', 'paid']
        )
        earned_commissions = commissions_qs.aggregate(Sum('agent_commission_amount'))['agent_commission_amount__sum'] or Decimal('0')

        leaderboard.append({
            'agent': agent,
            'total_sales': total_sales,
            'deals_count': deals_count,
            'target_amount': target_amount,
            'achievement_pct': achievement_pct,
            'earned_commissions': earned_commissions,
        })

    # Sort descending by total sales, then deals count
    leaderboard.sort(key=lambda x: (x['total_sales'], x['deals_count']), reverse=True)

    for i, item in enumerate(leaderboard, 1):
        item['rank'] = i

    return leaderboard


def approve_deal_commission(deal_commission, approver_user):
    """اعتماد العمولة وجعلها جاهزة للصرف"""
    deal_commission.status = 'approved'
    deal_commission.approved_by = approver_user
    deal_commission.approved_at = timezone.now()
    deal_commission.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])
    return deal_commission


def pay_deal_commission(deal_commission, payment_ref, user):
    """تأكيد صرف وسداد العمولة"""
    deal_commission.status = 'paid'
    deal_commission.paid_by = user
    deal_commission.paid_at = timezone.now()
    deal_commission.payment_reference = payment_ref
    deal_commission.save(update_fields=['status', 'paid_by', 'paid_at', 'payment_reference', 'updated_at'])
    return deal_commission
