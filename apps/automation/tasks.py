import logging
from celery import shared_task
from apps.automation.services.engine import AutomationEngine

logger = logging.getLogger(__name__)


@shared_task(name='apps.automation.tasks.run_scheduled_automations_task')
def run_scheduled_automations_task():
    """مهمة مجدولة لفحص الأقساط المستحقة، المتأخرات، والتقارير الدورية"""
    try:
        results = AutomationEngine.run_scheduled_rules()
        logger.info(f"[Automation Task] Scheduled rules executed successfully: {results}")
        return results
    except Exception as e:
        logger.exception(f"[Automation Task] Error executing scheduled rules: {e}")
        return {'status': 'error', 'message': str(e)}
