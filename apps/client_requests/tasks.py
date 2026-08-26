"""
Client Requests Celery Tasks — Unit matching engine.
"""
import logging
from celery import shared_task
from django.db.models import Q

logger = logging.getLogger(__name__)


@shared_task
def match_client_requests_with_units_task(unit_id=None):
    """
    محرك مطابقة طلبات العملاء المعلقة مع الوحدات المتاحة الجديدة.
    """
    from apps.settings_app.models import SystemSettings
    from apps.client_requests.models import ClientRequest
    from apps.projects.models import Unit
    from apps.notifications.services import create_notification

    settings = SystemSettings.get_settings()
    if not settings.auto_match_client_requests_enabled:
        logger.info("Auto match client requests is disabled.")
        return {"status": "disabled", "matches_found": 0}

    open_requests = ClientRequest.objects.filter(
        status__name__in=['pending', 'open', 'قيد الانتظار', 'جديد']
    ).select_related('lead', 'assigned_to', 'preferred_project', 'preferred_unit_type')

    matches_found = 0
    notified_agents = set()

    for req in open_requests:
        unit_filters = Q(is_active=True, status__name__in=['Available', 'متاح'])
        if req.preferred_project:
            unit_filters &= Q(project=req.preferred_project)
        if req.preferred_unit_type:
            unit_filters &= Q(unit_type=req.preferred_unit_type)
        if req.budget_max:
            unit_filters &= Q(price__lte=req.budget_max)

        matching_unit = Unit.objects.filter(unit_filters).first()
        if matching_unit and req.assigned_to:
            if req.assigned_to_id not in notified_agents:
                create_notification(
                    user=req.assigned_to,
                    title="فرصة بيعية: توفر وحدة مطابقة لطلب عميل",
                    message=f"تتوفر وحدة جديدة ({matching_unit.unit_number} - {matching_unit.project.name}) تطابق طلب العميل ({req.lead.full_name}).",
                    notification_type="success",
                    link_url=f"/projects/units/{matching_unit.pk}/"
                )
                notified_agents.add(req.assigned_to_id)
            matches_found += 1

    logger.info(f"Client requests matching finished: {matches_found} matches found.")
    return {"status": "success", "matches_found": matches_found}
