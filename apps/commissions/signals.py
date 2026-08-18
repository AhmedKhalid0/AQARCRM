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

        # 2. Broker Commission (if lead referred by a broker)
        if hasattr(instance.lead, 'broker') and instance.lead.broker:
            try:
                from apps.brokers.models import BrokerCommission
                broker = instance.lead.broker
                policy = broker.get_effective_policy()

                is_eligible = True
                if policy == 'first_deal_only':
                    # Check if this lead already had an earlier active/completed deal
                    prior_invoices = Invoice.objects.filter(
                        lead=instance.lead,
                        status__in=['active', 'completed']
                    ).exclude(pk=instance.pk)

                    if instance.created_at:
                        prior_invoices = prior_invoices.filter(created_at__lt=instance.created_at)
                    elif instance.pk:
                        prior_invoices = prior_invoices.filter(pk__lt=instance.pk)

                    if prior_invoices.exists():
                        is_eligible = False

                if is_eligible:
                    rate = broker.default_commission_rate or Decimal('2.50')
                    deal_amt = Decimal(str(instance.total_amount))
                    comm_amt = (deal_amt * rate) / Decimal('100')
                    
                    BrokerCommission.objects.update_or_create(
                        broker=broker,
                        invoice=instance,
                        defaults={
                            'deal_amount': deal_amt,
                            'commission_rate': rate,
                            'commission_amount': round(comm_amt, 0),
                            'status': 'pending',
                        }
                    )
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"Failed to calculate broker commission for invoice {instance.id}: {e}")

