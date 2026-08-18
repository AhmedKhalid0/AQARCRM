"""Notification signals — Auto-create notifications on key events."""
import logging
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from apps.leads.models import Lead
from apps.activities.models import Activity
from apps.pipeline.models import LeadStageHistory
from apps.payments.models import Invoice
from apps.client_requests.models import ClientRequest
from .models import Notification

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Notification)
def push_notification_to_websocket(sender, instance, created, **kwargs):
    """Push new notification to the user's WebSocket channel safely."""
    if created:
        try:
            channel_layer = get_channel_layer()
            if channel_layer:
                group_name = f"user_{instance.user.id}"
                async_to_sync(channel_layer.group_send)(
                    group_name,
                    {
                        'type': 'notification.push',
                        'notification_id': instance.id,
                        'title': instance.title,
                        'message': instance.message,
                        'url': instance.url,
                    }
                )
        except Exception as e:
            logger.warning(f"Failed to push WebSocket notification: {e}")


@receiver(post_save, sender=Lead)
def lead_assignment_notification(sender, instance, created, **kwargs):
    """Notify agent when a new lead is assigned to them."""
    if created and instance.assigned_to:
        Notification.objects.create(
            user=instance.assigned_to,
            notification_type='lead_assigned',
            title='عميل جديد',
            message=f'تم تعيين العميل {instance.full_name} لك.',
            url=f'/leads/{instance.pk}/',
        )


@receiver(pre_save, sender=Lead)
def lead_reassignment_notification(sender, instance, **kwargs):
    """Notify old + new agents when a lead is reassigned."""
    if not instance.pk:
        return  # New lead, handled by post_save
    try:
        old = Lead.objects.get(pk=instance.pk)
    except Lead.DoesNotExist:
        return
    if old.assigned_to != instance.assigned_to and instance.assigned_to:
        # Notify new agent
        Notification.objects.create(
            user=instance.assigned_to,
            notification_type='lead_reassigned',
            title='عميل محول إليك',
            message=f'تم تحويل العميل {instance.full_name} إليك.',
            url=f'/leads/{instance.pk}/',
        )
        # Notify old agent
        if old.assigned_to:
            Notification.objects.create(
                user=old.assigned_to,
                notification_type='lead_reassigned',
                title='تم نقل عميل',
                message=f'تم نقل العميل {instance.full_name} إلى مسؤول مبيعات آخر.',
                url=f'/leads/{instance.pk}/',
            )


@receiver(post_save, sender=LeadStageHistory)
def stage_change_notification(sender, instance, created, **kwargs):
    """Notify the lead's assigned agent when their lead moves stages."""
    if not created:
        return
    lead = instance.lead
    if lead.assigned_to and instance.changed_by != lead.assigned_to:
        Notification.objects.create(
            user=lead.assigned_to,
            notification_type='stage_changed',
            title='تغيير مرحلة',
            message=f'تم نقل العميل {lead.full_name} إلى مرحلة "{instance.to_stage.name_ar}".',
            url=f'/leads/{lead.pk}/',
        )


@receiver(post_save, sender=Activity)
def activity_assignment_notification(sender, instance, created, **kwargs):
    """Notify agent when assigned a new activity."""
    if created and instance.assigned_to and instance.created_by != instance.assigned_to:
        Notification.objects.create(
            user=instance.assigned_to,
            notification_type='activity_assigned',
            title='مهمة جديدة',
            message=f'تم تكليفك بمهمة: {instance.title}',
            url='/activities/',
        )


@receiver(post_save, sender=Invoice)
def invoice_creation_notification(sender, instance, created, **kwargs):
    """Notify assigned agent when a new contract / invoice is created."""
    if created and instance.lead and instance.lead.assigned_to and instance.created_by != instance.lead.assigned_to:
        Notification.objects.create(
            user=instance.lead.assigned_to,
            notification_type='system',
            title='عقد جديد',
            message=f'تم إنشاء عقد رقم {instance.invoice_number} للعميل {instance.lead.full_name}.',
            url=f'/contracts/{instance.pk}/',
        )


@receiver(post_save, sender=ClientRequest)
def client_request_notification(sender, instance, created, **kwargs):
    """Notify assigned agent when a new client request is created."""
    if created and instance.lead and instance.lead.assigned_to and instance.created_by != instance.lead.assigned_to:
        Notification.objects.create(
            user=instance.lead.assigned_to,
            notification_type='system',
            title='طلب وحدة جديد',
            message=f'تم تسجيل طلب وحدة جديد للعميل {instance.lead.full_name}.',
            url=f'/requests/{instance.pk}/',
        )
