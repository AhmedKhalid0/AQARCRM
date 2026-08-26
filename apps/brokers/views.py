from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum, Count
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.http import JsonResponse

from apps.accounts.permissions import has_role
from apps.projects.models import Unit, Project, UnitType
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.payments.models import Invoice
from .models import BrokerCompany, BrokerCommission
from .forms import BrokerCompanyForm, BrokerReferralLeadForm, BrokerCommissionPayForm
from apps.settings_app.decorators import require_module


@login_required
@require_module('commissions')
def broker_list_view(request):
    """قائمة شركات البروكرز والمسوقين مع إحصائيات الأداء"""
    if not has_role(request.user, ['admin', 'sales_manager', 'accountant']):
        messages.error(request, 'ليس لديك صلاحية الوصول لبيانات البروكرز.')
        return redirect('dashboard')

    qs = BrokerCompany.objects.all().order_by('name')

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(
            Q(name__icontains=search) |
            Q(contact_person__icontains=search) |
            Q(phone__icontains=search) |
            Q(email__icontains=search)
        )

    # Calculate overall broker stats
    total_brokers = BrokerCompany.objects.count()
    active_brokers = BrokerCompany.objects.filter(is_active=True).count()
    
    total_broker_sales = Invoice.objects.filter(
        lead__broker__isnull=False,
        status__in=['active', 'completed']
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0')

    pending_commissions = BrokerCommission.objects.filter(
        status='pending'
    ).aggregate(Sum('commission_amount'))['commission_amount__sum'] or Decimal('0')

    paid_commissions = BrokerCommission.objects.filter(
        status='paid'
    ).aggregate(Sum('commission_amount'))['commission_amount__sum'] or Decimal('0')

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'brokers': page_obj,
        'page_obj': page_obj,
        'search': search,
        'total_brokers': total_brokers,
        'active_brokers': active_brokers,
        'total_broker_sales': total_broker_sales,
        'pending_commissions': pending_commissions,
        'paid_commissions': paid_commissions,
    }
    return render(request, 'brokers/broker_list.html', context)


@login_required
def broker_detail_view(request, pk):
    """ملف شركة البروكر الشامل (العملاء، العقود، والعمولات)"""
    if not has_role(request.user, ['admin', 'sales_manager', 'accountant']):
        messages.error(request, 'ليس لديك صلاحية عرض بيانات البروكر.')
        return redirect('dashboard')

    broker = get_object_or_404(BrokerCompany, pk=pk)
    leads = Lead.objects.filter(broker=broker).select_related('assigned_to', 'current_stage').order_by('-created_at')
    invoices = Invoice.objects.filter(lead__broker=broker).select_related('lead', 'unit', 'unit__project').order_by('-created_at')
    commissions = BrokerCommission.objects.filter(broker=broker).select_related('invoice').order_by('-created_at')

    context = {
        'broker': broker,
        'leads': leads,
        'invoices': invoices,
        'commissions': commissions,
    }
    return render(request, 'brokers/broker_detail.html', context)


@login_required
def broker_create_view(request):
    """إضافة شركة بروكر جديدة"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية إضافة شركات بروكر.')
        return redirect('broker_list')

    if request.method == 'POST':
        form = BrokerCompanyForm(request.POST)
        if form.is_valid():
            broker = form.save(commit=False)
            broker.created_by = request.user
            broker.save()
            messages.success(request, f'تمت إضافة شركة البروكر "{broker.name}" بنجاح.')
            return redirect('broker_detail', pk=broker.pk)
    else:
        form = BrokerCompanyForm()

    return render(request, 'brokers/broker_form.html', {'form': form, 'title': 'إضافة شركة بروكر جديدة'})


@login_required
def broker_edit_view(request, pk):
    """تعديل بيانات شركة بروكر"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية تعديل بيانات البروكر.')
        return redirect('broker_list')

    broker = get_object_or_404(BrokerCompany, pk=pk)
    if request.method == 'POST':
        form = BrokerCompanyForm(request.POST, instance=broker)
        if form.is_valid():
            form.save()
            messages.success(request, f'تم تحديث بيانات شركة البروكر "{broker.name}" بنجاح.')
            return redirect('broker_detail', pk=broker.pk)
    else:
        form = BrokerCompanyForm(instance=broker)

    return render(request, 'brokers/broker_form.html', {'form': form, 'title': f'تعديل شركة: {broker.name}'})


@login_required
@require_POST
def broker_delete_view(request, pk):
    """حذف شركة بروكر"""
    if not has_role(request.user, ['admin']):
        messages.error(request, 'هذا الإجراء متاح فقط لمدير النظام.')
        return redirect('broker_list')

    broker = get_object_or_404(BrokerCompany, pk=pk)
    name = broker.name
    broker.delete()
    messages.success(request, f'تم حذف شركة البروكر "{name}" بنجاح.')
    return redirect('broker_list')


@login_required
def broker_commission_list_view(request):
    """سجل عمولات شركات البروكرز مع خيارات الاعتماد والصرف"""
    if not has_role(request.user, ['admin', 'sales_manager', 'accountant']):
        messages.error(request, 'ليس لديك صلاحية الوصول لسجل عمولات البروكرز.')
        return redirect('dashboard')

    qs = BrokerCommission.objects.select_related('broker', 'invoice', 'invoice__lead', 'invoice__unit', 'approved_by', 'paid_by')

    status_filter = request.GET.get('status', '')
    if status_filter:
        qs = qs.filter(status=status_filter)

    broker_filter = request.GET.get('broker', '')
    if broker_filter:
        qs = qs.filter(broker_id=broker_filter)

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(
            Q(broker__name__icontains=search) |
            Q(invoice__invoice_number__icontains=search) |
            Q(invoice__lead__full_name__icontains=search)
        )

    total_deal_amount = qs.aggregate(Sum('deal_amount'))['deal_amount__sum'] or Decimal('0')
    total_comm_amount = qs.aggregate(Sum('commission_amount'))['commission_amount__sum'] or Decimal('0')

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    brokers = BrokerCompany.objects.filter(is_active=True).order_by('name')

    context = {
        'commissions': page_obj,
        'page_obj': page_obj,
        'status_filter': status_filter,
        'broker_filter': broker_filter,
        'search': search,
        'brokers': brokers,
        'total_deal_amount': total_deal_amount,
        'total_comm_amount': total_comm_amount,
    }
    return render(request, 'brokers/broker_commission_list.html', context)


@login_required
@require_POST
def approve_broker_commission_view(request, pk):
    """اعتماد عمولة البروكر"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية اعتماد العمولات.')
        return redirect('broker_commission_list')

    comm = get_object_or_404(BrokerCommission, pk=pk)
    comm.status = 'approved'
    comm.approved_by = request.user
    comm.approved_at = timezone.now()
    comm.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])
    messages.success(request, f'تم اعتماد عمولة {comm.broker.name} لعقد #{comm.invoice.invoice_number} بنجاح.')
    return redirect(request.META.get('HTTP_REFERER', 'broker_commission_list'))


@login_required
@require_POST
def pay_broker_commission_view(request, pk):
    """تسجيل صرف وسداد عمولة البروكر"""
    if not has_role(request.user, ['admin', 'sales_manager', 'accountant']):
        messages.error(request, 'ليس لديك صلاحية تسجيل الصرف.')
        return redirect('broker_commission_list')

    comm = get_object_or_404(BrokerCommission, pk=pk)
    form = BrokerCommissionPayForm(request.POST)
    if form.is_valid():
        payment_ref = form.cleaned_data['payment_reference']
        notes = form.cleaned_data.get('notes', '')
        comm.status = 'paid'
        comm.paid_by = request.user
        comm.paid_at = timezone.now()
        comm.payment_reference = payment_ref
        if notes:
            comm.notes = (comm.notes + f"\n{notes}").strip()
        comm.save(update_fields=['status', 'paid_by', 'paid_at', 'payment_reference', 'notes', 'updated_at'])
        messages.success(request, f'تم تأكيد صرف عمولة {comm.broker.name} بسند رقم #{payment_ref}.')
    else:
        messages.error(request, 'يرجى إدخال رقم سند الصرف.')
    return redirect(request.META.get('HTTP_REFERER', 'broker_commission_list'))


# ─── Public Live Units Portal for Brokers ─────────────────────────────────────

def broker_public_portal_view(request, token):
    """بوابة عرض الوحدات المتاحة الحية لشركات البروكرز"""
    broker = get_object_or_404(BrokerCompany, access_token=token, is_active=True)

    # Only show available units
    units = Unit.objects.filter(
        is_active=True,
        status__name__iexact='Available'
    ).select_related('project', 'unit_type', 'status').prefetch_related('project__images')

    # Filters
    project_id = request.GET.get('project', '')
    if project_id:
        units = units.filter(project_id=project_id)

    unit_type_id = request.GET.get('unit_type', '')
    if unit_type_id:
        units = units.filter(unit_type_id=unit_type_id)

    min_price = request.GET.get('min_price', '')
    if min_price:
        units = units.filter(price__gte=min_price)

    max_price = request.GET.get('max_price', '')
    if max_price:
        units = units.filter(price__lte=max_price)

    bedrooms = request.GET.get('bedrooms', '')
    if bedrooms:
        units = units.filter(bedrooms=bedrooms)

    search = request.GET.get('search', '').strip()
    if search:
        units = units.filter(
            Q(unit_number__icontains=search) |
            Q(project__name__icontains=search) |
            Q(project__location__icontains=search)
        )

    total_available_units = units.count()

    paginator = Paginator(units, 18)
    page_obj = paginator.get_page(request.GET.get('page'))

    projects = Project.objects.filter(is_active=True).order_by('name')
    unit_types = UnitType.objects.filter(is_active=True).order_by('name_ar')

    referral_form = BrokerReferralLeadForm()

    context = {
        'broker': broker,
        'units': page_obj,
        'page_obj': page_obj,
        'total_available_units': total_available_units,
        'projects': projects,
        'unit_types': unit_types,
        'selected_project': project_id,
        'selected_unit_type': unit_type_id,
        'min_price': min_price,
        'max_price': max_price,
        'bedrooms': bedrooms,
        'search': search,
        'referral_form': referral_form,
    }
    return render(request, 'brokers/public_portal.html', context)


@require_POST
def broker_submit_lead_view(request, token):
    """استقبال وإدراج العميل المحال من بوابة البروكر العامة"""
    broker = get_object_or_404(BrokerCompany, access_token=token, is_active=True)
    form = BrokerReferralLeadForm(request.POST)

    if form.is_valid():
        full_name = form.cleaned_data['full_name']
        phone = form.cleaned_data['phone']
        email = form.cleaned_data.get('email', '')
        unit_id = form.cleaned_data.get('unit_id')
        notes = form.cleaned_data.get('notes', '')

        # Source
        source, _ = LeadSource.objects.get_or_create(
            name='broker',
            defaults={'name_ar': 'بروكر / وسيط خارجي'}
        )

        # Default Stage
        initial_stage = Stage.objects.order_by('order').first()

        selected_unit = None
        if unit_id:
            selected_unit = Unit.objects.filter(pk=unit_id).first()

        lead_notes = f"عميل محال عبر شركة البروكر: {broker.name} ({broker.contact_person} - {broker.phone})"
        if notes:
            lead_notes += f"\nملاحظات البروكر: {notes}"
        if selected_unit:
            lead_notes += f"\nالوحدة المهتم بها: رقم {selected_unit.unit_number} بمشروع {selected_unit.project.name}"

        # Create Lead
        lead = Lead.objects.create(
            full_name=full_name,
            phone=phone,
            email=email,
            source=source,
            broker=broker,
            current_stage=initial_stage,
            preferred_project=selected_unit.project if selected_unit else None,
            preferred_unit_type=selected_unit.unit_type if selected_unit else None,
            notes=lead_notes,
        )

        messages.success(request, f'شكراً لك! تم تسجيل العميل "{full_name}" بنجاح وسيقوم فريق المبيعات بالمتابعة الفورية مع حفظ حق عمولتكم المتفق عليها.')
    else:
        messages.error(request, 'يرجى التأكد من إدخال اسم ورقم هاتف العميل بشكل صحيح.')

    return redirect('broker_public_portal', token=broker.access_token)
