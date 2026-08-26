"""Payments Views — Professional invoicing and installment system."""
import json
from decimal import Decimal
from datetime import timedelta
from dateutil.relativedelta import relativedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.clickjacking import xframe_options_exempt, xframe_options_sameorigin
from django.utils import timezone
from django.urls import reverse

from .models import (
    Invoice, Installment, InstallmentPayment, PaymentPlanTemplate,
    Payment, PaymentStatus, ContractAttachment, InvoiceLog,
)
from .forms import (
    InvoiceCreateForm, RecordPaymentForm, CashSettlementForm,
    TransferInvoiceForm, PaymentForm, InvoiceLegalPartiesForm,
)
from .filters import InvoiceFilter
from apps.projects.models import Unit, UnitStatus


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _get_invoice_queryset(user):
    """Helper: Get invoices/contracts filtered by user role.
    Managers/Admins see all contracts.
    Sales agents see contracts for their leads or created by them.
    """
    qs = Invoice.objects.select_related(
        'lead', 'unit', 'unit__project', 'unit__unit_type', 'unit__status',
        'payment_plan', 'created_by', 'original_lead',
    )
    if not hasattr(user, 'profile'):
        return qs.filter(Q(lead__assigned_to=user) | Q(created_by=user))
    if getattr(user.profile, 'is_manager', False) or getattr(user.profile, 'is_admin', False):
        return qs
    return qs.filter(Q(lead__assigned_to=user) | Q(lead__created_by=user) | Q(created_by=user))


# ─── Invoice List ─────────────────────────────────────────────────────────────

@login_required
def invoice_list_view(request):
    base_qs = _get_invoice_queryset(request.user)

    # Apply filters
    invoice_filter = InvoiceFilter(request.GET, queryset=base_qs)
    invoices = invoice_filter.qs

    # KPIs (Exclude cancelled/draft from KPIs to give real financial insight)
    kpi_qs = invoices.exclude(status__in=['cancelled', 'draft'])
    
    total_value = kpi_qs.aggregate(t=Sum('total_amount'))['t'] or 0
    total_collected = kpi_qs.aggregate(t=Sum('paid_amount'))['t'] or 0
    total_remaining = total_value - total_collected

    today = timezone.now().date()
    
    # Overdue
    overdue_installments = Installment.objects.filter(
        invoice__in=kpi_qs.filter(status='active'),
        status__in=['pending', 'partial'],
        due_date__lt=today,
    )
    total_overdue = overdue_installments.aggregate(t=Sum('amount'))['t'] or 0
    total_overdue_paid = overdue_installments.aggregate(t=Sum('paid_amount'))['t'] or 0
    total_overdue = total_overdue - total_overdue_paid

    # Expected this month
    first_day_of_month = today.replace(day=1)
    if today.month == 12:
        last_day_of_month = today.replace(day=31)
    else:
        last_day_of_month = today.replace(month=today.month+1, day=1) - timedelta(days=1)

    expected_installments = Installment.objects.filter(
        invoice__in=kpi_qs.filter(status='active'),
        status__in=['pending', 'partial'],
        due_date__gte=first_day_of_month,
        due_date__lte=last_day_of_month,
    )
    expected_amount = expected_installments.aggregate(t=Sum('amount'))['t'] or 0
    expected_paid = expected_installments.aggregate(t=Sum('paid_amount'))['t'] or 0
    expected_this_month = expected_amount - expected_paid

    paginator = Paginator(invoices, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'invoices': page_obj,
        'page_obj': page_obj,
        'filter': invoice_filter,
        'total_value': total_value,
        'total_collected': total_collected,
        'total_remaining': total_remaining,
        'total_overdue': total_overdue,
        'expected_this_month': expected_this_month,
    }
    return render(request, 'payments/invoice_list.html', context)


# ─── Invoice Detail ───────────────────────────────────────────────────────────

@login_required
def invoice_detail_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    installments = invoice.installments.all().prefetch_related('payment_records')

    # Get payments history
    payments = InstallmentPayment.objects.filter(installment__invoice=invoice).select_related(
        'installment', 'created_by'
    ).order_by('-payment_date', '-created_at')

    # Payment form for modal
    pay_form = RecordPaymentForm()
    transfer_form = TransferInvoiceForm()
    settlement_form = CashSettlementForm(initial={'payment_date': timezone.now().date()})

    from django.core.signing import Signer
    signer = Signer()
    public_token = signer.sign(invoice.pk)

    from apps.settings_app.models import SystemSettings
    from apps.sms.models import SMSTemplate, SMSGatewayConfig
    settings = SystemSettings.get_settings()
    reminder_days = settings.installment_reminder_days
    reminder_threshold = timezone.now().date() + timezone.timedelta(days=reminder_days)
    
    total_overdue = sum(inst.total_remaining for inst in installments if inst.is_overdue or inst.status == 'overdue')
    sms_templates = SMSTemplate.objects.filter(is_active=True).order_by('category', 'title')
    sms_gateway_config = SMSGatewayConfig.get_solo()

    context = {
        'invoice': invoice,
        'installments': installments,
        'payments': payments,
        'pay_form': pay_form,
        'transfer_form': transfer_form,
        'settlement_form': settlement_form,
        'public_token': public_token,
        'reminder_threshold': reminder_threshold,
        'total_overdue': total_overdue,
        'whatsapp_contract_message': settings.whatsapp_contract_message,
        'whatsapp_reminder_message': settings.whatsapp_reminder_message,
        'whatsapp_partial_payment_message': settings.whatsapp_partial_payment_message,
        'whatsapp_installment_paid_message': settings.whatsapp_installment_paid_message,
        'sms_contract_message': getattr(settings, 'sms_contract_message', ''),
        'sms_reminder_message': getattr(settings, 'sms_reminder_message', ''),
        'sms_partial_payment_message': getattr(settings, 'sms_partial_payment_message', ''),
        'sms_installment_paid_message': getattr(settings, 'sms_installment_paid_message', ''),
        'sms_templates': sms_templates,
        'sms_gateway_config': sms_gateway_config,
        'today': timezone.now().date(),
    }
    return render(request, 'payments/invoice_detail.html', context)


# ─── Invoice Create ───────────────────────────────────────────────────────────

@login_required
def invoice_create_view(request):
    if request.method == 'POST':
        form = InvoiceCreateForm(request.POST, user=request.user)
        payment_method_choice = request.POST.get('payment_method_choice', 'template')

        if form.is_valid():
            invoice = form.save(commit=False)
            invoice.invoice_number = Invoice.generate_invoice_number()
            invoice.total_amount = form.cleaned_data['total_amount']
            invoice.status = form.cleaned_data.get('status', 'draft')
            invoice.created_by = request.user

            # Save markup & interest from POST (populated from calculator)
            invoice.markup_type = request.POST.get('markup_type', 'fixed')
            invoice.markup_value = Decimal(request.POST.get('markup_value', '0') or '0')
            invoice.interest_rate = Decimal(request.POST.get('interest_rate', '0') or '0')

            invoice.save()

            # Generate installments
            if payment_method_choice == 'cash':
                _create_cash_installment(invoice)
            elif payment_method_choice in ['template', 'manual']:
                _create_manual_installments(request, invoice)
                # Auto-calculate interest based on sum of installments
                total_installments = sum(Decimal(amt) for amt in request.POST.getlist('inst_amount[]') if amt)
                if total_installments > invoice.total_amount:
                    invoice.interest_amount = total_installments - invoice.total_amount
                    invoice.save(update_fields=['interest_amount', 'updated_at'])

            # Update unit status to Reserved/Sold only if not Draft
            if invoice.status != 'draft':
                _mark_unit_sold(invoice.unit)

            # Auto-link and close client request if converted from ClientRequest
            client_request_id = request.POST.get('client_request_id')
            if client_request_id:
                from apps.client_requests.models import ClientRequest
                from apps.client_requests.services import close_request_won
                try:
                    client_req = ClientRequest.objects.get(pk=client_request_id)
                    close_request_won(client_req, invoice.unit, request.user, invoice=invoice, notes=f"تم إنشاء العقد رقم {invoice.invoice_number}")
                except ClientRequest.DoesNotExist:
                    pass

            InvoiceLog.objects.create(
                invoice=invoice,
                action='creation',
                description='تم إنشاء العقد وبناء جدول الأقساط.',
                created_by=request.user
            )

            messages.success(request, f'تم إنشاء العقد {invoice.invoice_number} بنجاح.')
            return redirect('invoice_detail', pk=invoice.pk)
    else:
        initial = {}
        # Pre-fill from calculator
        unit_id = request.GET.get('unit')
        lead_id = request.GET.get('lead')
        plan_id = request.GET.get('plan')
        price = request.GET.get('price')
        discount = request.GET.get('discount', '0')
        discount_type = request.GET.get('discount_type', 'fixed')
        markup = request.GET.get('markup', '0')
        markup_type = request.GET.get('markup_type', 'fixed')
        interest = request.GET.get('interest', '0')

        if unit_id:
            initial['unit'] = unit_id
        if lead_id:
            initial['lead'] = lead_id
        if plan_id:
            initial['payment_plan'] = plan_id
        if price:
            # Remove commas from formatted price
            initial['unit_price'] = price.replace(',', '')
        if discount:
            initial['discount_value'] = discount
        if discount_type:
            initial['discount_type'] = discount_type

        form = InvoiceCreateForm(user=request.user, initial=initial)

    # Payment plan templates as JSON for JS filtering
    templates = list(
        PaymentPlanTemplate.objects.filter(is_active=True).values(
            'id', 'project_id', 'name_ar', 'down_payment_type',
            'down_payment_value', 'num_installments', 'installment_interval_months',
            'interest_type', 'interest_rate',
        )
    )
    # Convert Decimal to float for JSON
    for t in templates:
        t['down_payment_value'] = float(t['down_payment_value'])
        t['interest_rate'] = float(t['interest_rate'] or 0)

    context = {
        'form': form,
        'title': 'إنشاء فاتورة جديدة',
        'plan_templates_json': json.dumps(templates),
    }
    return render(request, 'payments/invoice_create.html', context)


def _create_cash_installment(invoice):
    """Create a single installment for cash payment."""
    Installment.objects.create(
        invoice=invoice,
        installment_number=1,
        label='دفعة كاش كاملة',
        amount=invoice.total_amount,
        due_date=invoice.contract_date or timezone.now().date(),
    )


def _create_template_installments(invoice):
    """Auto-generate installments from a payment plan template with interest."""
    plan = invoice.payment_plan
    total = int(invoice.total_amount)

    # Use the model's centralized calculation logic
    # Temporarily override the rate if the invoice has a custom rate
    plan.interest_rate = invoice.interest_rate or plan.interest_rate or Decimal('0')
    calc = plan.calculate_with_interest(total)
    
    down_amount = calc['down_payment']
    interest_amount = calc['interest_amount']
    # calc['total_with_interest'] represents the total of all installments (remaining + interest)
    total_with_interest = calc['total_with_interest'] 
    installment_amount = calc['installment_amount']

    start_date = invoice.contract_date or timezone.now().date()

    # Down payment
    Installment.objects.create(
        invoice=invoice,
        installment_number=0,
        label='مقدم حجز',
        amount=down_amount,
        due_date=start_date,
    )

    # Save interest on invoice
    invoice.interest_amount = interest_amount
    invoice.save(update_fields=['interest_amount', 'updated_at'])

    for i in range(1, plan.num_installments + 1):
        due = start_date + relativedelta(months=plan.installment_interval_months * i)
        # Last installment gets any rounding remainder
        if i == plan.num_installments:
            amt = total_with_interest - (installment_amount * (plan.num_installments - 1))
        else:
            amt = installment_amount

        Installment.objects.create(
            invoice=invoice,
            installment_number=i,
            label=f'قسط {i}',
            amount=int(amt),
            due_date=due,
        )


def _create_manual_installments(request, invoice):
    """Create installments from manual form data."""
    labels = request.POST.getlist('inst_label[]')
    amounts = request.POST.getlist('inst_amount[]')
    dates = request.POST.getlist('inst_date[]')

    for i, (label, amount, date) in enumerate(zip(labels, amounts, dates)):
        if label and amount and date:
            Installment.objects.create(
                invoice=invoice,
                installment_number=i,
                label=label,
                amount=Decimal(amount),
                due_date=date,
            )


def _mark_unit_sold(unit):
    """Mark unit as Reserved/Sold."""
    sold_status = UnitStatus.objects.filter(name__in=['Reserved', 'Sold']).first()
    if sold_status:
        unit.status = sold_status
        unit.save(update_fields=['status', 'updated_at'])


# ─── Record Payment on Installment ───────────────────────────────────────────

@login_required
@require_POST
def record_payment_view(request, installment_pk):
    installment = get_object_or_404(
        Installment.objects.select_related('invoice', 'invoice__lead'),
        pk=installment_pk,
    )
    form = RecordPaymentForm(request.POST, installment=installment)

    if form.is_valid():
        payment = form.save(commit=False)
        payment.installment = installment
        payment.created_by = request.user
        payment.save()

        # Update installment
        installment.paid_amount += payment.amount
        # Tolerance: if remaining <= 1 EGP, consider fully paid
        if (installment.amount - installment.paid_amount) <= 1:
            installment.paid_amount = installment.amount
            installment.status = 'paid'
            installment.paid_date = payment.payment_date
        else:
            installment.status = 'partial'
        installment.payment_method = payment.payment_method
        installment.receipt_number = payment.receipt_number
        installment.save()

        # Recalculate invoice totals
        installment.invoice.recalculate_paid()

        InvoiceLog.objects.create(
            invoice=installment.invoice,
            action='payment',
            description=f'تم تحصيل دفعة بقيمة {payment.amount} ج.م للقسط "{installment.label}".',
            created_by=request.user
        )

        messages.success(request, f'تم تسجيل دفعة {payment.amount} بنجاح.')
    else:
        messages.error(request, 'خطأ في البيانات المدخلة.')

    return redirect('invoice_detail', pk=installment.invoice.pk)


# ─── Cash Settlement ──────────────────────────────────────────────────────────
from django.db import transaction

@login_required
@require_POST
@transaction.atomic
def cash_settlement_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    form = CashSettlementForm(request.POST)

    if form.is_valid():
        remaining_installments = invoice.installments.filter(status__in=['pending', 'partial', 'overdue'])
        total_remaining = sum(inst.total_remaining for inst in remaining_installments)

        # Apply discount
        discount_type = form.cleaned_data['discount_type']
        discount_value = form.cleaned_data['discount_value']
        
        if discount_type == 'percentage':
            discount_amount = total_remaining * (discount_value / Decimal('100'))
        else:
            discount_amount = discount_value

        settlement_amount = total_remaining - discount_amount
        if settlement_amount < 0:
            settlement_amount = Decimal('0')
            discount_amount = total_remaining

        payment_date = form.cleaned_data['payment_date']
        payment_method = form.cleaned_data['payment_method']
        receipt = form.cleaned_data.get('receipt_number', '')
        notes = form.cleaned_data.get('notes', '')

        # 1. Cancel remaining installments
        for inst in remaining_installments:
            inst.status = 'cancelled'
            inst.save(update_fields=['status'])

        # 2. Update Invoice totals with the discount
        invoice.settlement_discount += discount_amount
        invoice.total_amount -= discount_amount
        invoice.save(update_fields=['settlement_discount', 'total_amount'])

        # 3. Create a single new installment for the settlement and pay it
        from .models import Installment, InstallmentPayment
        settlement_inst = Installment.objects.create(
            invoice=invoice,
            installment_number=999,
            label='تسوية مبكرة',
            amount=settlement_amount,
            due_date=payment_date,
            status='paid',
            paid_amount=settlement_amount,
            paid_date=payment_date
        )

        InstallmentPayment.objects.create(
            installment=settlement_inst,
            amount=settlement_amount,
            payment_method=payment_method,
            payment_date=payment_date,
            receipt_number=receipt,
            notes=f'تسوية كاش — خصم {discount_value}{"%" if discount_type == "percentage" else " ج.م"}. {notes}',
            created_by=request.user,
        )

        # 4. Recalculate invoice
        invoice.recalculate_paid()

        InvoiceLog.objects.create(
            invoice=invoice,
            action='cash_settlement',
            description=f'تم عمل تسوية نقدية شاملة وإلغاء الأقساط المتبقية. الخصم: {discount_value}{"%" if discount_type == "percentage" else " ج.م"}. مبلغ التسوية المدفوع: {settlement_amount} ج.م.',
            created_by=request.user
        )

        messages.success(request, f'تمت التسوية الكاش بنجاح. المبلغ المدفوع: {settlement_amount}')
    else:
        messages.error(request, 'بيانات التسوية الكاش غير صحيحة أو ناقصة. الرجاء التأكد من جميع الحقول.')

    return redirect('invoice_detail', pk=invoice.pk)


# ─── Cancel Invoice ───────────────────────────────────────────────────────────

@login_required
@require_POST
def cancel_invoice_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    reason = request.POST.get('cancellation_reason', '')

    invoice.status = 'cancelled'
    invoice.cancellation_reason = reason
    invoice.save(update_fields=['status', 'cancellation_reason', 'updated_at'])

    # Return unit to Available
    available_status = UnitStatus.objects.filter(name='Available').first()
    if available_status:
        invoice.unit.status = available_status
        invoice.unit.save(update_fields=['status', 'updated_at'])

    messages.success(request, f'تم إلغاء العقد {invoice.invoice_number} وإرجاع الوحدة للبيع.')
    return redirect('invoice_list')


# ─── Transfer Invoice ─────────────────────────────────────────────────────────

@login_required
@require_POST
def transfer_invoice_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    form = TransferInvoiceForm(request.POST)

    if form.is_valid():
        new_lead = form.cleaned_data['new_lead']
        notes = form.cleaned_data.get('notes', '')

        if new_lead == invoice.lead:
            messages.error(request, 'لا يمكن التنازل لنفس العميل.')
            return redirect('invoice_detail', pk=invoice.pk)

        # Create new invoice for the new lead
        new_invoice = Invoice.objects.create(
            invoice_number=Invoice.generate_invoice_number(),
            lead=new_lead,
            original_lead=invoice.lead,
            unit=invoice.unit,
            unit_price=invoice.unit_price,
            discount_type=invoice.discount_type,
            discount_value=invoice.discount_value,
            total_amount=invoice.total_amount,
            paid_amount=invoice.paid_amount,
            payment_plan=invoice.payment_plan,
            status='active',
            notes=f'تنازل من العقد {invoice.invoice_number}. {notes}',
            created_by=request.user,
        )

        # Move unpaid installments to new invoice
        unpaid = invoice.installments.filter(status__in=['pending', 'partial', 'overdue'])
        unpaid.update(invoice=new_invoice)

        # Mark original invoice as transferred
        invoice.status = 'transferred'
        invoice.transferred_to = new_invoice
        invoice.notes += f'\nتم التنازل للعميل {new_lead.full_name}. {notes}'
        invoice.save(update_fields=['status', 'transferred_to', 'notes', 'updated_at'])

        # Recalculate both invoices
        invoice.recalculate_paid()
        new_invoice.recalculate_paid()

        messages.success(request,
                         f'تم التنازل عن العقد {invoice.invoice_number} '
                         f'إلى {new_lead.full_name} (عقد جديد: {new_invoice.invoice_number})')
        return redirect('invoice_detail', pk=new_invoice.pk)

    messages.error(request, 'خطأ في بيانات التنازل.')
    return redirect('invoice_detail', pk=invoice.pk)


# ─── Installment Collection View ──────────────────────────────────────────────

@login_required
def installment_collection_view(request):
    from django.db.models import Sum, F
    from decimal import Decimal
    from .filters import InstallmentFilter
    
    today = timezone.now().date()
    week_end = today + timedelta(days=7)
    
    base_qs = Installment.objects.filter(
        invoice__status='active',
    ).exclude(status='cancelled').select_related('invoice', 'invoice__lead', 'invoice__unit', 'invoice__unit__project')

    if not (getattr(request.user.profile, 'is_manager', False) or getattr(request.user.profile, 'is_admin', False)):
        base_qs = base_qs.filter(invoice__lead__assigned_to=request.user)

    # Apply Filters
    filter_obj = InstallmentFilter(request.GET, queryset=base_qs)
    kpi_qs = filter_obj.qs

    # Default sorting for UI if not filtered (unpaid first, then oldest due_date)
    from django.db.models import Case, When, Value, BooleanField
    installments = kpi_qs.annotate(
        is_paid_status=Case(
            When(status='paid', then=Value(1)),
            default=Value(0),
            output_field=BooleanField()
        )
    ).order_by('is_paid_status', 'due_date')

    # KPIs Calculation
    def get_sum(qs):
        val = qs.aggregate(
            total=Sum(F('amount') - F('paid_amount'))
        )['total'] or Decimal('0')
        return int(round(val))

    total_expected = int(round(kpi_qs.aggregate(total=Sum('amount'))['total'] or 0))
    total_paid = int(round(kpi_qs.aggregate(total=Sum('paid_amount'))['total'] or 0))
    total_remaining = get_sum(kpi_qs.filter(status__in=['pending', 'partial']))
    
    overdue_amount = get_sum(kpi_qs.filter(status__in=['pending', 'partial'], due_date__lt=today))
    due_today_amount = get_sum(kpi_qs.filter(status__in=['pending', 'partial'], due_date=today))
    due_week_amount = get_sum(kpi_qs.filter(status__in=['pending', 'partial'], due_date__gt=today, due_date__lte=week_end))

    paginator = Paginator(installments, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'installments': page_obj,
        'page_obj': page_obj,
        'filter': filter_obj,
        'total_expected': total_expected,
        'total_paid': total_paid,
        'total_remaining': total_remaining,
        'overdue_amount': overdue_amount,
        'due_today_amount': due_today_amount,
        'due_week_amount': due_week_amount,
        'pay_form': RecordPaymentForm(),
    }
    return render(request, 'payments/installment_collection.html', context)


@login_required
@require_POST
def increment_whatsapp_reminder(request, pk):
    """AJAX endpoint to increment whatsapp reminder count."""
    installment = get_object_or_404(Installment, pk=pk)
    installment.whatsapp_reminders_sent += 1
    installment.last_reminder_date = timezone.now()
    installment.save(update_fields=['whatsapp_reminders_sent', 'last_reminder_date'])
    return JsonResponse({'status': 'ok', 'reminders_sent': installment.whatsapp_reminders_sent})


# ─── API: Get payment plans for a project ─────────────────────────────────────

@login_required
def api_project_plans(request, project_id):
    """AJAX: Return payment plan templates for a specific project."""
    plans = PaymentPlanTemplate.objects.filter(
        project_id=project_id, is_active=True
    ).values(
        'id', 'name_ar', 'down_payment_type', 'down_payment_value',
        'num_installments', 'installment_interval_months', 'interest_rate'
    )
    data = []
    for p in plans:
        p['down_payment_value'] = float(p['down_payment_value'])
        p['interest_rate'] = float(p['interest_rate'] or 0)
        data.append(p)
    return JsonResponse({'plans': data})


@login_required
def api_unit_info(request, unit_id):
    """AJAX: Return unit price info and project payment plans."""
    unit = get_object_or_404(Unit.objects.select_related('project'), pk=unit_id)
    pricing = list(unit.pricing_plans.filter(is_active=True).values('id', 'label', 'price'))
    for p in pricing:
        p['price'] = float(p['price'])

    plans = list(PaymentPlanTemplate.objects.filter(
        project=unit.project, is_active=True
    ).values(
        'id', 'name_ar', 'down_payment_type', 'down_payment_value',
        'num_installments', 'installment_interval_months', 'interest_type', 'interest_rate'
    ))
    for p in plans:
        p['down_payment_value'] = float(p['down_payment_value'])
        p['interest_rate'] = float(p['interest_rate'] or 0)
        p['project_id'] = unit.project_id

    return JsonResponse({
        'unit_price': float(unit.price),
        'project_id': unit.project_id,
        'project_name': unit.project.name,
        'pricing_plans': pricing,
        'payment_plans': plans,
        'has_payment_plans': len(plans) > 0,
    })


# ─── Bulk Price Increase ──────────────────────────────────────────────────────

@login_required
@require_POST
def bulk_price_increase_view(request, project_id):
    """Increase all unit prices in a project by a percentage."""
    from apps.projects.models import Project, UnitPricing
    from apps.accounts.permissions import has_role

    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية لتنفيذ هذا الإجراء.')
        return redirect('project_detail', pk=project_id)

    project = get_object_or_404(Project, pk=project_id)
    percentage = request.POST.get('percentage', '')

    try:
        pct = Decimal(percentage)
        if pct <= 0 or pct > 100:
            raise ValueError
    except (ValueError, TypeError):
        messages.error(request, 'يرجى إدخال نسبة صحيحة بين 1 و 100.')
        return redirect('project_detail', pk=project_id)

    multiplier = 1 + pct / Decimal('100')

    # Update Unit.price
    units = Unit.objects.filter(project=project, is_active=True)
    count = 0
    for unit in units:
        unit.price = round(unit.price * multiplier, 2)
        unit.save(update_fields=['price', 'updated_at'])
        count += 1

    # Update UnitPricing
    pricing_count = 0
    for up in UnitPricing.objects.filter(unit__project=project, is_active=True):
        up.price = round(up.price * multiplier, 2)
        up.save(update_fields=['price'])
        pricing_count += 1

    messages.success(
        request,
        f'تم رفع أسعار {count} وحدة و{pricing_count} سعر إضافي في مشروع "{project.name}" بنسبة {pct}%.'
    )
    return redirect('project_detail', pk=project_id)


# ─── Calculator ───────────────────────────────────────────────────────────────

@login_required
def calculator_view(request):
    """Standalone price calculator page — connected to units."""
    from apps.projects.models import Project, Unit

    # Projects list
    projects = list(
        Project.objects.filter(is_active=True).values('id', 'name')
    )

    # Units with details
    units = list(
        Unit.objects.filter(is_active=True).select_related(
            'project', 'unit_type', 'status'
        ).values(
            'id', 'project_id', 'unit_number', 'unit_type__name_ar',
            'area', 'price', 'bedrooms', 'floor', 'status__name_ar', 'status__color',
        )
    )
    for u in units:
        u['area'] = float(u['area'])
        u['price'] = float(u['price'])

    # Payment plan templates
    templates = list(
        PaymentPlanTemplate.objects.filter(is_active=True).values(
            'id', 'project_id', 'name_ar', 'down_payment_type',
            'down_payment_value', 'num_installments', 'installment_interval_months',
            'interest_rate',
        )
    )
    for t in templates:
        t['down_payment_value'] = float(t['down_payment_value'])
        t['interest_rate'] = float(t['interest_rate'] or 0)

    context = {
        'projects_json': json.dumps(projects),
        'units_json': json.dumps(units),
        'plan_templates_json': json.dumps(templates),
        'title': 'حاسبة الأسعار',
    }
    return render(request, 'payments/calculator.html', context)

# ─── Attachments ──────────────────────────────────────────────────────────────

from django.views.decorators.http import require_POST

@login_required
@require_POST
def add_attachment_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    
    title = request.POST.get('title')
    file = request.FILES.get('file')
    
    if title and file:
        ContractAttachment.objects.create(
            invoice=invoice,
            title=title,
            file=file,
            uploaded_by=request.user
        )
        messages.success(request, 'تم رفع المرفق بنجاح.')
    else:
        messages.error(request, 'يجب إدخال اسم المرفق واختيار ملف.')
        
    return redirect('invoice_detail', pk=invoice.pk)


# ─── Public & Print Views ─────────────────────────────────────────────────────

@login_required
def invoice_print_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    installments = invoice.installments.all().order_by('due_date')
    context = {'invoice': invoice, 'installments': installments}
    return render(request, 'payments/invoice_print.html', context)

def invoice_public_view(request, token):
    from django.core.signing import Signer, BadSignature
    signer = Signer()
    try:
        pk = signer.unsign(token)
    except BadSignature:
        return render(request, '404.html', {'error': 'رابط العقد غير صالح أو منتهي الصلاحية.'}, status=404)
    
    invoice = get_object_or_404(Invoice.objects.select_related(
        'lead', 'unit', 'unit__project'
    ), pk=pk)
    installments = invoice.installments.all().order_by('due_date')
    context = {'invoice': invoice, 'installments': installments}
    return render(request, 'payments/invoice_public.html', context)

# ─── Editing Views ────────────────────────────────────────────────────────────

@login_required
@require_POST
def edit_invoice_status_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    from .forms import InvoiceEditStatusForm
    form = InvoiceEditStatusForm(request.POST, instance=invoice)
    if form.is_valid():
        old_status = invoice.status
        new_status = form.cleaned_data['status']
        form.save()
        
        # If status changed from draft to active, reserve unit
        if old_status == 'draft' and new_status == 'active':
            _mark_unit_sold(invoice.unit)
            
        messages.success(request, 'تم تحديث حالة العقد بنجاح.')
    else:
        messages.error(request, 'فشل تحديث حالة العقد.')
    return redirect('invoice_detail', pk=invoice.pk)


@login_required
def edit_installments_view(request, pk):
    if not (getattr(request.user.profile, 'is_manager', False) or getattr(request.user.profile, 'is_admin', False)):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("غير مصرح لك بتعديل جدول الأقساط.")

    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    from .forms import InstallmentFormSet
    
    if request.method == 'POST':
        formset = InstallmentFormSet(request.POST, queryset=invoice.installments.all())
        if formset.is_valid():
            instances = formset.save(commit=False)
            for instance in instances:
                instance.invoice = invoice
                instance.save()
            for obj in formset.deleted_objects:
                obj.delete()
                
            invoice.recalculate_paid()
            
            InvoiceLog.objects.create(
                invoice=invoice,
                action='installment_edit',
                description='تم تعديل جدول الأقساط يدوياً (تغيير تواريخ أو قيم أو حذف/إضافة أقساط).',
                created_by=request.user
            )
            
            messages.success(request, 'تم تحديث جدول الأقساط بنجاح.')
            return redirect('invoice_detail', pk=invoice.pk)
    else:
        formset = InstallmentFormSet(queryset=invoice.installments.all())

    context = {
        'invoice': invoice,
        'formset': formset,
    }
    return render(request, 'payments/edit_installments.html', context)


# ─── Automated PDF Quotations & Smart Brochures ───────────────────────────────

from apps.leads.models import Lead
from django.http import HttpResponse
from django.template.loader import render_to_string
from .quotation_service import (
    calculate_quotation_data,
    generate_quotation_token,
    decode_quotation_token,
    render_html_to_pdf,
    generate_native_quotation_pdf,
    generate_exact_html_pdf,
)


@login_required
def unit_quotation_builder_view(request, unit_id):
    """Interactive Quotation Builder: Select parameters, calculate plan, preview & export."""
    unit = get_object_or_404(
        Unit.objects.select_related('project', 'unit_type', 'status'),
        pk=unit_id
    )

    lead_id = request.GET.get('lead')
    selected_lead = None
    if lead_id:
        selected_lead = Lead.objects.filter(pk=lead_id).first()

    payment_plans = PaymentPlanTemplate.objects.filter(project=unit.project, is_active=True)

    # Initial default calculation
    default_down_payment_pct = 10
    default_years = 5
    default_interval = 3

    if payment_plans.exists():
        first_plan = payment_plans.first()
        if first_plan.down_payment_type == 'percentage':
            default_down_payment_pct = float(first_plan.down_payment_value)
        default_years = (first_plan.num_installments * first_plan.installment_interval_months) // 12 or 5
        default_interval = first_plan.installment_interval_months

    context = {
        'unit': unit,
        'selected_lead': selected_lead,
        'payment_plans': payment_plans,
        'default_down_payment_pct': default_down_payment_pct,
        'default_years': default_years,
        'default_interval': default_interval,
        'title': f'تخصيص عرض سعر - وحدة {unit.unit_number}',
    }
    return render(request, 'payments/quotation_builder.html', context)


@login_required
def unit_quotation_sheet_view(request, unit_id):
    """Full luxury A4 printable quotation sheet and smart brochure."""
    unit = get_object_or_404(
        Unit.objects.select_related('project', 'unit_type', 'status'),
        pk=unit_id
    )

    lead_id = request.GET.get('lead')
    lead = Lead.objects.filter(pk=lead_id).first() if lead_id else None

    down_payment_pct = request.GET.get('down_payment_pct', 10)
    years = request.GET.get('years', 5)
    interval_months = request.GET.get('interval_months', 3)
    discount_pct = request.GET.get('discount_pct', 0)
    maintenance_pct = request.GET.get('maintenance_pct', 8)
    delivery_payment_pct = request.GET.get('delivery_payment_pct', 0)
    start_date = request.GET.get('start_date')
    notes = request.GET.get('notes', '')

    quotation = calculate_quotation_data(
        unit=unit,
        lead=lead,
        down_payment_pct=down_payment_pct,
        years=years,
        interval_months=interval_months,
        discount_pct=discount_pct,
        maintenance_pct=maintenance_pct,
        delivery_payment_pct=delivery_payment_pct,
        start_date=start_date,
        notes=notes,
    )

    # Generate public token
    params = {
        'dp': float(quotation['down_payment_pct']),
        'y': int(quotation['years']),
        'im': int(quotation['interval_months']),
        'dc': float(quotation['discount_pct']),
        'm': float(quotation['maintenance_pct']),
        'del': float(quotation['delivery_payment_pct']),
        'n': notes,
    }
    token = generate_quotation_token(unit.pk, lead.pk if lead else None, params)
    share_url = request.build_absolute_uri(reverse('unit_quotation_public', kwargs={'token': token}))

    # Prefilled WhatsApp message
    lead_name = lead.full_name if lead else 'عزيزي العميل'
    unit_info = f"الوحدة {unit.unit_number} بمشروع {unit.project.name}"
    wa_msg = (
        f"مرحباً {lead_name}، يسعدنا مشاركة عرض السعر والبروشور الخاص بـ {unit_info}:\n\n"
        f"💰 إجمالي السعر: {int(quotation['net_price']):,} ج.م\n"
        f"💵 المقدم ({int(quotation['down_payment_pct'])}%): {int(quotation['down_payment_amount']):,} ج.م\n"
        f"📅 القسط ({quotation['interval_label']}): {int(quotation['installment_amount']):,} ج.م لمدة {quotation['years']} سنوات\n\n"
        f"📄 تفاصيل وجدول السداد الكامل عبر الرابط:\n{share_url}"
    )

    context = {
        'quotation': quotation,
        'unit': unit,
        'lead': lead,
        'share_url': share_url,
        'whatsapp_message': wa_msg,
        'is_public': False,
        'agent': request.user,
    }
    return render(request, 'payments/quotation_sheet.html', context)


@login_required
def unit_quotation_pdf_download_view(request, unit_id):
    """Generates and downloads binary PDF of the quotation sheet."""
    unit = get_object_or_404(
        Unit.objects.select_related('project', 'unit_type', 'status'),
        pk=unit_id
    )

    lead_id = request.GET.get('lead')
    lead = Lead.objects.filter(pk=lead_id).first() if lead_id else None

    down_payment_pct = request.GET.get('down_payment_pct', 10)
    years = request.GET.get('years', 5)
    interval_months = request.GET.get('interval_months', 3)
    discount_pct = request.GET.get('discount_pct', 0)
    maintenance_pct = request.GET.get('maintenance_pct', 8)
    delivery_payment_pct = request.GET.get('delivery_payment_pct', 0)
    start_date = request.GET.get('start_date')
    notes = request.GET.get('notes', '')

    quotation = calculate_quotation_data(
        unit=unit,
        lead=lead,
        down_payment_pct=down_payment_pct,
        years=years,
        interval_months=interval_months,
        discount_pct=discount_pct,
        maintenance_pct=maintenance_pct,
        delivery_payment_pct=delivery_payment_pct,
        start_date=start_date,
        notes=notes,
    )

    try:
        pdf_bytes = generate_exact_html_pdf(quotation, unit, lead=lead, agent=request.user, request=request)
    except Exception:
        pdf_bytes = generate_native_quotation_pdf(quotation, lead=lead, agent=request.user)

    if not pdf_bytes:
        # Fallback: redirect to printable HTML view
        messages.warning(request, 'يمكنك استخدام خيار الطباعة المباشرة من المتصفح لحفظ الملف كـ PDF.')
        return redirect(f'/payments/quotations/{unit.pk}/sheet/?' + request.GET.urlencode())

    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    filename = f"Quotation-{unit.project.name}-{unit.unit_number}.pdf".replace(' ', '_')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def unit_quotation_public_view(request, token):
    """Public tokenized view for clients & external brokers without login."""
    data = decode_quotation_token(token)
    if not data:
        return render(request, '404.html', {'error': 'رابط عرض السعر غير صالح أو منتهي الصلاحية.'}, status=404)

    unit = get_object_or_404(
        Unit.objects.select_related('project', 'unit_type', 'status'),
        pk=data.get('u')
    )

    lead_id = data.get('l')
    lead = Lead.objects.filter(pk=lead_id).first() if lead_id else None
    params = data.get('p', {})

    quotation = calculate_quotation_data(
        unit=unit,
        lead=lead,
        down_payment_pct=params.get('dp', 10),
        years=params.get('y', 5),
        interval_months=params.get('im', 3),
        discount_pct=params.get('dc', 0),
        maintenance_pct=params.get('m', 8),
        delivery_payment_pct=params.get('del', 0),
        notes=params.get('n', ''),
    )

    context = {
        'quotation': quotation,
        'unit': unit,
        'lead': lead,
        'agent': None,
        'is_public': True,
        'share_url': request.build_absolute_uri(),
        'whatsapp_message': '',
    }
    return render(request, 'payments/quotation_sheet.html', context)


# ─── Official Legal Contract Generator & Templates Views (PAY-01) ─────────────
import json
from django.core.signing import Signer, BadSignature
from .models import ContractTemplate, ContractClause, GeneratedContract
from .forms import ContractTemplateForm, ContractClauseFormSet
from .services.contract_engine import ContractEngine

signer = Signer(salt='aqar-legal-contract-salt')


@login_required
def contract_template_list_view(request):
    """استعراض وإدارة قوالب العقود الرسمية"""
    templates = ContractTemplate.objects.select_related('project').prefetch_related('clauses').all()
    # If no template exists, create default template
    if not templates.exists():
        ContractEngine.seed_standard_template()
        templates = ContractTemplate.objects.select_related('project').prefetch_related('clauses').all()

    context = {
        'templates': templates,
        'title': 'نماذج وقوالب العقود الرسمية',
    }
    return render(request, 'payments/contracts/template_list.html', context)


@login_required
def contract_template_create_view(request):
    """إنشاء قالب عقد قانوني جديد"""
    if request.method == 'POST':
        form = ContractTemplateForm(request.POST, request.FILES)
        formset = ContractClauseFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            template = form.save(commit=False)
            template.created_by = request.user
            template.save()
            formset.instance = template
            formset.save()
            messages.success(request, f'تم إنشاء قالب العقد "{template.name}" بنجاح.')
            return redirect('contract_template_list')
    else:
        form = ContractTemplateForm()
        formset = ContractClauseFormSet()

    context = {
        'form': form,
        'formset': formset,
        'placeholders_catalog': ContractEngine.PLACEHOLDERS_CATALOG,
        'title': 'إنشاء قالب عقد جديد',
    }
    return render(request, 'payments/contracts/template_form.html', context)


@login_required
def contract_template_edit_view(request, pk):
    """تعديل قالب العقد وتصميمه وبنوده"""
    template = get_object_or_404(ContractTemplate, pk=pk)
    if request.method == 'POST':
        form = ContractTemplateForm(request.POST, request.FILES, instance=template)
        formset = ContractClauseFormSet(request.POST, instance=template)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, f'تم تحديث قالب العقد "{template.name}" بنجاح.')
            return redirect('contract_template_list')
    else:
        form = ContractTemplateForm(instance=template)
        formset = ContractClauseFormSet(instance=template)

    context = {
        'form': form,
        'formset': formset,
        'template': template,
        'placeholders_catalog': ContractEngine.PLACEHOLDERS_CATALOG,
        'title': f'تعديل قالب: {template.name}',
    }
    return render(request, 'payments/contracts/template_form.html', context)


@login_required
@require_POST
def contract_template_delete_view(request, pk):
    """حذف قالب عقد"""
    template = get_object_or_404(ContractTemplate, pk=pk)
    name = template.name
    template.delete()
    messages.success(request, f'تم حذف قالب العقد "{name}" بنجاح.')
    return redirect('contract_template_list')


@login_required
@require_POST
def contract_template_set_default_view(request, pk):
    """تعيين القالب كافتراضي للنظام"""
    template = get_object_or_404(ContractTemplate, pk=pk)
    template.is_default = True
    template.save()
    messages.success(request, f'تم تعيين "{template.name}" كقالب افتراضي للنظام.')
    return redirect('contract_template_list')


@login_required
@require_POST
def contract_template_duplicate_view(request, pk):
    """استنساخ قالب عقد قائم مع كافة بنوده وتصميمه"""
    source = get_object_or_404(ContractTemplate, pk=pk)
    clauses = source.clauses.all()
    
    new_template = ContractTemplate.objects.create(
        name=f"نسخة من {source.name}",
        template_type=source.template_type,
        project=source.project,
        is_default=False,
        is_active=True,
        title=source.title,
        preamble=source.preamble,
        closing_statement=source.closing_statement,
        signature_section_type=source.signature_section_type,
        page_size=source.page_size,
        page_orientation=source.page_orientation,
        font_family=source.font_family,
        font_size=source.font_size,
        primary_color=source.primary_color,
        secondary_color=source.secondary_color,
        border_style=source.border_style,
        margin_top_mm=source.margin_top_mm,
        margin_bottom_mm=source.margin_bottom_mm,
        margin_left_mm=source.margin_left_mm,
        margin_right_mm=source.margin_right_mm,
        show_header=source.show_header,
        header_text_right=source.header_text_right,
        header_text_left=source.header_text_left,
        show_footer=source.show_footer,
        footer_text=source.footer_text,
        show_page_number=source.show_page_number,
        watermark_text=source.watermark_text,
        watermark_opacity=source.watermark_opacity,
        created_by=request.user,
    )
    for c in clauses:
        ContractClause.objects.create(
            template=new_template,
            clause_number_label=c.clause_number_label,
            title=c.title,
            body=c.body,
            order=c.order,
            is_mandatory=c.is_mandatory,
        )
    messages.success(request, f'تم استنساخ القالب بنجاح باسم "{new_template.name}".')
    return redirect('contract_template_edit', pk=new_template.pk)


@login_required
@xframe_options_exempt
def contract_template_preview_view(request, pk):
    """معاينة حية لتصميم القالب ببيانات افتراضية وتجريبية"""
    template = get_object_or_404(ContractTemplate, pk=pk)
    # Build dummy invoice context
    dummy_invoice = Invoice.objects.select_related('lead', 'unit', 'unit__project').first()
    if dummy_invoice:
        contract_data = ContractEngine.render_contract(dummy_invoice, template=template)
    else:
        # Static mock placeholders if no invoice exists
        mock_placeholders = {
            '{company_name}': 'شركة صروح العقارية للتطوير والاستثمار',
            '{company_cr}': '1010987654',
            '{company_tax_card}': '300-450-890',
            '{company_address}': 'القاهرة الجديدة، التجمع الخامس، مبنى رقم 12',
            '{company_representative}': 'م/ أحمد خالد',
            '{company_representative_title}': 'رئيس مجلس الإدارة',
            '{lead_name}': 'أحمد محمد عبد الله',
            '{lead_national_id}': '29001010101234',
            '{lead_phone}': '01001234567',
            '{lead_address}': 'مدينة نصر، القاهرة',
            '{lead_nationality}': 'مصري',
            '{unit_number}': 'A-102',
            '{project_name}': 'كمبوند الروضة هايتس',
            '{project_location}': 'التجمع الخامس - القاهرة الجديدة',
            '{unit_type}': 'شقة سكنية فاخرة',
            '{unit_area}': '185',
            '{floor}': 'الأول',
            '{building_number}': '12',
            '{unit_specs}': 'نصف تشطيب - شامل حصة بالجراج والمصعد',
            '{delivery_date}': '2027/12/31',
            '{unit_price}': '3,500,000 ج.م',
            '{unit_price_words}': 'فقط ثلاثة ملايين وخمسمائة ألف جنيه مصري لا غير',
            '{discount_amount}': '0 ج.م',
            '{total_amount}': '3,500,000 ج.م',
            '{total_amount_words}': 'فقط ثلاثة ملايين وخمسمائة ألف جنيه مصري لا غير',
            '{down_payment}': '350,000 ج.م',
            '{down_payment_words}': 'فقط ثلاثمائة وخمسون ألف جنيه مصري لا غير',
            '{installments_count}': '20',
            '{currency_symbol}': 'ج.م',
            '{contract_number}': 'INV-2026-0099',
            '{contract_date}': timezone.now().strftime('%Y/%m/%d'),
            '{contract_date_day}': 'الخميس',
            '{today_date}': timezone.now().strftime('%Y/%m/%d'),
            '{installments_table}': """
                <table class="table-contract-installments" style="width:100%; border-collapse:collapse; font-size:12px; border:1px solid #cbd5e1;">
                    <thead>
                        <tr style="background-color:#f1f5f9;">
                            <th style="padding:6px; border:1px solid #cbd5e1;">م</th>
                            <th style="padding:6px; border:1px solid #cbd5e1;">بيان القسط</th>
                            <th style="padding:6px; border:1px solid #cbd5e1;">تاريخ الاستحقاق</th>
                            <th style="padding:6px; border:1px solid #cbd5e1;">القيمة</th>
                            <th style="padding:6px; border:1px solid #cbd5e1;">المبلغ بالحروف</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr><td style="text-align:center;">1</td><td>قسط ربع سنوي 1</td><td style="text-align:center;">2026/06/01</td><td style="text-align:center; font-weight:bold;">157,500 ج.م</td><td>مائة وسبعة وخمسون ألفاً وخمسمائة جنيه</td></tr>
                        <tr><td style="text-align:center;">2</td><td>قسط ربع سنوي 2</td><td style="text-align:center;">2026/09/01</td><td style="text-align:center; font-weight:bold;">157,500 ج.م</td><td>مائة وسبعة وخمسون ألفاً وخمسمائة جنيه</td></tr>
                        <tr><td style="text-align:center;">3</td><td>قسط ربع سنوي 3</td><td style="text-align:center;">2026/12/01</td><td style="text-align:center; font-weight:bold;">157,500 ج.م</td><td>مائة وسبعة وخمسون ألفاً وخمسمائة جنيه</td></tr>
                    </tbody>
                </table>
            """,
        }
        mock_unwrapped = {}
        for k, v in mock_placeholders.items():
            if k.startswith('{') and k.endswith('}'):
                mock_unwrapped[k[1:-1]] = v
        mock_placeholders.update(mock_unwrapped)

        rendered_clauses = []
        for c in template.clauses.filter(is_mandatory=True).order_by('order', 'id'):
            rendered_clauses.append({
                'id': c.id,
                'label': ContractEngine.replace_placeholders(c.clause_number_label, mock_placeholders),
                'title': ContractEngine.replace_placeholders(c.title, mock_placeholders),
                'body': ContractEngine.replace_placeholders(c.body, mock_placeholders),
                'raw_body': c.body,
                'order': c.order,
            })
        contract_data = {
            'template': template,
            'invoice': None,
            'placeholders': mock_placeholders,
            'title': ContractEngine.replace_placeholders(template.title, mock_placeholders),
            'preamble': ContractEngine.replace_placeholders(template.preamble, mock_placeholders),
            'clauses': rendered_clauses,
            'closing': ContractEngine.replace_placeholders(template.closing_statement, mock_placeholders),
            'header_right': ContractEngine.replace_placeholders(template.header_text_right, mock_placeholders),
            'header_left': ContractEngine.replace_placeholders(template.header_text_left, mock_placeholders),
            'footer': ContractEngine.replace_placeholders(template.footer_text, mock_placeholders),
            'watermark': ContractEngine.replace_placeholders(template.watermark_text, mock_placeholders),
            'today': timezone.now().date(),
        }

    context = {
        'data': contract_data,
        'template': template,
        'is_preview_mode': True,
    }
    return render(request, 'payments/contracts/contract_paper_preview.html', context)


@login_required
def contract_generate_view(request, pk):
    """توليد ومعاينة وتحرير عقد البيع الرسمي لعملية بيع / فاتورة محددة"""
    invoice = get_object_or_404(_get_invoice_queryset(request.user).select_related(
        'lead', 'unit', 'unit__project', 'unit__unit_type', 'payment_plan'
    ), pk=pk)

    template_id = request.GET.get('template_id')
    if template_id:
        template = get_object_or_404(ContractTemplate, pk=template_id, is_active=True)
    else:
        # Check project specific template or default
        template = ContractTemplate.objects.filter(project=invoice.unit.project, is_active=True).first() if invoice.unit else None
        if not template:
            template = ContractEngine.get_or_create_default_template()

    templates_list = ContractTemplate.objects.filter(is_active=True).order_by('-is_default', 'name')

    # Handle POST saving / custom overrides
    custom_overrides = None
    if request.method == 'POST':
        action = request.POST.get('action')
        custom_clauses_data = {}
        for key, val in request.POST.items():
            if key.startswith('clause_body_'):
                cid = key.replace('clause_body_', '')
                custom_clauses_data[cid] = {'body': val}

        if action == 'save_legal_parties':
            parties_form = InvoiceLegalPartiesForm(request.POST, instance=invoice)
            if parties_form.is_valid():
                parties_form.save()
                messages.success(request, 'تم تحديث بيانات أطراف التعاقد والرقم القومي بنجاح.')
                return redirect('contract_generate', pk=invoice.pk)

        if action == 'save_snapshot':
            contract_data = ContractEngine.render_contract(invoice, template=template, custom_clauses_override=custom_clauses_data)
            rendered_html = render_to_string('payments/contracts/contract_paper_preview.html', {
                'data': contract_data,
                'template': template,
                'invoice': invoice,
                'is_embed': True
            }, request=request)

            generated = GeneratedContract.objects.create(
                invoice=invoice,
                template=template,
                contract_title=f"عقد بيع {invoice.invoice_number}",
                custom_clauses_snapshot=custom_clauses_data,
                rendered_html=rendered_html,
                generated_by=request.user,
                status='ready',
            )
            messages.success(request, f'تم حفظ النسخة المعتمدة من العقد في الأرشيف (إصدار {generated.version}).')
            return redirect('contract_generate', pk=invoice.pk)

        custom_overrides = custom_clauses_data

    contract_data = ContractEngine.render_contract(invoice, template=template, custom_clauses_override=custom_overrides)
    public_token = signer.sign(str(invoice.pk))
    public_url = request.build_absolute_uri(f"/contracts/public/legal/{public_token}/")

    whatsapp_text = (
        f"مرحباً أ/ {invoice.lead.full_name}،\n"
        f"يسعدنا إرسال نسخة عقد بيع وحدتكم رقم ({invoice.unit.unit_number if invoice.unit else ''}) "
        f"بمشروع ({invoice.unit.project.name if invoice.unit and invoice.unit.project else ''}).\n"
        f"يمكنكم الاطلاع على العقد من الرابط التالي:\n{public_url}"
    )

    parties_form = InvoiceLegalPartiesForm(instance=invoice)

    context = {
        'invoice': invoice,
        'template': template,
        'templates_list': templates_list,
        'data': contract_data,
        'parties_form': parties_form,
        'public_token': public_token,
        'public_url': public_url,
        'whatsapp_text': whatsapp_text,
        'title': f'عقد بيع رسمي | {invoice.invoice_number}',
    }
    return render(request, 'payments/contracts/contract_generator.html', context)


@login_required
def contract_pdf_download_view(request, pk):
    """توليد وتحميل ملف الـ PDF الرسمي للعقد"""
    invoice = get_object_or_404(_get_invoice_queryset(request.user).select_related(
        'lead', 'unit', 'unit__project'
    ), pk=pk)

    template_id = request.GET.get('template_id')
    template = ContractTemplate.objects.filter(pk=template_id).first() if template_id else None
    if not template:
        template = ContractEngine.get_or_create_default_template()

    contract_data = ContractEngine.render_contract(invoice, template=template)
    
    # Render printable HTML
    pdf_bytes = ContractEngine.generate_pdf({'data': contract_data, 'template': template, 'invoice': invoice}, request=request)
    if pdf_bytes:
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        filename = f"Contract_{invoice.invoice_number}_{invoice.lead.full_name}.pdf".replace(' ', '_')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
    else:
        # Fallback to direct print
        return redirect(f"/contracts/{invoice.pk}/contract/?template_id={template.pk}&autoprint=true")


@xframe_options_exempt
def contract_public_legal_view(request, token):
    """رابط المعاينة العام والآمن للعميل برقم التوكن"""
    try:
        pk = signer.unsign(token)
    except BadSignature:
        return render(request, '404.html', {'error': 'رابط العقد غير صالح أو منتهي الصلاحية.'}, status=404)

    invoice = get_object_or_404(Invoice.objects.select_related(
        'lead', 'unit', 'unit__project'
    ), pk=pk)

    template = ContractTemplate.objects.filter(project=invoice.unit.project, is_active=True).first() if invoice.unit else None
    if not template:
        template = ContractEngine.get_or_create_default_template()

    contract_data = ContractEngine.render_contract(invoice, template=template)

    context = {
        'invoice': invoice,
        'template': template,
        'data': contract_data,
        'is_public_client_view': True,
        'title': f'عقد بيع | {invoice.invoice_number}',
    }
    return render(request, 'payments/contracts/contract_paper_preview.html', context)



