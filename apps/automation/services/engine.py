import logging
from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum, Count
from apps.automation.models import AutomationRule, AutomationLog
from apps.automation.services.template_renderer import TemplateRenderer
from apps.automation.services.dispatcher import NotificationDispatcher

logger = logging.getLogger(__name__)


class AutomationEngine:
    """محرك تقييم وتنفيذ قواعد الأتمتة وسير العمل"""

    @classmethod
    def evaluate_conditions(cls, rule: AutomationRule, target_obj, context_data: dict) -> bool:
        """
        التحقق من مطابقة جميع الشروط المعرفة في القاعدة (AND Logic)
        Conditions schema: [{"field": "lead_source", "operator": "eq", "value": "facebook"}]
        """
        if not rule.conditions:
            return True

        for cond in rule.conditions:
            field = cond.get('field')
            operator = cond.get('operator', 'eq')
            expected_val = cond.get('value')

            if not field:
                continue

            # Extract actual value from context or target_obj
            actual_val = context_data.get(field)
            if actual_val is None and target_obj:
                actual_val = getattr(target_obj, field, None)

            # Compare based on operator
            if not cls._compare_values(actual_val, operator, expected_val):
                return False

        return True

    @classmethod
    def _compare_values(cls, actual, operator: str, expected) -> bool:
        """يقارن القيم الفعلية بالمتوقعة بناءً على المعامل الرياضي/المنطقي"""
        if actual is None:
            return operator == 'is_null'

        try:
            # String comparisons
            if operator == 'eq':
                return str(actual).strip().lower() == str(expected).strip().lower()
            elif operator == 'neq':
                return str(actual).strip().lower() != str(expected).strip().lower()
            elif operator == 'contains':
                return str(expected).strip().lower() in str(actual).strip().lower()

            # Numeric comparisons
            actual_num = Decimal(str(actual).replace(',', ''))
            expected_num = Decimal(str(expected).replace(',', ''))

            if operator == 'gt':
                return actual_num > expected_num
            elif operator == 'gte':
                return actual_num >= expected_num
            elif operator == 'lt':
                return actual_num < expected_num
            elif operator == 'lte':
                return actual_num <= expected_num
        except Exception:
            return str(actual) == str(expected)

        return True

    @classmethod
    def trigger_event(cls, trigger_event: str, target_obj, extra_context: dict = None) -> list:
        """
        تشغيل وفحص القواعد المرتبطة بحدث فوري لحظي (Event-Driven Trigger)
        """
        active_rules = AutomationRule.objects.filter(
            is_active=True,
            trigger_type=trigger_event
        )
        if not active_rules.exists():
            return []

        # Build context
        context_data = TemplateRenderer.extract_context_from_object(target_obj)
        if extra_context:
            context_data.update(extra_context)

        execution_results = []
        for rule in active_rules:
            try:
                # 1. Evaluate conditions
                if not cls.evaluate_conditions(rule, target_obj, context_data):
                    continue

                # 2. Dispatch notifications
                res = NotificationDispatcher.dispatch(rule, context_data, target_obj)
                execution_results.append(res)
            except Exception as e:
                logger.exception(f"[AutomationEngine] Error executing rule {rule.id} for event {trigger_event}: {e}")

        return execution_results

    @classmethod
    def run_scheduled_rules(cls) -> dict:
        """
        فحص وتشغيل القواعد المجدولة والنسبية (تُشغّل دورياً عبر Celery أو Cron)
        """
        today = timezone.now().date()
        summary = {
            'due_installments_rules': 0,
            'overdue_installments_rules': 0,
            'periodic_reports': 0,
            'threshold_alerts': 0,
            'total_notifications_dispatched': 0,
        }

        # ─── 1. Relative Installment Due Reminders ───
        due_rules = AutomationRule.objects.filter(is_active=True, trigger_type='installment_due_relative')
        for rule in due_rules:
            summary['due_installments_rules'] += 1
            target_date = today + timedelta(days=rule.relative_days)
            try:
                from apps.payments.models import Installment
                installments = Installment.objects.filter(
                    status__in=['pending', 'partial'],
                    due_date=target_date
                ).select_related('invoice__lead', 'invoice__unit__project')

                for inst in installments:
                    # Prevent duplicate alert for the same installment & day
                    target_identifier = f"inst_{inst.id}_due_{target_date.strftime('%Y%m%d')}"
                    if AutomationLog.objects.filter(rule=rule, target_object_id=str(inst.id), trigger_event=rule.trigger_type, created_at__date=today).exists():
                        continue

                    ctx = TemplateRenderer.extract_context_from_object(inst)
                    if cls.evaluate_conditions(rule, inst, ctx):
                        NotificationDispatcher.dispatch(rule, ctx, inst)
                        summary['total_notifications_dispatched'] += 1
            except Exception as e:
                logger.exception(f"[AutomationEngine] Error in due installments for rule {rule.id}: {e}")

        # ─── 2. Relative Installment Overdue Alerts ───
        overdue_rules = AutomationRule.objects.filter(is_active=True, trigger_type='installment_overdue_relative')
        for rule in overdue_rules:
            summary['overdue_installments_rules'] += 1
            target_date = today - timedelta(days=rule.relative_days)
            try:
                from apps.payments.models import Installment
                installments = Installment.objects.filter(
                    status__in=['pending', 'partial'],
                    due_date=target_date
                ).select_related('invoice__lead', 'invoice__unit__project')

                for inst in installments:
                    if AutomationLog.objects.filter(rule=rule, target_object_id=str(inst.id), trigger_event=rule.trigger_type, created_at__date=today).exists():
                        continue

                    ctx = TemplateRenderer.extract_context_from_object(inst)
                    if cls.evaluate_conditions(rule, inst, ctx):
                        NotificationDispatcher.dispatch(rule, ctx, inst)
                        summary['total_notifications_dispatched'] += 1
            except Exception as e:
                logger.exception(f"[AutomationEngine] Error in overdue installments for rule {rule.id}: {e}")

        # ─── 3. Periodic Reports (Daily / Weekly / Monthly) ───
        periodic_rules = AutomationRule.objects.filter(is_active=True, trigger_type='periodic_report')
        for rule in periodic_rules:
            # Check interval timing
            if rule.periodic_interval == 'weekly' and today.weekday() != 6:  # Sunday in Egypt
                continue
            if rule.periodic_interval == 'monthly' and today.day != 1:
                continue

            # Prevent duplicate run on same day
            if AutomationLog.objects.filter(rule=rule, created_at__date=today).exists():
                continue

            summary['periodic_reports'] += 1
            ctx = cls._generate_periodic_financial_context()
            if cls.evaluate_conditions(rule, None, ctx):
                NotificationDispatcher.dispatch(rule, ctx, None)
                summary['total_notifications_dispatched'] += 1

        # ─── 4. Financial Threshold Alerts ───
        threshold_rules = AutomationRule.objects.filter(is_active=True, trigger_type='financial_threshold', threshold_amount__isnull=False)
        if threshold_rules.exists():
            ctx = cls._generate_periodic_financial_context()
            monthly_col_amount = ctx.get('raw_monthly_collections', Decimal('0.00'))

            for rule in threshold_rules:
                if monthly_col_amount >= rule.threshold_amount:
                    # Trigger once per month when crossed
                    if AutomationLog.objects.filter(rule=rule, created_at__year=today.year, created_at__month=today.month).exists():
                        continue

                    summary['threshold_alerts'] += 1
                    NotificationDispatcher.dispatch(rule, ctx, None)
                    summary['total_notifications_dispatched'] += 1

        return summary

    @classmethod
    def _generate_periodic_financial_context(cls) -> dict:
        """يجمع إحصائيات مالية شاملة للتقارير الدورية وعتبات المبيعات"""
        now = timezone.now()
        start_of_month = now.replace(day=1, hour=0, minute=0, second=0)

        # Collections this month
        from apps.payments.models import Payment, Invoice
        from apps.leads.models import Lead

        monthly_col = Payment.objects.filter(
            paid_date__gte=start_of_month.date()
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        monthly_contracts_total = Invoice.objects.filter(
            contract_date__gte=start_of_month.date()
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')

        monthly_contracts_count = Invoice.objects.filter(
            contract_date__gte=start_of_month.date()
        ).count()

        monthly_leads_count = Lead.objects.filter(
            created_at__gte=start_of_month
        ).count()

        return {
            'company_name': TemplateRenderer.get_company_name(),
            'current_date': now.strftime('%Y/%m/%d'),
            'current_month': now.strftime('%B %Y'),
            'raw_monthly_collections': monthly_col,
            'total_monthly_collections': f"{monthly_col:,.2f} ج.م",
            'total_monthly_contracts_amount': f"{monthly_contracts_total:,.2f} ج.م",
            'total_monthly_contracts_count': monthly_contracts_count,
            'total_monthly_leads_count': monthly_leads_count,
        }
