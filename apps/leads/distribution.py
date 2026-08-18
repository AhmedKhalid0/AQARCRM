"""
Lead Distribution Engine (محرك التوزيع الآلي للعملاء)
Supports 4 strategies configurable from system settings:
1. Workload Balancing ('workload'): Pick agent with fewest active leads.
2. Round-Robin ('round_robin'): Pick agents in sequential rotation.
3. Project-Based ('project_match'): Match preferred project, fallback to workload.
4. Score-Based ('score_tier'): Ready leads to top performers, fallback to workload.

Respects:
- Active status and role ('sales_agent')
- Daily capacity limit (max_daily_leads_per_agent)
- Excel import setting (auto_distribute_on_import)
"""
from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.utils import timezone
from apps.settings_app.models import SystemSettings


def get_active_sales_agents():
    """Get active sales agents queryset."""
    return User.objects.filter(
        is_active=True,
        profile__role__name='sales_agent',
    )


def get_eligible_agents():
    """Get sales agents who have not exceeded their daily capacity cap."""
    settings = SystemSettings.get_settings()
    agents = get_active_sales_agents()
    
    if not agents.exists():
        return agents

    # Check daily cap
    if settings.max_daily_leads_per_agent > 0:
        today = timezone.now().date()
        agents_with_today_count = agents.annotate(
            today_leads=Count(
                'assigned_leads',
                filter=Q(assigned_leads__created_at__date=today)
            )
        )
        eligible = agents_with_today_count.filter(today_leads__lt=settings.max_daily_leads_per_agent)
        if eligible.exists():
            return eligible
        # If all reached cap, fallback to all active agents to avoid losing leads

    return agents


def _pick_by_workload(agents):
    """Pick agent with fewest active leads."""
    return agents.annotate(
        active_leads_count=Count(
            'assigned_leads',
            filter=Q(assigned_leads__is_active=True),
        )
    ).order_by('active_leads_count', 'id').first()


def _pick_by_round_robin(agents, settings):
    """Pick next agent in sequential rotation."""
    agents_list = list(agents.order_by('id'))
    if not agents_list:
        return None

    last_agent_id = settings.last_assigned_agent_id
    if not last_agent_id:
        picked = agents_list[0]
    else:
        try:
            current_index = [a.id for a in agents_list].index(last_agent_id)
            next_index = (current_index + 1) % len(agents_list)
            picked = agents_list[next_index]
        except ValueError:
            picked = agents_list[0]

    settings.last_assigned_agent = picked
    settings.save(update_fields=['last_assigned_agent'])
    return picked


def _pick_by_project_match(agents, lead):
    """Pick specialist for the preferred project, fallback to workload."""
    if lead and lead.preferred_project_id:
        project_agents = agents.filter(
            assigned_leads__preferred_project_id=lead.preferred_project_id
        ).distinct()
        if project_agents.exists():
            return _pick_by_workload(project_agents)

    return _pick_by_workload(agents)


def _pick_by_score_tier(agents, lead):
    """Route ready leads to top performing closers, fallback to workload."""
    if lead and (lead.score_tier == 'ready' or lead.score >= 70):
        top_agents = agents.annotate(
            won_deals_count=Count(
                'assigned_leads',
                filter=Q(assigned_leads__current_stage__is_won=True)
            )
        ).order_by('-won_deals_count', 'id')
        if top_agents.exists():
            return top_agents.first()

    return _pick_by_workload(agents)


def auto_assign_lead(lead, force=False, is_import=False):
    """
    Auto-assign a lead to a sales agent according to configured system settings strategy.
    Returns assigned User or None.
    """
    if not lead:
        return None

    settings = SystemSettings.get_settings()

    if not force and not settings.auto_distribute_leads:
        return None

    if is_import and not settings.auto_distribute_on_import and not force:
        return None

    agents = get_eligible_agents()
    if not agents.exists():
        return None

    strategy = settings.distribution_strategy or 'workload'

    if strategy == 'round_robin':
        agent = _pick_by_round_robin(agents, settings)
    elif strategy == 'project_match':
        agent = _pick_by_project_match(agents, lead)
    elif strategy == 'score_tier':
        agent = _pick_by_score_tier(agents, lead)
    else:  # 'workload' default
        agent = _pick_by_workload(agents)

    if agent:
        lead.assigned_to = agent
        lead.save(update_fields=['assigned_to', 'updated_at'])
        
        # Trigger audit log
        from apps.leads.models import LeadAuditLog
        import json
        LeadAuditLog.objects.create(
            lead=lead,
            user=None,
            action='توزيع آلي للعميل',
            changes=json.dumps([f"تم إسناد العميل آلياً للبائع: {agent.get_full_name()} ({settings.get_distribution_strategy_display()})"], ensure_ascii=False)
        )

    return agent


def redistribute_leads(leads_queryset):
    """Redistribute a queryset of leads according to current system strategy."""
    count = 0
    for lead in leads_queryset:
        assigned = auto_assign_lead(lead, force=True)
        if assigned:
            count += 1
    return count


def distribute_unassigned_leads():
    """Distribute all active unassigned leads in the database."""
    from apps.leads.models import Lead
    unassigned = Lead.objects.filter(is_active=True, assigned_to__isnull=True)
    return redistribute_leads(unassigned)
