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
from django.utils import timezone

from .models import (
    Invoice, Installment, InstallmentPayment, PaymentPlanTemplate,
    Payment, PaymentStatus,
)
from .forms import (
    InvoiceCreateForm, RecordPaymentForm, CashSettlementForm,
    TransferInvoiceForm, PaymentForm,
)
from apps.projects.models import Unit, UnitStatus


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _get_invoice_queryset(user):
    qs = Invoice.objects.select_related(
        'lead', 'unit', 'unit__project', 'unit__unit_type', 'unit__status',
        'payment_plan', 'created_by', 'original_lead',
    )
    if getattr(user.profile, 'is_manager', False) or getattr(user.profile, 'is_admin', False):
        return qs
    return qs.filter(lead__assigned_to=user)


# ─── Invoice List ─────────────────────────────────────────────────────────────

@login_required
def invoice_list_view(request):
    invoices = _get_invoice_queryset(request.user)

    # Filters
    status_filter = request.GET.get('status', '')
    if status_filter:
        invoices = invoices.filter(status=status_filter)

    search = request.GET.get('search', '')
    if search:
        invoices = invoices.filter(
            Q(lead__full_name__icontains=search) |
            Q(invoice_number__icontains=search) |
            Q(unit__unit_number__icontains=search)
        )

    # KPIs
    all_invoices = _get_invoice_queryset(request.user).exclude(status='cancelled')
    total_collected = all_invoices.aggregate(t=Sum('paid_amount'))['t'] or 0
    total_remaining = (all_invoices.aggregate(t=Sum('total_amount'))['t'] or 0) - total_collected

    today = timezone.now().date()
    overdue_installments = Installment.objects.filter(
        invoice__in=all_invoices.filter(status='active'),
        status__in=['pending', 'partial'],
        due_date__lt=today,
    )
    total_overdue = overdue_installments.aggregate(
        t=Sum('amount')
    )['t'] or 0
    total_overdue_paid = overdue_installments.aggregate(
        t=Sum('paid_amount')
    )['t'] or 0
    total_overdue = total_overdue - total_overdue_paid

    paginator = Paginator(invoices, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'invoices': page_obj,
        'page_obj': page_obj,
        'status_filter': status_filter,
        'search': search,
        'total_collected': total_collected,
        'total_remaining': total_remaining,
        'total_overdue': total_overdue,
        'status_choices': Invoice._meta.get_field('status').choices,
    }
    return render(request, 'payments/invoice_list.html', context)


# ─── Invoice Detail ───────────────────────────────────────────────────────────

@login_required
def invoice_detail_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    installments = invoice.installments.all().prefetch_related('payment_records')

    # Payment form for modal
    pay_form = RecordPaymentForm()
    transfer_form = TransferInvoiceForm()
    settlement_form = CashSettlementForm(initial={'payment_date': timezone.now().date()})

    context = {
        'invoice': invoice,
        'installments': installments,
        'pay_form': pay_form,
        'transfer_form': transfer_form,
        'settlement_form': settlement_form,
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
            invoice.status = 'active'
            invoice.created_by = request.user

            # Save markup & interest from POST (populated from calculator)
            invoice.markup_type = request.POST.get('markup_type', 'fixed')
            invoice.markup_value = Decimal(request.POST.get('markup_value', '0') or '0')
            invoice.interest_rate = Decimal(request.POST.get('interest_rate', '0') or '0')

            invoice.save()

            # Generate installments
            if payment_method_choice == 'cash':
                _create_cash_installment(invoice)
            elif payment_method_choice == 'template' and invoice.payment_plan:
                _create_template_installments(invoice)
            else:
                # Manual — installments added via separate form/AJAX
                _create_manual_installments(request, invoice)

            # Update unit status to Reserved/Sold
            _mark_unit_sold(invoice.unit)

            messages.success(request, f'تم إنشاء الفاتورة {invoice.invoice_number} بنجاح.')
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
            initial['unit_price'] = price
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
        )
    )
    # Convert Decimal to float for JSON
    for t in templates:
        t['down_payment_value'] = float(t['down_payment_value'])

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
        due_date=timezone.now().date(),
    )


def _create_template_installments(invoice):
    """Auto-generate installments from a payment plan template with interest."""
    plan = invoice.payment_plan
    total = int(invoice.total_amount)

    # Down payment
    down_amount = int(plan.calculate_down_payment(total))
    Installment.objects.create(
        invoice=invoice,
        installment_number=0,
        label='مقدم حجز',
        amount=down_amount,
        due_date=timezone.now().date(),
    )

    # Remaining after down payment
    remaining = total - down_amount

    # Calculate Simple Interest
    interest_rate = invoice.interest_rate or plan.interest_rate or Decimal('0')
    total_months = plan.num_installments * plan.installment_interval_months
    interest_amount = int(
        remaining * interest_rate / Decimal('100') * Decimal(total_months) / Decimal('12')
    )
    total_with_interest = remaining + interest_amount

    # Save interest on invoice
    invoice.interest_amount = interest_amount
    invoice.save(update_fields=['interest_amount', 'updated_at'])

    # Installment amount
    installment_amount = int(total_with_interest / plan.num_installments) if plan.num_installments > 0 else total_with_interest

    for i in range(1, plan.num_installments + 1):
        due = timezone.now().date() + relativedelta(months=plan.installment_interval_months * i)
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

        messages.success(request, f'تم تسجيل دفعة {payment.amount} بنجاح.')
    else:
        messages.error(request, 'خطأ في البيانات المدخلة.')

    return redirect('invoice_detail', pk=installment.invoice.pk)


# ─── Cash Settlement ──────────────────────────────────────────────────────────

@login_required
@require_POST
def cash_settlement_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    form = CashSettlementForm(request.POST)

    if form.is_valid():
        remaining_installments = invoice.installments.filter(status__in=['pending', 'partial', 'overdue'])
        total_remaining = sum(inst.remaining for inst in remaining_installments)

        # Apply discount
        discount_type = form.cleaned_data['discount_type']
        discount_value = form.cleaned_data['discount_value']
        if discount_type == 'percentage':
            settlement_amount = total_remaining * (1 - discount_value / Decimal('100'))
        else:
            settlement_amount = total_remaining - discount_value

        if settlement_amount < 0:
            settlement_amount = Decimal('0')

        # Mark all remaining installments as paid
        payment_date = form.cleaned_data['payment_date']
        payment_method = form.cleaned_data['payment_method']
        receipt = form.cleaned_data.get('receipt_number', '')
        notes = form.cleaned_data.get('notes', '')

        for inst in remaining_installments:
            pay_amount = inst.remaining
            InstallmentPayment.objects.create(
                installment=inst,
                amount=pay_amount,
                payment_method=payment_method,
                payment_date=payment_date,
                receipt_number=receipt,
                notes=f'تسوية كاش — خصم {discount_value}{"%" if discount_type == "percentage" else " ج.م"}. {notes}',
                created_by=request.user,
            )
            inst.paid_amount = inst.amount
            inst.status = 'paid'
            inst.paid_date = payment_date
            inst.save()

        invoice.recalculate_paid()
        messages.success(request, f'تمت التسوية الكاش بنجاح. المبلغ المدفوع: {settlement_amount}')

    return redirect('invoice_detail', pk=invoice.pk)


# ─── Cancel Invoice ───────────────────────────────────────────────────────────

@login_required
@require_POST
def cancel_invoice_view(request, pk):
    invoice = get_object_or_404(_get_invoice_queryset(request.user), pk=pk)
    reason = request.POST.get('cancellation_reason', '')

    if not reason:
        messages.error(request, 'يجب إدخال سبب الإلغاء.')
        return redirect('invoice_detail', pk=invoice.pk)

    if invoice.status == 'completed':
        messages.error(request, 'لا يمكن إلغاء فاتورة مكتملة. يجب عمل استرداد أولاً.')
        return redirect('invoice_detail', pk=invoice.pk)

    invoice.status = 'cancelled'
    invoice.cancellation_reason = reason
    invoice.save(update_fields=['status', 'cancellation_reason', 'updated_at'])

    # Return unit to Available
    available_status = UnitStatus.objects.filter(name='Available').first()
    if available_status:
        invoice.unit.status = available_status
        invoice.unit.save(update_fields=['status', 'updated_at'])

    messages.success(request, f'تم إلغاء الفاتورة {invoice.invoice_number} وإرجاع الوحدة للبيع.')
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
            notes=f'تنازل من الفاتورة {invoice.invoice_number}. {notes}',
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
                         f'تم التنازل عن الفاتورة {invoice.invoice_number} '
                         f'إلى {new_lead.full_name} (فاتورة جديدة: {new_invoice.invoice_number})')
        return redirect('invoice_detail', pk=new_invoice.pk)

    messages.error(request, 'خطأ في بيانات التنازل.')
    return redirect('invoice_detail', pk=invoice.pk)


# ─── Installment Collection View ──────────────────────────────────────────────

@login_required
def installment_collection_view(request):
    today = timezone.now().date()
    base_qs = Installment.objects.filter(
        invoice__status='active',
    ).select_related('invoice', 'invoice__lead', 'invoice__unit', 'invoice__unit__project')

    if not (getattr(request.user.profile, 'is_manager', False) or getattr(request.user.profile, 'is_admin', False)):
        base_qs = base_qs.filter(invoice__lead__assigned_to=request.user)

    # Tabs
    tab = request.GET.get('tab', 'overdue')
    if tab == 'overdue':
        installments = base_qs.filter(
            status__in=['pending', 'partial'], due_date__lt=today
        ).order_by('due_date')
    elif tab == 'today':
        installments = base_qs.filter(
            status__in=['pending', 'partial'], due_date=today
        ).order_by('due_date')
    elif tab == 'week':
        week_end = today + timedelta(days=7)
        installments = base_qs.filter(
            status__in=['pending', 'partial'],
            due_date__gte=today, due_date__lte=week_end
        ).order_by('due_date')
    elif tab == 'upcoming':
        installments = base_qs.filter(
            status__in=['pending', 'partial'], due_date__gt=today
        ).order_by('due_date')
    else:
        installments = base_qs.filter(status__in=['pending', 'partial']).order_by('due_date')

    # Counts for tabs
    overdue_count = base_qs.filter(status__in=['pending', 'partial'], due_date__lt=today).count()
    today_count = base_qs.filter(status__in=['pending', 'partial'], due_date=today).count()
    week_count = base_qs.filter(
        status__in=['pending', 'partial'],
        due_date__gte=today, due_date__lte=today + timedelta(days=7)
    ).count()

    paginator = Paginator(installments, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'installments': page_obj,
        'page_obj': page_obj,
        'tab': tab,
        'overdue_count': overdue_count,
        'today_count': today_count,
        'week_count': week_count,
        'pay_form': RecordPaymentForm(),
    }
    return render(request, 'payments/installment_collection.html', context)


# ─── API: Get payment plans for a project ─────────────────────────────────────

@login_required
def api_project_plans(request, project_id):
    """AJAX: Return payment plan templates for a specific project."""
    plans = PaymentPlanTemplate.objects.filter(
        project_id=project_id, is_active=True
    ).values(
        'id', 'name_ar', 'down_payment_type', 'down_payment_value',
        'num_installments', 'installment_interval_months',
    )
    data = []
    for p in plans:
        p['down_payment_value'] = float(p['down_payment_value'])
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
        'num_installments', 'installment_interval_months',
    ))
    for p in plans:
        p['down_payment_value'] = float(p['down_payment_value'])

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
        )
    )
    for t in templates:
        t['down_payment_value'] = float(t['down_payment_value'])

    context = {
        'projects_json': json.dumps(projects),
        'units_json': json.dumps(units),
        'plan_templates_json': json.dumps(templates),
        'title': 'حاسبة الأسعار',
    }
    return render(request, 'payments/calculator.html', context)

