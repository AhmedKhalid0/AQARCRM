"""
Commissions Celery Tasks — Sales targets and monthly evaluations.
"""
import logging
from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task
def evaluate_monthly_sales_targets_task():
    """تقييم المستهدفات البيعية الشهرية لجميع مسؤولي المبيعات."""
    from apps.commissions.models import SalesTarget
    today = timezone.now().date()
    current_month = today.month
    current_year = today.year

    targets = SalesTarget.objects.filter(
        month=current_month,
        year=current_year
    ).select_related('agent', 'agent__user')

    evaluated = 0
    for target in targets:
        # recalculate target progress
        if hasattr(target, 'calculate_progress'):
            target.calculate_progress()
            evaluated += 1

    logger.info(f"Evaluated {evaluated} sales targets for {current_year}/{current_month}")
    return {"status": "success", "evaluated_targets": evaluated}
