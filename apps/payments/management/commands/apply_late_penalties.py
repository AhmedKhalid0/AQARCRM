"""
Management command: apply_late_penalties
يفحص الأقساط المتأخرة ويطبق غرامات التأخير تلقائياً.
يُشغّل يومياً عبر cron job أو يدوياً.
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import models as db_models
from decimal import Decimal

from apps.payments.models import (
    Installment, LatePenalty, Invoice,
)


class Command(BaseCommand):
    help = 'تطبيق غرامات التأخير على الأقساط المتأخرة'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run', action='store_true',
            help='عرض الغرامات بدون تطبيقها فعلياً',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        today = timezone.now().date()

        # Find all overdue installments that belong to active invoices
        overdue_installments = Installment.objects.filter(
            status__in=['pending', 'partial'],
            due_date__lt=today,
            invoice__status='active',
        ).select_related('invoice', 'invoice__payment_plan')

        applied_count = 0
        skipped_count = 0

        for inst in overdue_installments:
            plan = inst.invoice.payment_plan
            if not plan or plan.late_penalty_value <= 0:
                skipped_count += 1
                continue

            days_late = (today - inst.due_date).days
            grace = plan.late_penalty_grace_days

            if days_late <= grace:
                skipped_count += 1
                continue

            # Calculate penalty amount
            if plan.late_penalty_type == 'percentage':
                single_penalty = int(inst.amount * plan.late_penalty_value / Decimal('100'))
            else:
                single_penalty = int(plan.late_penalty_value)

            # Determine how many penalties to apply
            effective_late_days = days_late - grace
            if plan.late_penalty_interval == 'monthly':
                # One penalty per 30-day period after grace
                expected_count = max(1, effective_late_days // 30)
            else:
                # 'once' — only one penalty ever
                expected_count = 1

            # How many already applied (non-waived)?
            existing_count = inst.penalties.filter(is_waived=False).count()

            if existing_count >= expected_count:
                skipped_count += 1
                continue

            # Apply new penalties
            new_penalties = expected_count - existing_count
            for _ in range(new_penalties):
                reason = f'Late {days_late} days on {inst.label}'

                if dry_run:
                    self.stdout.write(
                        f'  [DRY] {inst.invoice.invoice_number} / {inst.label}: '
                        f'Penalty {single_penalty} ({reason})'
                    )
                else:
                    LatePenalty.objects.create(
                        installment=inst,
                        amount=single_penalty,
                        reason=reason,
                        applied_date=today,
                    )
                applied_count += 1

            if not dry_run:
                # Update installment penalty_amount
                total_penalty = inst.penalties.filter(
                    is_waived=False
                ).aggregate(
                    total=db_models.Sum('amount')
                )['total'] or 0
                inst.penalty_amount = total_penalty
                inst.save(update_fields=['penalty_amount', 'updated_at'])

                # Update installment status to overdue
                if inst.status != 'overdue':
                    inst.status = 'overdue'
                    inst.save(update_fields=['status', 'updated_at'])

                # Update invoice penalty_total
                invoice = inst.invoice
                invoice_total_penalties = LatePenalty.objects.filter(
                    installment__invoice=invoice,
                    is_waived=False,
                ).aggregate(
                    total=db_models.Sum('amount')
                )['total'] or 0
                invoice.penalty_total = invoice_total_penalties
                invoice.save(update_fields=['penalty_total', 'updated_at'])

        prefix = '[DRY RUN] ' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(
            f'{prefix}Applied {applied_count} penalties. Skipped {skipped_count} installments.'
        ))
