"""
Brokers Services - Commission calculation, split logic, unit holds, and expiry engine.
"""
from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum, Q
from django.contrib.auth.models import User
from .models import BrokerCompany, BrokerEmployee, BrokerCommission, BrokerUnitHold
from apps.projects.models import Unit, UnitStatus


def calculate_and_record_broker_commission(invoice):
    """
    احتساب وتسجيل عمولة شركة البروكر وموظف البروكر بشكل مستقل لكل عقد بيع.
    """
    lead = getattr(invoice, 'lead', None)
    if not lead or not lead.broker:
        return None

    broker = lead.broker

    # Policy Check: Check if commission should be calculated based on broker policy
    policy = broker.get_effective_policy()
    if policy == 'first_deal_only':
        from apps.payments.models import Invoice
        earlier_deals = Invoice.objects.filter(
            lead=lead,
            status__in=['active', 'completed']
        ).exclude(pk=invoice.pk).filter(created_at__lt=invoice.created_at)
        if earlier_deals.exists():
            return None

    employee = getattr(lead, 'broker_employee', None)
    deal_amount = Decimal(str(invoice.total_amount or 0))
    if deal_amount <= 0:
        return None

    # Company & Employee rates & amounts
    if employee:
        company_rate = broker.default_company_commission_rate
        employee_rate = employee.effective_agent_rate
        employee_amount = round((deal_amount * employee_rate) / Decimal('100'), 0)
    else:
        # Direct deal with company without specific employee
        company_rate = broker.default_commission_rate if broker.default_commission_rate else broker.default_company_commission_rate
        employee_rate = Decimal('0.00')
        employee_amount = Decimal('0')

    company_amount = round((deal_amount * company_rate) / Decimal('100'), 0)
    total_commission = company_amount + employee_amount

    # Update or create BrokerCommission
    commission, created = BrokerCommission.objects.get_or_create(
        invoice=invoice,
        broker=broker,
        defaults={
            'broker_employee': employee,
            'deal_amount': deal_amount,
            'company_commission_rate': company_rate,
            'company_commission_amount': company_amount,
            'company_status': 'pending',
            'employee_commission_rate': employee_rate,
            'employee_commission_amount': employee_amount,
            'employee_status': 'pending' if employee else 'rejected',
            'total_commission_amount': total_commission,
        }
    )

    if not created:
        # Update amounts if not paid
        if commission.company_status == 'pending':
            commission.broker_employee = employee
            commission.deal_amount = deal_amount
            commission.company_commission_rate = company_rate
            commission.company_commission_amount = company_amount
        if commission.employee_status == 'pending' and employee:
            commission.employee_commission_rate = employee_rate
            commission.employee_commission_amount = employee_amount
        commission.total_commission_amount = commission.company_commission_amount + commission.employee_commission_amount
        commission.save()

    return commission


def approve_broker_company_commission(commission, user):
    """اعتماد صرف عمولة شركة البروكر"""
    commission.company_status = 'approved'
    commission.company_approved_by = user
    commission.company_approved_at = timezone.now()
    commission.save(update_fields=['company_status', 'company_approved_by', 'company_approved_at', 'updated_at'])
    return commission


def pay_broker_company_commission(commission, payment_ref, user, notes=''):
    """تسجيل صرف عمولة شركة البروكر"""
    commission.company_status = 'paid'
    commission.company_paid_by = user
    commission.company_paid_at = timezone.now()
    commission.company_payment_reference = payment_ref
    if notes:
        commission.notes = (commission.notes + f"\n[صرف الشركة]: {notes}").strip()
    commission.save(update_fields=['company_status', 'company_paid_by', 'company_paid_at', 'company_payment_reference', 'notes', 'updated_at'])
    return commission


def approve_broker_employee_commission(commission, user):
    """اعتماد صرف عمولة موظف البروكر"""
    commission.employee_status = 'approved'
    commission.employee_approved_by = user
    commission.employee_approved_at = timezone.now()
    commission.save(update_fields=['employee_status', 'employee_approved_by', 'employee_approved_at', 'updated_at'])
    return commission


def pay_broker_employee_commission(commission, payment_ref, user, notes=''):
    """تسجيل صرف عمولة موظف البروكر"""
    commission.employee_status = 'paid'
    commission.employee_paid_by = user
    commission.employee_paid_at = timezone.now()
    commission.employee_payment_reference = payment_ref
    if notes:
        commission.notes = (commission.notes + f"\n[صرف الموظف]: {notes}").strip()
    commission.save(update_fields=['employee_status', 'employee_paid_by', 'employee_paid_at', 'employee_payment_reference', 'notes', 'updated_at'])
    return commission


def create_broker_unit_hold(unit, broker_employee, client_name, client_phone, client_national_id='', notes=''):
    """
    إنشاء حجز مؤقت للوحدة بواسطة موظف البروكر وقفل الوحدة في المخزون.
    """
    broker = broker_employee.broker

    # Validation 1: Can broker hold units?
    if not broker.can_hold_units:
        return None, "حجز وتجميد الوحدات غير مفعل لشركتكم حالياً. يرجى التواصل مع إدارة المبيعات."

    # Validation 2: Max active holds limit per agent
    active_holds_count = broker_employee.active_holds_count
    if active_holds_count >= broker.max_active_holds_per_agent:
        return None, f"لقد تجاوزت الحد الأقصى للحجوزات المتزامنة المسموح بها ({broker.max_active_holds_per_agent} وحدات)."

    # Validation 3: Is unit available?
    if unit.status.name != 'Available':
        return None, "عذراً، هذه الوحدة لم تعد متاحة للحجز حالياً."

    # Validation 4: Is project permitted for this broker?
    permitted_projects = broker.allowed_projects.all()
    if permitted_projects.exists() and unit.project not in permitted_projects:
        return None, "عذراً، هذا المشروع غير مصرح لشركتكم ببيعه أو حجز وحداته."

    hold_hours = broker.default_hold_duration_hours or 48
    now_dt = timezone.now()
    expires_at = now_dt + timezone.timedelta(hours=hold_hours)

    # Check or create Lead
    from apps.leads.models import Lead, LeadSource
    from apps.pipeline.models import Stage

    source, _ = LeadSource.objects.get_or_create(
        name='broker',
        defaults={'name_ar': 'بروكر / وسيط خارجي'}
    )
    initial_stage = Stage.objects.order_by('order').first()
    if not initial_stage:
        initial_stage, _ = Stage.objects.get_or_create(name='New', defaults={'name_ar': 'جديد', 'order': 1})

    lead = Lead.objects.filter(phone=client_phone).first()
    if not lead:
        lead = Lead.objects.create(
            full_name=client_name,
            phone=client_phone,
            national_id=client_national_id,
            source=source,
            broker=broker,
            broker_employee=broker_employee,
            current_stage=initial_stage,
            preferred_project=unit.project,
            preferred_unit_type=unit.unit_type,
            notes=f"حجز مؤقت للوحدة رقم {unit.unit_number} بمشروع {unit.project.name} عبر {broker_employee.full_name} ({broker.name})\n{notes}",
        )
    else:
        # Link broker if unlinked
        if not lead.broker:
            lead.broker = broker
            lead.broker_employee = broker_employee
            lead.save(update_fields=['broker', 'broker_employee', 'updated_at'])

    # Create BrokerUnitHold record
    hold = BrokerUnitHold.objects.create(
        unit=unit,
        broker=broker,
        broker_employee=broker_employee,
        lead=lead,
        client_name=client_name,
        client_phone=client_phone,
        client_national_id=client_national_id,
        hold_duration_hours=hold_hours,
        hold_expires_at=expires_at,
        status='active',
        notes=notes
    )

    # Update Unit status to Reserved
    reserved_status, _ = UnitStatus.objects.get_or_create(
        name='Reserved',
        defaults={'name_ar': 'محجوزة', 'color': '#ffc107'}
    )
    unit.status = reserved_status
    unit.client = lead
    unit.reservation_expires_at = expires_at.date()
    unit.reserved_by = broker_employee.user
    unit.save(update_fields=['status', 'client', 'reservation_expires_at', 'reserved_by'])

    return hold, None


def check_and_expire_broker_holds():
    """
    فحص وتحرير كافة حجوزات وتجميدات الوحدات التي انتهت صلاحيتها الزمنية تلقائياً.
    """
    now_dt = timezone.now()
    expired_holds = BrokerUnitHold.objects.filter(
        status='active',
        hold_expires_at__lte=now_dt
    ).select_related('unit', 'unit__status')

    count = 0
    for hold in expired_holds:
        hold.release_hold(reason='expired')
        count += 1

    return count
