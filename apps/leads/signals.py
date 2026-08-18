"""Lead Signals — Automatic scoring updates on events."""
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Lead
from apps.activities.models import Activity
from apps.pipeline.models import LeadStageHistory
from apps.client_requests.models import ClientRequest
from .scoring import calculate_lead_score


@receiver(post_save, sender=Activity)
def auto_score_on_activity(sender, instance, **kwargs):
    """Recalculate lead score when an activity is created or updated."""
    if instance.lead_id:
        calculate_lead_score(instance.lead)


@receiver(post_save, sender=LeadStageHistory)
def auto_score_on_stage_change(sender, instance, **kwargs):
    """Recalculate lead score when lead stage moves."""
    if instance.lead_id:
        calculate_lead_score(instance.lead)


@receiver(post_save, sender=ClientRequest)
def auto_score_on_client_request(sender, instance, **kwargs):
    """Recalculate lead score when a request is registered or modified."""
    if instance.lead_id:
        calculate_lead_score(instance.lead)


@receiver(post_save, sender=Lead)
def auto_score_on_lead_create(sender, instance, created, **kwargs):
    """Score lead upon creation if not scored yet."""
    if created and instance.last_scored_at is None:
        calculate_lead_score(instance)
