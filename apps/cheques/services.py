import logging
from decimal import Decimal
from django.utils import timezone
from django.db import transaction
from .models import Cheque, ChequePortfolio, ChequeActionLog
from apps.payments.models import InstallmentPayment

logger = logging.getLogger(__name__)


class ChequeBatchService:
    """خدمة توليد الشيكات المتسلسلة آلياً من جدول أقساط العقد"""

    @classmethod
    @transaction.atomic
    def generate_cheques_from_invoice(cls, invoice, starting_number, bank_name, branch='', drawer_name='', drawer_account_no='', user=None, installment_ids=None):
        """
        توليد شيكات للأقساط المحددة أو كافة الأقساط غير المدفوعة التي لا تملك شيكات مسبقة
        """
        # Fetch unpaid installments without active cheque
        installments_qs = invoice.installments.filter(
            status__in=['pending', 'partial', 'overdue']
        ).exclude(
            cheques__status__in=['in_safe', 'in_portfolio', 'collected']
        )

        if installment_ids is not None:
            installments_qs = installments_qs.filter(pk__in=installment_ids)

        installments = installments_qs.order_by('installment_number', 'due_date')

        if not installments.exists():
            return []

        created_cheques = []
        is_numeric = str(starting_number).strip().isdigit()
        curr_num = int(starting_number) if is_numeric else 0
        prefix = ""
        if not is_numeric:
            prefix = str(starting_number).strip()

        drawer_val = drawer_name.strip() or invoice.lead.full_name

        for idx, inst in enumerate(installments):
            if is_numeric:
                cheque_no = str(curr_num + idx)
            else:
                cheque_no = f"{prefix}-{idx + 1}"

            cheque = Cheque.objects.create(
                cheque_number=cheque_no,
                invoice=invoice,
                installment=inst,
                lead=invoice.lead,
                bank_name=bank_name.strip(),
                branch=branch.strip(),
                drawer_name=drawer_val,
                drawer_account_no=drawer_account_no.strip(),
                amount=inst.amount - inst.paid_amount,
                due_date=inst.due_date,
                status='in_safe',
                created_by=user,
                notes=f"تم التوليد للقسط رقم {inst.installment_number} ({inst.label})"
            )

            ChequeActionLog.objects.create(
                cheque=cheque,
                action='created',
                performed_by=user,
                notes=f"تم توليد الشيك وربطه بالقسط رقم {inst.installment_number}"
            )
            created_cheques.append(cheque)

        return created_cheques


class ChequePortfolioService:
    """خدمة تجميع وإدارة حوافظ إيداع الشيكات البنكية"""

    @classmethod
    @transaction.atomic
    def create_portfolio(cls, cheque_ids, depositing_bank, bank_account_number='', submission_date=None, delivered_by=None, bank_receiver_name='', notes='', user=None):
        """
        تجميع قائمة من الشيكات في الخزينة وإنشاء حافظة إيداع وتسليمها للبنك
        """
        if not cheque_ids:
            raise ValueError("يجب تحديد شيك واحد على الأقل لإنشاء الحافظة.")

        submission_date = submission_date or timezone.now().date()
        portfolio_no = ChequePortfolio.generate_portfolio_number()

        portfolio = ChequePortfolio.objects.create(
            portfolio_number=portfolio_no,
            depositing_bank=depositing_bank.strip(),
            bank_account_number=bank_account_number.strip(),
            submission_date=submission_date,
            status='sent_to_bank',
            delivered_by=delivered_by or user,
            bank_receiver_name=bank_receiver_name.strip(),
            notes=notes.strip(),
            created_by=user
        )

        cheques = Cheque.objects.filter(id__in=cheque_ids, status='in_safe')
        for chq in cheques:
            chq.portfolio = portfolio
            chq.status = 'in_portfolio'
            chq.save(update_fields=['portfolio', 'status', 'updated_at'])

            ChequeActionLog.objects.create(
                cheque=chq,
                action='added_to_portfolio',
                performed_by=user,
                notes=f"تمت إضافة الشيك لحافظة الإيداع البنكية {portfolio.portfolio_number} ({depositing_bank})"
            )

        portfolio.recalculate_totals()
        return portfolio


class ChequeLifecycleService:
    """خدمة المعالجة والتحصيل والارتداد والاستبدال والمزامنة مع الأقساط والعقود"""

    @classmethod
    @transaction.atomic
    def collect_cheque(cls, cheque, collection_date=None, user=None, notes=''):
        """
        تحصيل وصرف الشيك ومزامنة القسط وسند القبض والعقد آلياً
        """
        if cheque.status == 'collected':
            return cheque

        collection_date = collection_date or timezone.now().date()
        cheque.status = 'collected'
        cheque.collection_date = collection_date
        if notes:
            cheque.notes = (cheque.notes + f"\n[تحصيل {collection_date}]: {notes}").strip()
        cheque.save(update_fields=['status', 'collection_date', 'notes', 'updated_at'])

        # 1. Sync Linked Installment
        inst = cheque.installment
        if inst:
            inst.paid_amount = inst.amount
            inst.status = 'paid'
            inst.paid_date = collection_date
            inst.payment_method = 'شيك'
            inst.receipt_number = f"شيك #{cheque.cheque_number}"
            if notes:
                inst.notes = (inst.notes + f"\nتم التحصيل بشيك {cheque.cheque_number} بتاريخ {collection_date}").strip()
            inst.save(update_fields=['paid_amount', 'status', 'paid_date', 'payment_method', 'receipt_number', 'notes', 'updated_at'])

            # Record InstallmentPayment entry
            InstallmentPayment.objects.create(
                installment=inst,
                amount=cheque.amount,
                payment_method='شيك',
                payment_date=collection_date,
                receipt_number=f"شيك #{cheque.cheque_number}",
                notes=f"تحصيل شيك بنكي رقم {cheque.cheque_number} - {cheque.bank_name}",
                created_by=user
            )

            # Recalculate Contract / Invoice Paid Balance
            cheque.invoice.recalculate_paid()

        # 2. Recalculate Portfolio if exists
        if cheque.portfolio:
            cheque.portfolio.recalculate_totals()

        # 3. Log Action
        ChequeActionLog.objects.create(
            cheque=cheque,
            action='collected',
            performed_by=user,
            notes=f"تم صرف وتحصيل الشيك بنجاح بتاريخ {collection_date}. {notes}"
        )

        return cheque

    @classmethod
    @transaction.atomic
    def bounce_cheque(cls, cheque, bounce_reason, bounce_date=None, user=None, notes=''):
        """
        تسجيل ارتداد / رفض الشيك وتحديث القسط وإشعار المبيعات والتحصيل
        """
        bounce_date = bounce_date or timezone.now().date()
        cheque.status = 'bounced'
        cheque.bounce_date = bounce_date
        cheque.bounce_reason = bounce_reason.strip()
        if notes:
            cheque.notes = (cheque.notes + f"\n[ارتداد {bounce_date}]: {bounce_reason} - {notes}").strip()
        cheque.save(update_fields=['status', 'bounce_date', 'bounce_reason', 'notes', 'updated_at'])

        # 1. Sync Installment to overdue
        inst = cheque.installment
        if inst and inst.status != 'paid':
            inst.status = 'overdue'
            inst.notes = (inst.notes + f"\n[تنبيه ارتداد]: ارتد الشيك رقم {cheque.cheque_number} لسبب: {bounce_reason} بتاريخ {bounce_date}").strip()
            inst.save(update_fields=['status', 'notes', 'updated_at'])

        # 2. Recalculate Portfolio
        if cheque.portfolio:
            cheque.portfolio.recalculate_totals()

        # 3. Create Collection Activity
        from apps.activities.models import Activity, ActivityType
        note_type, _ = ActivityType.objects.get_or_create(
            name='cheque_bounce',
            defaults={'name_ar': 'شيك مرتد', 'icon': 'bi-exclamation-triangle-fill', 'color': '#dc3545', 'is_active': True}
        )
        Activity.objects.create(
            lead=cheque.lead,
            activity_type=note_type,
            title=f"🚨 ارتداد شيك رقم {cheque.cheque_number} ({cheque.amount:,.0f} ج.م)",
            description=f"ارتد الشيك المسحوب على {cheque.bank_name}.\nالسبب: {bounce_reason}\nتاريخ الارتداد: {bounce_date}\nالعقد: {cheque.invoice.invoice_number}",
            scheduled_at=timezone.now(),
            is_completed=False,
            created_by=user,
            assigned_to=cheque.lead.assigned_to or user
        )

        # 4. Trigger Notification
        if cheque.lead.assigned_to:
            try:
                from apps.notifications.models import Notification
                Notification.objects.create(
                    recipient=cheque.lead.assigned_to,
                    title="🚨 ارتداد شيك عميل",
                    message=f"ارتد الشيك رقم {cheque.cheque_number} للعميل {cheque.lead.full_name} بمبلغ {cheque.amount:,.0f} ج.م (السبب: {bounce_reason}).",
                    link=f"/cheques/{cheque.pk}/"
                )
            except Exception:
                pass

        # 5. Log Action
        ChequeActionLog.objects.create(
            cheque=cheque,
            action='bounced',
            performed_by=user,
            notes=f"ارتداد الشيك: {bounce_reason} بتاريخ {bounce_date}. {notes}"
        )

        return cheque

    @classmethod
    @transaction.atomic
    def replace_cheque(cls, old_cheque, new_cheque_number, new_bank_name, new_branch='', new_drawer_name='', new_due_date=None, new_amount=None, user=None, notes=''):
        """
        استبدال شيك قديم بشيك جديد لنفس القسط
        """
        new_due_date = new_due_date or old_cheque.due_date
        new_amount = new_amount or old_cheque.amount
        new_drawer = new_drawer_name.strip() or old_cheque.drawer_name

        new_cheque = Cheque.objects.create(
            cheque_number=new_cheque_number.strip(),
            invoice=old_cheque.invoice,
            installment=old_cheque.installment,
            lead=old_cheque.lead,
            bank_name=new_bank_name.strip(),
            branch=new_branch.strip() or old_cheque.branch,
            drawer_name=new_drawer,
            drawer_account_no=old_cheque.drawer_account_no,
            amount=new_amount,
            due_date=new_due_date,
            status='in_safe',
            created_by=user,
            notes=f"شيك بديل للشيك رقم {old_cheque.cheque_number}. {notes}"
        )

        old_cheque.status = 'replaced'
        old_cheque.replacement_cheque = new_cheque
        old_cheque.notes = (old_cheque.notes + f"\nتم استبداله بالشيك الجديد رقم {new_cheque.cheque_number} بتاريخ {timezone.now().date()}").strip()
        old_cheque.save(update_fields=['status', 'replacement_cheque', 'notes', 'updated_at'])


        # Recalculate portfolio if old cheque was in portfolio
        if old_cheque.portfolio:
            old_cheque.portfolio.recalculate_totals()

        # Action logs
        ChequeActionLog.objects.create(
            cheque=old_cheque,
            action='replaced',
            performed_by=user,
            notes=f"تم استبدال هذا الشيك بالشيك رقم {new_cheque.cheque_number}"
        )
        ChequeActionLog.objects.create(
            cheque=new_cheque,
            action='created',
            performed_by=user,
            notes=f"شيك بديل تم إنشاؤه بدلاً من الشيك رقم {old_cheque.cheque_number}"
        )

        return new_cheque

    @classmethod
    @transaction.atomic
    def return_cheque_to_client(cls, cheque, reason='', user=None):
        """
        تسليم وإرجاع الشيك للعميل (في حال السداد كاش أو تسوية العقد)
        """
        cheque.status = 'returned'
        if reason:
            cheque.notes = (cheque.notes + f"\n[إرجاع للعميل بتاريخ {timezone.now().date()}]: {reason}").strip()
        cheque.save(update_fields=['status', 'notes', 'updated_at'])

        if cheque.portfolio:
            cheque.portfolio.recalculate_totals()

        ChequeActionLog.objects.create(
            cheque=cheque,
            action='returned',
            performed_by=user,
            notes=f"تم تسليم وإرجاع الشيك للعميل. السبب: {reason}"
        )
        return cheque
