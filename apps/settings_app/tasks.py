"""Celery Scheduled Tasks for Settings & SaaS Operations."""
import logging
from celery import shared_task
from django.utils import timezone

from apps.ai_assistant.services.quota_service import AIQuotaService

logger = logging.getLogger(__name__)


@shared_task(name='apps.settings_app.tasks.reset_monthly_ai_token_quota_task')
def reset_monthly_ai_token_quota_task():
    """
    Periodic task executed on the 1st day of every month at 00:01 AM.
    Resets the monthly consumed AI tokens counter to 0 for the company.
    """
    logger.info("Executing monthly AI token quota reset task...")
    try:
        success = AIQuotaService.reset_monthly_quota()
        logger.info(f"Monthly AI token quota reset completed. Result: {success}")
        return {"status": "success", "reset_date": str(timezone.now().date())}
    except Exception as e:
        logger.error(f"Error resetting monthly AI token quota: {e}")
        return {"status": "error", "error": str(e)}
