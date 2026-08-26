"""Lead services — Business logic shared between web views and API."""
from decimal import Decimal
from django.db.models import Q, Case, When, IntegerField, Value
from apps.projects.models import Unit


def get_unit_suggestions(lead, limit=5):
    """
    Get unit suggestions based on lead budget, preferences, monthly income,
    and interests. Results are scored and ranked by AI Smart Match quality.
    """
    if not lead:
        return []

    try:
        from apps.ai_assistant.services.recommendation_engine import recommend_units_for_lead
        ai_recs = recommend_units_for_lead(lead, limit=limit * 2)
        if ai_recs:
            units = []
            for r in ai_recs:
                u = r['unit']
                if lead.budget_max and u.price and u.price > lead.budget_max:
                    continue
                if lead.budget_min and u.price and u.price < lead.budget_min:
                    continue
                u.ai_score = r['score']
                u.ai_reasons = r['reasons']
                units.append(u)
                if len(units) >= limit:
                    break
            if units:
                return units
    except Exception:
        pass

    units = Unit.objects.filter(
        is_active=True,
        status__name__in=['Available', 'متاح'],
    ).select_related('project', 'unit_type', 'status')

    filters = Q()

    # Budget range filter
    if lead.budget_max:
        filters &= Q(price__lte=lead.budget_max * Decimal('1.15'))
    if lead.budget_min:
        filters &= Q(price__gte=lead.budget_min * Decimal('0.80'))

    if filters:
        units = units.filter(filters)

    # Scoring: annotate with match quality
    score_whens = []

    # +3 points: Preferred project match
    if lead.preferred_project_id:
        score_whens.append(When(project_id=lead.preferred_project_id, then=Value(3)))

    # +2 points: Unit type match
    if lead.preferred_unit_type_id:
        score_whens.append(When(unit_type_id=lead.preferred_unit_type_id, then=Value(2)))

    # +1 point: Bedrooms match
    if lead.preferred_bedrooms:
        score_whens.append(When(bedrooms=lead.preferred_bedrooms, then=Value(1)))

    if score_whens:
        units = units.annotate(
            match_score=Case(
                *score_whens,
                default=Value(0),
                output_field=IntegerField(),
            )
        ).order_by('-match_score', 'price')
    else:
        units = units.order_by('price')

    # Area range post-filter (soft filter — don't exclude, just prefer)
    result = list(units[:limit * 3])  # Fetch more, then re-rank

    if lead.preferred_area_min or lead.preferred_area_max:
        def area_bonus(u):
            bonus = 0
            if lead.preferred_area_min and u.area and u.area >= lead.preferred_area_min:
                bonus += 1
            if lead.preferred_area_max and u.area and u.area <= lead.preferred_area_max:
                bonus += 1
            return bonus

        result.sort(key=lambda u: (-(getattr(u, 'match_score', 0) + area_bonus(u)), u.price))

    return result[:limit]


def get_affordable_installments(lead, unit):
    """
    Given a lead's monthly_income, find payment plans where
    the monthly installment is ≤ 40% of income (affordability rule).
    Returns list of dicts with plan details + monthly installment.
    """
    if not lead.monthly_income or not unit:
        return []

    from apps.payments.models import PaymentPlanTemplate
    max_monthly = int(lead.monthly_income * Decimal('0.4'))  # 40% affordability threshold

    plans = PaymentPlanTemplate.objects.filter(
        is_active=True,
        project_id=unit.project_id,
    )

    affordable = []
    for plan in plans:
        # Calculate down payment
        if plan.down_payment_type == 'percentage':
            down = int(unit.price * plan.down_payment_value / 100)
        else:
            down = int(plan.down_payment_value)

        remaining = int(unit.price) - down
        monthly = int(remaining / plan.num_installments) if plan.num_installments else remaining

        affordable.append({
            'plan': plan,
            'down_payment': down,
            'monthly_installment': monthly,
            'total_months': plan.num_installments * plan.installment_interval_months,
            'is_affordable': monthly <= max_monthly,
            'max_monthly': max_monthly,
        })

    # Sort affordable first, then by monthly installment
    affordable.sort(key=lambda x: (not x['is_affordable'], x['monthly_installment']))
    return affordable


def get_stale_leads_queryset(base_qs, days=None):
    """
    Filter leads in open pipeline stages that have had no activities
    or whose latest activity/creation was more than `days` ago.
    """
    from datetime import timedelta
    from django.utils import timezone
    from django.db.models import Max, Q
    from apps.settings_app.models import SystemSettings

    if days is None:
        settings = SystemSettings.get_settings()
        days = settings.stale_lead_days or 5

    now = timezone.now()
    cutoff_date = now - timedelta(days=days)

    # Only open stages (not won and not lost)
    open_leads = base_qs.filter(
        is_active=True,
        current_stage__is_won=False,
        current_stage__is_lost=False,
    ).annotate(
        last_activity_date=Max('activities__scheduled_at')
    )

    stale_leads = open_leads.filter(
        Q(last_activity_date__lt=cutoff_date) |
        (Q(last_activity_date__isnull=True) & Q(created_at__lt=cutoff_date))
    ).order_by('last_activity_date', 'created_at')

    return stale_leads
