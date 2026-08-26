from decimal import Decimal
from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.payments.models import Invoice
from .services import calculate_and_record_deal_commission


@receiver(post_save, sender=Invoice)
def auto_calculate_invoice_commission(sender, instance, created, **kwargs):
    """إطلاق احتساب العمولة تلقائياً عند حفظ أو تفعيل عقد الفاتورة"""
    if instance.status in ['active', 'completed'] and instance.total_amount > 0:
        # 1. Internal Deal Commission
        try:
            calculate_and_record_deal_commission(instance)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"Failed to calculate deal commission for invoice {instance.id}: {e}")

        # 2. Broker Split Commission (if lead referred by a broker)
        if hasattr(instance.lead, 'broker') and instance.lead.broker:
            try:
                from apps.brokers.services import calculate_and_record_broker_commission
                calculate_and_record_broker_commission(instance)
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"Failed to calculate broker split commission for invoice {instance.id}: {e}")

