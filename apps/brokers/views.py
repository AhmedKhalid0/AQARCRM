from decimal import Decimal
from functools import wraps
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.db.models import Q, Sum, Count
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.http import JsonResponse, HttpResponseForbidden

from apps.accounts.permissions import has_role, internal_crm_required
from apps.projects.models import Unit, Project, UnitType, UnitStatus
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.payments.models import Invoice
from .models import (
    BrokerCompany, BrokerEmployee, BrokerCommission, BrokerUnitHold,
    BROKER_COMPANY_POLICY_CHOICES, BROKER_EMPLOYEE_ROLE_CHOICES,
    BROKER_COMMISSION_STATUS_CHOICES, BROKER_UNIT_HOLD_STATUS_CHOICES
)
from .forms import (
    BrokerCompanyForm, BrokerEmployeeForm, BrokerUnitHoldForm,
    BrokerReferralLeadForm, BrokerCommissionPayForm
)
from .services import (
    calculate_and_record_broker_commission,
    approve_broker_company_commission, pay_broker_company_commission,
    approve_broker_employee_commission, pay_broker_employee_commission,
    create_broker_unit_hold, check_and_expire_broker_holds
)
from apps.settings_app.decorators import require_module


# ─── Portal Decorators ────────────────────────────────────────────────────────

def broker_auth_required(view_func):
    """التحقق من تسجيل دخول موظف أو مدير شركة البروكر إلى البوابة المخصصة"""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('broker_portal_login')
        employee = getattr(request.user, 'broker_employee_profile', None)
        if not employee or not employee.is_active or not employee.broker.is_active:
            messages.error(request, 'عذراً، هذا الحساب غير مصرح له بالدخول كشريك بروكر أو تم تعطيله.')
            logout(request)
            return redirect('broker_portal_login')
        request.broker_employee = employee
        request.broker = employee.broker
        # Auto check expired holds
        check_and_expire_broker_holds()
        return view_func(request, *args, **kwargs)
    return _wrapped


def broker_admin_required(view_func):
    """التحقق من صلاحية مدير شركة البروكر (Broker Manager)"""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        employee = getattr(request, 'broker_employee', None)
        if not employee or not employee.is_broker_admin:
            messages.error(request, 'عذراً، هذه الصفحة متاحة لمدير شركة البروكر فقط.')
            return redirect('broker_portal_dashboard')
        return view_func(request, *args, **kwargs)
    return _wrapped


# ─── 1. CRM INTERNAL VIEWS (Admin & Sales Managers) ──────────────────────────

@login_required
@internal_crm_required
@require_module('commissions')
def broker_list_view(request):
    """قائمة شركات البروكرز والمسوقين مع إحصائيات الأداء في لوحة CRM"""
    if not has_role(request.user, ['admin', 'sales_manager', 'accountant']):
        messages.error(request, 'ليس لديك صلاحية الوصول لبيانات البروكرز.')
        return redirect('dashboard')

    qs = BrokerCompany.objects.prefetch_related('employees', 'allowed_projects').all().order_by('name')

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
    total_employees = BrokerEmployee.objects.filter(is_active=True).count()
    
    total_broker_sales = Invoice.objects.filter(
        lead__broker__isnull=False,
        status__in=['active', 'completed']
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0')

    pending_commissions = BrokerCommission.objects.filter(
        Q(company_status='pending') | Q(employee_status='pending')
    ).aggregate(Sum('total_commission_amount'))['total_commission_amount__sum'] or Decimal('0')

    paid_commissions = BrokerCommission.objects.filter(
        company_status='paid'
    ).aggregate(Sum('company_commission_amount'))['company_commission_amount__sum'] or Decimal('0')

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'brokers': page_obj,
        'page_obj': page_obj,
        'search': search,
        'total_brokers': total_brokers,
        'active_brokers': active_brokers,
        'total_employees': total_employees,
        'total_broker_sales': total_broker_sales,
        'pending_commissions': pending_commissions,
        'paid_commissions': paid_commissions,
    }
    return render(request, 'brokers/broker_list.html', context)


@login_required
@internal_crm_required
@require_module('commissions')
def broker_detail_view(request, pk):
    """ملف شركة البروكر الشامل (الموظفون، المشاريع المسموحة، العملاء، العقود، والعمولات)"""
    if not has_role(request.user, ['admin', 'sales_manager', 'accountant']):
        messages.error(request, 'ليس لديك صلاحية عرض بيانات البروكر.')
        return redirect('dashboard')

    broker = get_object_or_404(BrokerCompany.objects.prefetch_related('allowed_projects'), pk=pk)
    employees = broker.employees.all().order_by('-role', 'full_name')
    leads = Lead.objects.filter(broker=broker).select_related('broker_employee', 'assigned_to', 'current_stage').order_by('-created_at')
    invoices = Invoice.objects.filter(lead__broker=broker).select_related('lead', 'lead__broker_employee', 'unit', 'unit__project').order_by('-created_at')
    commissions = BrokerCommission.objects.filter(broker=broker).select_related('broker_employee', 'invoice').order_by('-created_at')
    unit_holds = BrokerUnitHold.objects.filter(broker=broker).select_related('unit', 'broker_employee').order_by('-hold_start')

    # Employee creation form
    employee_form = BrokerEmployeeForm()

    context = {
        'broker': broker,
        'employees': employees,
        'employee_form': employee_form,
        'leads': leads,
        'invoices': invoices,
        'commissions': commissions,
        'unit_holds': unit_holds,
        'portal_login_url': request.build_absolute_uri('/brokers/portal/login/'),
    }
    return render(request, 'brokers/broker_detail.html', context)


@login_required
@internal_crm_required
@require_module('commissions')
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
            form.save_m2m() # save allowed_projects
            messages.success(request, f'تمت إضافة شركة البروكر "{broker.name}" بنجاح.')
            return redirect('broker_detail', pk=broker.pk)
    else:
        form = BrokerCompanyForm()

    return render(request, 'brokers/broker_form.html', {'form': form, 'title': 'إضافة شركة بروكر جديدة'})


@login_required
@internal_crm_required
@require_module('commissions')
def broker_edit_view(request, pk):
    """تعديل بيانات شركة بروكر"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية تعديل بيانات البروكر.')
        return redirect('broker_list')

    broker = get_object_or_404(BrokerCompany, pk=pk)
    if request.method == 'POST':
        form = BrokerCompanyForm(request.POST, instance=broker)
        if form.is_valid():
            broker = form.save()
            messages.success(request, f'تم تحديث بيانات شركة البروكر "{broker.name}" بنجاح.')
            return redirect('broker_detail', pk=broker.pk)
    else:
        form = BrokerCompanyForm(instance=broker)

    return render(request, 'brokers/broker_form.html', {'form': form, 'title': f'تعديل شركة: {broker.name}'})


@login_required
@internal_crm_required
@require_module('commissions')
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


# ─── CRM Broker Employee Management ──────────────────────────────────────────

@login_required
@internal_crm_required
@require_module('commissions')
@require_POST
def broker_employee_create_view(request, broker_pk):
    """إضافة موظف تابع لشركة البروكر من داخل الـ CRM"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية إضافة موظفين للبروكر.')
        return redirect('broker_detail', pk=broker_pk)

    broker = get_object_or_404(BrokerCompany, pk=broker_pk)
    form = BrokerEmployeeForm(request.POST)
    if form.is_valid():
        employee = form.save(broker=broker)
        messages.success(request, f'تم إضافة الموظف "{employee.full_name}" لشركة "{broker.name}" وتجهيز حساب الدخول بنجاح.')
    else:
        messages.error(request, 'يرجى مراجعة بيانات الموظف والتأكد من عدم تكرار اسم المستخدم.')
    return redirect('broker_detail', pk=broker.pk)


@login_required
@internal_crm_required
@require_module('commissions')
def broker_employee_edit_view(request, pk):
    """تعديل موظف بروكر من الـ CRM"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية تعديل بيانات الموظف.')
        return redirect('broker_list')

    employee = get_object_or_404(BrokerEmployee.objects.select_related('broker', 'user'), pk=pk)
    if request.method == 'POST':
        form = BrokerEmployeeForm(request.POST, instance=employee)
        if form.is_valid():
            employee = form.save(broker=employee.broker)
            messages.success(request, f'تم تحديث بيانات الموظف "{employee.full_name}" بنجاح.')
            return redirect('broker_detail', pk=employee.broker.pk)
    else:
        form = BrokerEmployeeForm(instance=employee)

    return render(request, 'brokers/broker_form.html', {
        'form': form,
        'title': f'تعديل موظف البروكر: {employee.full_name} ({employee.broker.name})'
    })


# ─── CRM Split Commissions Management ────────────────────────────────────────

@login_required
@internal_crm_required
@require_module('commissions')
def broker_commission_list_view(request):
    """سجل عمولات شركات البروكرز وموظفيها مع تقسيم العمولات المستقل"""
    if not has_role(request.user, ['admin', 'sales_manager', 'accountant']):
        messages.error(request, 'ليس لديك صلاحية الوصول لسجل عمولات البروكرز.')
        return redirect('dashboard')

    qs = BrokerCommission.objects.select_related(
        'broker', 'broker_employee', 'invoice', 'invoice__lead', 'invoice__unit',
        'company_approved_by', 'company_paid_by', 'employee_approved_by', 'employee_paid_by'
    )

    company_status = request.GET.get('company_status', '')
    if company_status:
        qs = qs.filter(company_status=company_status)

    employee_status = request.GET.get('employee_status', '')
    if employee_status:
        qs = qs.filter(employee_status=employee_status)

    broker_filter = request.GET.get('broker', '')
    if broker_filter:
        qs = qs.filter(broker_id=broker_filter)

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(
            Q(broker__name__icontains=search) |
            Q(broker_employee__full_name__icontains=search) |
            Q(invoice__invoice_number__icontains=search) |
            Q(invoice__lead__full_name__icontains=search)
        )

    total_deal_amount = qs.aggregate(Sum('deal_amount'))['deal_amount__sum'] or Decimal('0')
    total_company_comm = qs.aggregate(Sum('company_commission_amount'))['company_commission_amount__sum'] or Decimal('0')
    total_employee_comm = qs.aggregate(Sum('employee_commission_amount'))['employee_commission_amount__sum'] or Decimal('0')
    total_comm_amount = qs.aggregate(Sum('total_commission_amount'))['total_commission_amount__sum'] or Decimal('0')

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    brokers = BrokerCompany.objects.filter(is_active=True).order_by('name')
    pay_form = BrokerCommissionPayForm()

    context = {
        'commissions': page_obj,
        'page_obj': page_obj,
        'company_status': company_status,
        'employee_status': employee_status,
        'broker_filter': broker_filter,
        'search': search,
        'brokers': brokers,
        'pay_form': pay_form,
        'total_deal_amount': total_deal_amount,
        'total_company_comm': total_company_comm,
        'total_employee_comm': total_employee_comm,
        'total_comm_amount': total_comm_amount,
    }
    return render(request, 'brokers/broker_commission_list.html', context)


@login_required
@internal_crm_required
@require_module('commissions')
@require_POST
def approve_broker_commission_view(request, pk):
    """اعتماد عمولة شركة البروكر أو موظف البروكر بشكل مستقل"""
    if not has_role(request.user, ['admin', 'sales_manager']):
        messages.error(request, 'ليس لديك صلاحية اعتماد العمولات.')
        return redirect('broker_commission_list')

    comm = get_object_or_404(BrokerCommission, pk=pk)
    target = request.POST.get('target', 'both')

    if target in ['company', 'both']:
        approve_broker_company_commission(comm, request.user)
    if target in ['employee', 'both'] and comm.broker_employee:
        approve_broker_employee_commission(comm, request.user)

    messages.success(request, f'تم اعتماد العمولة بنجاح لعقد #{comm.invoice.invoice_number}.')
    return redirect(request.META.get('HTTP_REFERER', 'broker_commission_list'))


@login_required
@internal_crm_required
@require_module('commissions')
@require_POST
def pay_broker_commission_view(request, pk):
    """تسجيل صرف وسداد عمولة البروكر أو الموظف"""
    if not has_role(request.user, ['admin', 'sales_manager', 'accountant']):
        messages.error(request, 'ليس لديك صلاحية تسجيل الصرف.')
        return redirect('broker_commission_list')

    comm = get_object_or_404(BrokerCommission, pk=pk)
    form = BrokerCommissionPayForm(request.POST)
    if form.is_valid():
        pay_target = form.cleaned_data.get('pay_target') or 'company'
        payment_ref = form.cleaned_data['payment_reference']
        notes = form.cleaned_data.get('notes', '')

        if pay_target in ['company', 'both']:
            pay_broker_company_commission(comm, payment_ref, request.user, notes)
        if pay_target in ['employee', 'both'] and comm.broker_employee:
            pay_broker_employee_commission(comm, payment_ref, request.user, notes)

        messages.success(request, f'تم تأكيد صرف العمولة بسند رقم #{payment_ref} بنجاح.')
    else:
        messages.error(request, 'يرجى التأكد من إدخال رقم سند الصرف بشكل صحيح.')
    return redirect(request.META.get('HTTP_REFERER', 'broker_commission_list'))


# ─── CRM Unit Holds Management ───────────────────────────────────────────────

@login_required
@internal_crm_required(roles=['admin', 'sales_manager', 'sales_agent'])
@require_module('commissions')
def broker_unit_holds_list_view(request):
    """شاشة إدارة ومتابعة حجوزات وتجميد الوحدات للبروكرز في الـ CRM"""
    check_and_expire_broker_holds()
    holds = BrokerUnitHold.objects.select_related('unit', 'unit__project', 'broker', 'broker_employee', 'lead').all()

    status_filter = request.GET.get('status', 'active')
    if status_filter:
        holds = holds.filter(status=status_filter)

    paginator = Paginator(holds, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'holds': page_obj,
        'page_obj': page_obj,
        'status_filter': status_filter,
        'total_active': BrokerUnitHold.objects.filter(status='active', hold_expires_at__gt=timezone.now()).count(),
    }
    return render(request, 'brokers/broker_unit_holds_list.html', context)


@login_required
@internal_crm_required(roles=['admin', 'sales_manager'])
@require_module('commissions')
@require_POST
def broker_unit_hold_action_view(request, pk):
    """إجراء على حجز الوحدة (إلغاء، أو تحويل لعقد)"""
    hold = get_object_or_404(BrokerUnitHold, pk=pk)
    action = request.POST.get('action', 'release')

    if action == 'release':
        hold.release_hold(reason='rejected_by_crm')
        messages.success(request, f'تم إلغاء حجز الوحدة {hold.unit.unit_number} وإعادتها للمخزون المتاح.')
    elif action == 'convert':
        hold.status = 'converted_to_contract'
        hold.reviewed_by = request.user
        hold.save(update_fields=['status', 'reviewed_by', 'updated_at'])
        # Redirect to create contract with prefilled client and unit
        return redirect(f"/payments/create/?lead={hold.lead_id}&unit={hold.unit_id}")

    return redirect(request.META.get('HTTP_REFERER', 'broker_unit_holds_list'))


# ─── 2. DEDICATED BROKER PARTNER PORTAL (Self-Service) ───────────────────────

def broker_portal_login_view(request):
    """شاشة تسجيل الدخول المخصصة لشركاء البروكرز وموظفيهم"""
    if request.user.is_authenticated and hasattr(request.user, 'broker_employee_profile'):
        return redirect('broker_portal_dashboard')

    if request.method == 'POST':
        uname = request.POST.get('username', '').strip()
        pwd = request.POST.get('password', '').strip()
        user = authenticate(request, username=uname, password=pwd)

        if user is not None:
            employee = getattr(user, 'broker_employee_profile', None)
            if employee and employee.is_active and employee.broker.is_active:
                login(request, user)
                messages.success(request, f'مرحباً بك {employee.full_name} في بوابة شركاء {employee.broker.name}!')
                return redirect('broker_portal_dashboard')
            else:
                messages.error(request, 'حساب الشريك هذا غير نشط أو غير مسجل كشريك بروكر.')
        else:
            messages.error(request, 'اسم المستخدم أو كلمة المرور غير صحيحة.')

    return render(request, 'brokers/portal/login.html')


def broker_portal_logout_view(request):
    """تسجيل خروج شريك البروكر"""
    logout(request)
    messages.info(request, 'تم تسجيل الخروج من بوابة البروكر بنجاح.')
    return redirect('broker_portal_login')


@broker_auth_required
def broker_portal_dashboard_view(request):
    """لوحة مؤشرات وأداء البروكر (مخصصة حسب الدور: مدير الشركة أو موظف مبيعات)"""
    broker = request.broker
    employee = request.broker_employee
    is_admin = employee.is_broker_admin

    if is_admin:
        # Company-wide stats
        leads_qs = Lead.objects.filter(broker=broker).select_related('broker_employee', 'current_stage')
        deals_qs = Invoice.objects.filter(lead__broker=broker, status__in=['active', 'completed']).select_related('lead', 'unit')
        commissions_qs = BrokerCommission.objects.filter(broker=broker).select_related('broker_employee', 'invoice')
        holds_qs = BrokerUnitHold.objects.filter(broker=broker, status='active', hold_expires_at__gt=timezone.now()).select_related('unit', 'broker_employee')
        employees_list = broker.employees.all().order_by('-is_active', 'full_name')
    else:
        # Personal agent stats
        leads_qs = Lead.objects.filter(broker_employee=employee).select_related('current_stage')
        deals_qs = Invoice.objects.filter(lead__broker_employee=employee, status__in=['active', 'completed']).select_related('lead', 'unit')
        commissions_qs = BrokerCommission.objects.filter(broker_employee=employee).select_related('invoice')
        holds_qs = BrokerUnitHold.objects.filter(broker_employee=employee, status='active', hold_expires_at__gt=timezone.now()).select_related('unit')
        employees_list = []

    total_sales = deals_qs.aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0')
    if is_admin:
        earned_commissions = commissions_qs.filter(
            company_status__in=['approved', 'paid']
        ).aggregate(Sum('company_commission_amount'))['company_commission_amount__sum'] or Decimal('0')
    else:
        earned_commissions = commissions_qs.filter(
            employee_status__in=['approved', 'paid']
        ).aggregate(Sum('employee_commission_amount'))['employee_commission_amount__sum'] or Decimal('0')

    context = {
        'broker': broker,
        'employee': employee,
        'is_admin': is_admin,
        'total_sales': total_sales,
        'deals_count': deals_qs.count(),
        'leads_count': leads_qs.count(),
        'active_holds_count': holds_qs.count(),
        'earned_commissions': earned_commissions,
        'recent_deals': deals_qs.order_by('-created_at')[:6],
        'recent_leads': leads_qs.order_by('-created_at')[:8],
        'active_holds': holds_qs.order_by('-hold_start')[:6],
        'employees_list': employees_list,
    }
    return render(request, 'brokers/portal/dashboard.html', context)


@broker_auth_required
@broker_admin_required
def broker_portal_employees_list_view(request):
    """إدارة فريق العمل والموظفين لمدير شركة البروكر"""
    broker = request.broker
    employees = broker.employees.all().order_by('-is_active', 'full_name')

    if request.method == 'POST':
        form = BrokerEmployeeForm(request.POST)
        if form.is_valid():
            emp = form.save(broker=broker)
            messages.success(request, f'تم إضافة الموظف الجديد "{emp.full_name}" بنجاح.')
            return redirect('broker_portal_employees')
        else:
            messages.error(request, 'يرجى مراجعة البيانات المدخلة.')
    else:
        form = BrokerEmployeeForm()

    context = {
        'broker': broker,
        'employee': request.broker_employee,
        'employees': employees,
        'form': form,
    }
    return render(request, 'brokers/portal/employees.html', context)


@broker_auth_required
@broker_admin_required
def broker_portal_employee_edit_view(request, pk):
    """تعديل موظف من بوابة البروكر"""
    employee = get_object_or_404(BrokerEmployee, pk=pk, broker=request.broker)
    if request.method == 'POST':
        form = BrokerEmployeeForm(request.POST, instance=employee)
        if form.is_valid():
            form.save(broker=request.broker)
            messages.success(request, f'تم تحديث بيانات الموظف "{employee.full_name}" بنجاح.')
            return redirect('broker_portal_employees')
    else:
        form = BrokerEmployeeForm(instance=employee)

    return render(request, 'brokers/portal/employee_form.html', {
        'broker': request.broker,
        'employee': request.broker_employee,
        'target_employee': employee,
        'form': form,
    })


@broker_auth_required
def broker_portal_projects_view(request):
    """كتالوج المشاريع المصرح للبروكر بتسويقها"""
    broker = request.broker
    permitted = broker.allowed_projects.filter(is_active=True)

    if not permitted.exists():
        # If no specific projects restricted, show all active projects
        projects = Project.objects.filter(is_active=True).order_by('name')
    else:
        projects = permitted.order_by('name')

    context = {
        'broker': broker,
        'employee': request.broker_employee,
        'projects': projects,
    }
    return render(request, 'brokers/portal/projects.html', context)


@broker_auth_required
def broker_portal_inventory_view(request):
    """مصفوفة الوحدات والمخزون المتاح للحجز الفوري"""
    broker = request.broker
    permitted = broker.allowed_projects.filter(is_active=True)

    units_qs = Unit.objects.filter(is_active=True).select_related('project', 'unit_type', 'status').prefetch_related('project__images')

    if permitted.exists():
        units_qs = units_qs.filter(project__in=permitted)

    # Status filter
    status_filter = request.GET.get('status', 'Available')
    if status_filter:
        units_qs = units_qs.filter(status__name__iexact=status_filter)

    # Project filter
    project_id = request.GET.get('project', '')
    if project_id:
        units_qs = units_qs.filter(project_id=project_id)

    # Unit type
    unit_type_id = request.GET.get('unit_type', '')
    if unit_type_id:
        units_qs = units_qs.filter(unit_type_id=unit_type_id)

    # Min / Max price
    min_price = request.GET.get('min_price', '')
    if min_price:
        units_qs = units_qs.filter(price__gte=min_price)
    max_price = request.GET.get('max_price', '')
    if max_price:
        units_qs = units_qs.filter(price__lte=max_price)

    # Search
    search = request.GET.get('search', '').strip()
    if search:
        units_qs = units_qs.filter(
            Q(unit_number__icontains=search) |
            Q(project__name__icontains=search) |
            Q(project__location__icontains=search)
        )

    paginator = Paginator(units_qs, 18)
    page_obj = paginator.get_page(request.GET.get('page'))

    projects = permitted if permitted.exists() else Project.objects.filter(is_active=True)
    unit_types = UnitType.objects.filter(is_active=True).order_by('name_ar')

    context = {
        'broker': broker,
        'employee': request.broker_employee,
        'units': page_obj,
        'page_obj': page_obj,
        'projects': projects,
        'unit_types': unit_types,
        'status_filter': status_filter,
        'selected_project': project_id,
        'selected_unit_type': unit_type_id,
        'min_price': min_price,
        'max_price': max_price,
        'search': search,
        'total_units_count': units_qs.count(),
        'hold_form': BrokerUnitHoldForm(),
    }
    return render(request, 'brokers/portal/inventory.html', context)


@broker_auth_required
@require_POST
def broker_portal_unit_hold_view(request, pk):
    """تجميد وحجز وحدة مؤقتاً لعميل مع بدء العداد التنازلي والقفل الفوري"""
    unit = get_object_or_404(Unit, pk=pk, is_active=True)

    # Enforce allowed_projects scope before processing hold
    permitted_projects = request.broker.allowed_projects.filter(is_active=True)
    if permitted_projects.exists() and not permitted_projects.filter(pk=unit.project_id).exists():
        return HttpResponseForbidden('عذراً، هذا المشروع غير مصرح لشركتكم بتسويقه أو حجز وحداته.')

    form = BrokerUnitHoldForm(request.POST)

    if form.is_valid():
        hold, error = create_broker_unit_hold(
            unit=unit,
            broker_employee=request.broker_employee,
            client_name=form.cleaned_data['client_name'],
            client_phone=form.cleaned_data['client_phone'],
            client_national_id=form.cleaned_data.get('client_national_id', ''),
            notes=form.cleaned_data.get('notes', '')
        )

        if error:
            messages.error(request, error)
        else:
            messages.success(
                request,
                f'✅ تم حجز وتجميد الوحدة رقم {unit.unit_number} للعميل "{hold.client_name}" بنجاح لمدة {hold.hold_duration_hours} ساعة!'
            )
            return redirect('broker_portal_holds')
    else:
        messages.error(request, 'يرجى التأكد من إدخال اسم ورقم هاتف العميل بشكل صحيح.')

    return redirect(request.META.get('HTTP_REFERER', 'broker_portal_inventory'))


@broker_auth_required
def broker_portal_holds_list_view(request):
    """قائمة الحجوزات والتجميدات النشطة والسابقة للبروكر وموظفيه"""
    broker = request.broker
    employee = request.broker_employee

    if employee.is_broker_admin:
        holds = BrokerUnitHold.objects.filter(broker=broker).select_related('unit', 'unit__project', 'broker_employee', 'lead')
    else:
        holds = BrokerUnitHold.objects.filter(broker_employee=employee).select_related('unit', 'unit__project', 'lead')

    paginator = Paginator(holds.order_by('-hold_start'), 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'broker': broker,
        'employee': employee,
        'holds': page_obj,
        'page_obj': page_obj,
    }
    return render(request, 'brokers/portal/holds.html', context)


@broker_auth_required
@require_POST
def broker_portal_hold_release_view(request, pk):
    """إلغاء الحجز المؤقت وتحرير الوحدة من قِبل البروكر"""
    employee = request.broker_employee
    if employee.is_broker_admin:
        hold = get_object_or_404(BrokerUnitHold, pk=pk, broker=request.broker)
    else:
        hold = get_object_or_404(BrokerUnitHold, pk=pk, broker_employee=employee)

    hold.release_hold(reason='cancelled_by_broker')
    messages.success(request, f'تم إلغاء حجز الوحدة {hold.unit.unit_number} وتحريرها بنجاح.')
    return redirect('broker_portal_holds')


@broker_auth_required
def broker_portal_leads_list_view(request):
    """استعراض العملاء المسجلين عبر البروكر أو الموظف"""
    broker = request.broker
    employee = request.broker_employee

    if employee.is_broker_admin:
        leads = Lead.objects.filter(broker=broker).select_related('broker_employee', 'current_stage', 'preferred_project')
    else:
        leads = Lead.objects.filter(broker_employee=employee).select_related('current_stage', 'preferred_project')

    search = request.GET.get('search', '').strip()
    if search:
        leads = leads.filter(
            Q(full_name__icontains=search) |
            Q(phone__icontains=search)
        )

    paginator = Paginator(leads.order_by('-created_at'), 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    form = BrokerReferralLeadForm()

    context = {
        'broker': broker,
        'employee': employee,
        'leads': page_obj,
        'page_obj': page_obj,
        'search': search,
        'form': form,
    }
    return render(request, 'brokers/portal/leads.html', context)


@broker_auth_required
@require_POST
def broker_portal_lead_create_view(request):
    """تسجيل عميل جديد مع فحص منع التكرار الفوري"""
    form = BrokerReferralLeadForm(request.POST)
    if form.is_valid():
        phone = form.cleaned_data['phone'].strip()
        full_name = form.cleaned_data['full_name'].strip()
        email = form.cleaned_data.get('email', '')
        notes = form.cleaned_data.get('notes', '')
        project_id = form.cleaned_data.get('project_id')

        # Deduplication check: Is lead already registered in CRM with an active deal?
        existing_lead = Lead.objects.filter(phone=phone).first()
        if existing_lead and existing_lead.broker and existing_lead.broker != request.broker:
            messages.error(request, f'عذراً، هذا الرقم مسجل مسبقاً لدى وسيط عقاري آخر.')
            return redirect('broker_portal_leads')

        source, _ = LeadSource.objects.get_or_create(name='broker', defaults={'name_ar': 'بروكر / وسيط خارجي'})
        initial_stage = Stage.objects.order_by('order').first()

        pref_project = None
        if project_id:
            permitted_projects = request.broker.allowed_projects.filter(is_active=True)
            if permitted_projects.exists():
                pref_project = permitted_projects.filter(pk=project_id).first()
            else:
                pref_project = Project.objects.filter(pk=project_id, is_active=True).first()

        lead = Lead.objects.create(
            full_name=full_name,
            phone=phone,
            email=email,
            source=source,
            broker=request.broker,
            broker_employee=request.broker_employee,
            current_stage=initial_stage,
            preferred_project=pref_project,
            notes=f"عميل مسجل عبر {request.broker_employee.full_name} ({request.broker.name})\n{notes}",
        )

        messages.success(request, f'تم تسجيل العميل "{lead.full_name}" بنجاح وحفظ أسبقية تسجيلكم.')
    else:
        messages.error(request, 'يرجى إدخال اسم وهاتف العميل بشكل صحيح.')

    return redirect('broker_portal_leads')


@broker_auth_required
def broker_portal_commissions_view(request):
    """كشف حساب وسجل العمولات المستحقة والمصروفة للشركة والموظف"""
    broker = request.broker
    employee = request.broker_employee
    is_admin = employee.is_broker_admin

    if is_admin:
        commissions = BrokerCommission.objects.filter(broker=broker).select_related('broker_employee', 'invoice', 'invoice__lead', 'invoice__unit')
    else:
        commissions = BrokerCommission.objects.filter(broker_employee=employee).select_related('invoice', 'invoice__lead', 'invoice__unit')

    paginator = Paginator(commissions.order_by('-created_at'), 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    total_deal_amount = commissions.aggregate(Sum('deal_amount'))['deal_amount__sum'] or Decimal('0')
    if is_admin:
        total_earned = commissions.filter(
            company_status__in=['approved', 'paid']
        ).aggregate(Sum('company_commission_amount'))['company_commission_amount__sum'] or Decimal('0')
    else:
        total_earned = commissions.filter(
            employee_status__in=['approved', 'paid']
        ).aggregate(Sum('employee_commission_amount'))['employee_commission_amount__sum'] or Decimal('0')

    context = {
        'broker': broker,
        'employee': employee,
        'is_admin': is_admin,
        'commissions': page_obj,
        'page_obj': page_obj,
        'total_deal_amount': total_deal_amount,
        'total_earned': total_earned,
    }
    return render(request, 'brokers/portal/commissions.html', context)


# ─── Public Live Units Portal (Legacy Token-based link kept for compatibility) ─

def broker_public_portal_view(request, token):
    """بوابة عرض الوحدات المتاحة الحية لشركات البروكرز (عبر التوكن)"""
    broker = get_object_or_404(BrokerCompany, access_token=token, is_active=True)

    # Only show permitted/available units
    units = Unit.objects.filter(is_active=True, status__name__iexact='Available').select_related('project', 'unit_type', 'status').prefetch_related('project__images')

    permitted = broker.allowed_projects.filter(is_active=True)
    if permitted.exists():
        units = units.filter(project__in=permitted)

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

    paginator = Paginator(units, 18)
    page_obj = paginator.get_page(request.GET.get('page'))

    projects = permitted if permitted.exists() else Project.objects.filter(is_active=True)
    unit_types = UnitType.objects.filter(is_active=True).order_by('name_ar')

    context = {
        'broker': broker,
        'units': page_obj,
        'page_obj': page_obj,
        'total_available_units': units.count(),
        'projects': projects,
        'unit_types': unit_types,
        'selected_project': project_id,
        'selected_unit_type': unit_type_id,
        'min_price': min_price,
        'max_price': max_price,
        'bedrooms': bedrooms,
        'search': search,
        'referral_form': BrokerReferralLeadForm(),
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

        source, _ = LeadSource.objects.get_or_create(name='broker', defaults={'name_ar': 'بروكر / وسيط خارجي'})
        initial_stage = Stage.objects.order_by('order').first()

        selected_unit = None
        if unit_id:
            permitted_projects = broker.allowed_projects.filter(is_active=True)
            unit_qs = Unit.objects.filter(pk=unit_id, is_active=True)
            if permitted_projects.exists():
                unit_qs = unit_qs.filter(project__in=permitted_projects)
            selected_unit = unit_qs.first()

        lead_notes = f"عميل محال عبر شركة البروكر: {broker.name} ({broker.contact_person} - {broker.phone})"
        if notes:
            lead_notes += f"\nملاحظات البروكر: {notes}"
        if selected_unit:
            lead_notes += f"\nالوحدة المهتم بها: رقم {selected_unit.unit_number} بمشروع {selected_unit.project.name}"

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

        messages.success(request, f'شكراً لك! تم تسجيل العميل "{full_name}" بنجاح وسيقوم فريق المبيعات بالمتابعة الفورية.')
    else:
        messages.error(request, 'يرجى التأكد من إدخال اسم ورقم هاتف العميل بشكل صحيح.')

    return redirect('broker_public_portal', token=broker.access_token)
