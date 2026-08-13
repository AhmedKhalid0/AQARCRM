"""Lead Distribution — Load-balanced auto-assignment of leads to sales agents."""
from django.contrib.auth.models import User
from django.db.models import Count, Q


def get_active_sales_agents():
    """Get active sales agents sorted by current lead count (ascending)."""
    return User.objects.filter(
        is_active=True,
        profile__role__name='sales_agent',
    ).annotate(
        active_leads_count=Count(
            'assigned_leads',
            filter=Q(assigned_leads__is_active=True),
        )
    ).order_by('active_leads_count')


def auto_assign_lead(lead):
    """
    Auto-assign a lead to the sales agent with fewest active leads.
    Load-balancing strategy: always pick the agent with the lowest count.
    Returns the assigned user or None if no agents available.
    """
    from apps.settings_app.models import SystemSettings
    settings = SystemSettings.get_settings()

    if not settings.auto_distribute_leads:
        return None

    agents = get_active_sales_agents()
    if not agents.exists():
        return None

    # Pick the agent with the fewest leads
    agent = agents.first()
    lead.assigned_to = agent
    lead.save(update_fields=['assigned_to', 'updated_at'])
    return agent


def redistribute_leads(leads_queryset):
    """
    Redistribute a batch of leads evenly across all active sales agents.
    Used for bulk import or rebalancing.
    """
    agents = list(get_active_sales_agents())
    if not agents:
        return 0

    count = 0
    for i, lead in enumerate(leads_queryset):
        agent = agents[i % len(agents)]
        lead.assigned_to = agent
        lead.save(update_fields=['assigned_to', 'updated_at'])
        count += 1

    return count
