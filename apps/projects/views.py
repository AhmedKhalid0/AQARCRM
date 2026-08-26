"""
Projects Views - Template-based views.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count
from django.core.paginator import Paginator

from .models import (
    Project, Unit, UnitType, UnitStatus, ProjectFile, ProjectImage,
    ProjectLaunch, ProjectMilestone, MilestoneProgressUpdate
)
from .forms import (
    ProjectForm, UnitForm, ProjectLaunchForm, ProjectMilestoneForm,
    MilestoneProgressUpdateForm, ProjectPaymentPlanForm
)
from apps.accounts.permissions import has_role


@login_required
def project_list_view(request):
    """List all projects as modern card dashboard with rich analytics & filters."""
    base_projects = Project.objects.filter(is_active=True).prefetch_related(
        'units', 'units__status', 'units__unit_type', 'images', 'files'
    ).annotate(
        unit_count=Count('units', filter=Q(units__is_active=True)),
    )

    projects = base_projects

    search = request.GET.get('search', '').strip()
    if search:
        projects = projects.filter(
            Q(name__icontains=search) | 
            Q(location__icontains=search) | 
            Q(developer__icontains=search)
        )

    ownership = request.GET.get('ownership', '')
    if ownership == 'own':
        projects = projects.filter(is_own_project=True)
    elif ownership == 'external':
        projects = projects.filter(is_own_project=False)

    developer_filter = request.GET.get('developer', '').strip()
    if developer_filter:
        projects = projects.filter(developer=developer_filter)

    sort = request.GET.get('sort', '-created_at')
    if sort == 'name':
        projects = projects.order_by('name')
    elif sort == 'units_desc':
        projects = projects.order_by('-unit_count')
    elif sort == 'oldest':
        projects = projects.order_by('created_at')
    else:
        projects = projects.order_by('-created_at')

    view_mode = request.GET.get('view', 'grid')  # 'grid' or 'table'

    # Developers list for filter dropdown
    developers = Project.objects.filter(is_active=True).exclude(developer='').values_list('developer', flat=True).distinct()

    # Global KPI Stats
    total_projects = base_projects.count()
    total_own_projects = base_projects.filter(is_own_project=True).count()
    total_external_projects = total_projects - total_own_projects
    total_all_units = Unit.objects.filter(is_active=True).count()
    total_available = Unit.objects.filter(is_active=True, status__name='Available').count()
    total_sold = Unit.objects.filter(is_active=True, status__name='Sold').count()
    total_reserved = Unit.objects.filter(is_active=True, status__name='Reserved').count()
    total_resale = Unit.objects.filter(is_active=True, is_resale=True).count()

    # Calculated rates
    sales_completion_rate = round((total_sold / total_all_units * 100)) if total_all_units > 0 else 0
    available_rate = round((total_available / total_all_units * 100)) if total_all_units > 0 else 0

    context = {
        'projects': projects,
        'search': search,
        'ownership': ownership,
        'developer_filter': developer_filter,
        'developers': developers,
        'sort': sort,
        'view_mode': view_mode,
        'total_projects': total_projects,
        'total_own_projects': total_own_projects,
        'total_external_projects': total_external_projects,
        'total_all_units': total_all_units,
        'total_available': total_available,
        'total_sold': total_sold,
        'total_reserved': total_reserved,
        'total_resale': total_resale,
        'sales_completion_rate': sales_completion_rate,
        'available_rate': available_rate,
    }
    return render(request, 'projects/project_list.html', context)



@login_required
def unit_list_view(request):
    """List all units across all projects."""
    units = Unit.objects.filter(is_active=True).select_related('project', 'unit_type', 'status')

    search = request.GET.get('search', '').strip()
    if search:
        units = units.filter(
            Q(unit_number__icontains=search) | 
            Q(project__name__icontains=search) |
            Q(building__icontains=search) |
            Q(project__location__icontains=search) |
            Q(project__developer__icontains=search)
        )

    project_filter = request.GET.get('project', '')
    unit_type_filter = request.GET.get('unit_type', '')
    status_filter = request.GET.get('status', '')
    is_resale = request.GET.get('is_resale', '')
    area_min = request.GET.get('area_min', '')
    area_max = request.GET.get('area_max', '')
    price_min = request.GET.get('price_min', '')
    price_max = request.GET.get('price_max', '')
    sort = request.GET.get('sort', '-created_at')
    view_mode = request.GET.get('view', 'grid')

    if project_filter:
        units = units.filter(project_id=project_filter)
    if unit_type_filter:
        units = units.filter(unit_type_id=unit_type_filter)
    if status_filter:
        if status_filter in ['Available', 'Reserved', 'Sold']:
            units = units.filter(status__name__iexact=status_filter)
        else:
            units = units.filter(status_id=status_filter)
    if is_resale == '1':
        units = units.filter(is_resale=True)
    elif is_resale == '0':
        units = units.filter(is_resale=False)
    
    if area_min:
        try: units = units.filter(area__gte=float(area_min))
        except ValueError: pass
    if area_max:
        try: units = units.filter(area__lte=float(area_max))
        except ValueError: pass
        
    if price_min:
        try: units = units.filter(price__gte=float(price_min.replace(',', '')))
        except ValueError: pass
    if price_max:
        try: units = units.filter(price__lte=float(price_max.replace(',', '')))
        except ValueError: pass

    # Sorting
    if sort == 'price_asc':
        units = units.order_by('price')
    elif sort == 'price_desc':
        units = units.order_by('-price')
    elif sort == 'area_desc':
        units = units.order_by('-area')
    elif sort == 'area_asc':
        units = units.order_by('area')
    elif sort == 'oldest':
        units = units.order_by('created_at')
    else:
        units = units.order_by('-created_at')

    # Total cards
    all_active_units = Unit.objects.filter(is_active=True)
    total_count = all_active_units.count()
    available_count = all_active_units.filter(Q(status__name__iexact='Available') | Q(status__name_ar='متاح')).count()
    sold_count = all_active_units.filter(Q(status__name__iexact='Sold') | Q(status__name_ar='مباع')).count()
    reserved_count = all_active_units.filter(Q(status__name__iexact='Reserved') | Q(status__name_ar='محجوز')).count()
    resale_count = all_active_units.filter(is_resale=True).count()
    available_pct = round((available_count / total_count * 100), 1) if total_count > 0 else 0

    paginator = Paginator(units, 24)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'units': page_obj,
        'page_obj': page_obj,
        'search': search,
        'projects': Project.objects.filter(is_active=True).order_by('name'),
        'unit_types': UnitType.objects.filter(is_active=True).order_by('name_ar'),
        'unit_statuses': UnitStatus.objects.filter(is_active=True).order_by('order'),
        'project_filter': project_filter,
        'unit_type_filter': unit_type_filter,
        'status_filter': status_filter,
        'is_resale': is_resale,
        'area_min': area_min,
        'area_max': area_max,
        'price_min': price_min,
        'price_max': price_max,
        'sort': sort,
        'view_mode': view_mode,
        'total_count': total_count,
        'available_count': available_count,
        'sold_count': sold_count,
        'reserved_count': reserved_count,
        'resale_count': resale_count,
        'available_pct': available_pct,
    }
    return render(request, 'projects/unit_list.html', context)


@login_required
def project_detail_view(request, pk):
    """Project detail with units, sales launches, and construction milestones."""
    import json
    from django.db.models import Min, Max, Avg

    project = get_object_or_404(
        Project.objects.prefetch_related(
            'units__unit_type', 'units__status', 'units__launch',
            'images', 'files',
            'launches', 'milestones__progress_updates__created_by'
        ),
        pk=pk
    )

    units = project.units.filter(is_active=True).select_related('unit_type', 'status', 'launch')

    # Unit filters
    unit_type_filter = request.GET.get('unit_type', '')
    status_filter = request.GET.get('status', '')
    launch_filter = request.GET.get('launch', '')

    filtered_units = units
    if unit_type_filter:
        filtered_units = filtered_units.filter(unit_type_id=unit_type_filter)
    if status_filter:
        filtered_units = filtered_units.filter(status_id=status_filter)
    if launch_filter:
        filtered_units = filtered_units.filter(launch_id=launch_filter)

    # Matrix grouped units (grouped by building and floor)
    buildings_matrix = {}
    for u in filtered_units:
        b_key = u.building.strip() if u.building else 'المشروع العام'
        floor_key = u.floor.strip() if u.floor else 'غير محدد'
        if b_key not in buildings_matrix:
            buildings_matrix[b_key] = {}
        if floor_key not in buildings_matrix[b_key]:
            buildings_matrix[b_key][floor_key] = []
        buildings_matrix[b_key][floor_key].append(u)

    # Calculate unit stats
    total_units = units.count()
    available_units = units.filter(status__name__iexact='Available').count()
    sold_units = units.filter(status__name__iexact='Sold').count()
    reserved_units = units.filter(status__name__iexact='Reserved').count()
    resale_units = units.filter(is_resale=True).count()

    # Price stats
    price_stats = units.aggregate(
        min_price=Min('price'), max_price=Max('price'), avg_price=Avg('price')
    )

    # Unit status chart data
    status_data = list(
        units.values('status__name_ar', 'status__color')
        .annotate(count=Count('id'))
        .order_by('-count')
    )

    # Unit type breakdown
    type_data = list(
        units.values('unit_type__name_ar')
        .annotate(count=Count('id'))
        .order_by('-count')
    )

    # Payment Plans for this project
    from apps.payments.models import PaymentPlanTemplate
    payment_plans = PaymentPlanTemplate.objects.filter(project=project).order_by('-is_active', 'name_ar')

    # Active Leads for reservation modal
    from apps.leads.models import Lead
    active_leads = Lead.objects.filter(is_active=True).order_by('full_name')

    # Launches & Milestones data
    launches = project.launches.all().prefetch_related('units')
    milestones = project.milestones.all().prefetch_related('progress_updates', 'progress_updates__created_by')

    from .forms import (
        QuickReservationForm, UnitResaleForm,
        ProjectLaunchForm, ProjectMilestoneForm, MilestoneProgressUpdateForm,
        ProjectPaymentPlanForm
    )
    quick_reservation_form = QuickReservationForm()
    resale_form = UnitResaleForm()
    launch_form = ProjectLaunchForm()
    milestone_form = ProjectMilestoneForm()
    milestone_update_form = MilestoneProgressUpdateForm()
    payment_plan_form = ProjectPaymentPlanForm()

    context = {
        'project': project,
        'units': filtered_units,
        'buildings_matrix': buildings_matrix,
        'unit_types': UnitType.objects.filter(is_active=True),
        'unit_statuses': UnitStatus.objects.filter(is_active=True),
        'launches': launches,
        'milestones': milestones,
        'unit_type_filter': unit_type_filter,
        'status_filter': status_filter,
        'launch_filter': launch_filter,
        'payment_plans': payment_plans,
        'payment_plan_form': payment_plan_form,
        'active_leads': active_leads,
        'quick_reservation_form': quick_reservation_form,
        'resale_form': resale_form,
        'launch_form': launch_form,
        'milestone_form': milestone_form,
        'milestone_update_form': milestone_update_form,
        'stats': {
            'total': total_units,
            'available': available_units,
            'sold': sold_units,
            'reserved': reserved_units,
            'resale': resale_units,
            'available_percent': round((available_units / total_units * 100), 1) if total_units > 0 else 0,
            'sold_percent': round((sold_units / total_units * 100), 1) if total_units > 0 else 0,
            'reserved_percent': round((reserved_units / total_units * 100), 1) if total_units > 0 else 0,
            'resale_percent': round((resale_units / total_units * 100), 1) if total_units > 0 else 0,
        },
        'price_stats': {
            'min': price_stats['min_price'] or 0,
            'max': price_stats['max_price'] or 0,
            'avg': round(price_stats['avg_price'] or 0),
        },
        'type_data': type_data,
        'status_labels': json.dumps([s['status__name_ar'] or 'غير محدد' for s in status_data]),
        'status_values': json.dumps([s['count'] for s in status_data]),
        'status_colors': json.dumps([s['status__color'] or '#6c757d' for s in status_data]),
    }
    return render(request, 'projects/project_detail.html', context)


@login_required
def unit_detail_view(request, pk):
    """Unit detail with price calculator."""
    import json

    unit = get_object_or_404(
        Unit.objects.select_related('project', 'unit_type', 'status'),
        pk=pk
    )

    # Pricing plans for this unit
    pricing_plans = unit.pricing_plans.filter(is_active=True)

    # Payment plan templates for this project
    from apps.payments.models import PaymentPlanTemplate
    payment_plans = PaymentPlanTemplate.objects.filter(
        project=unit.project, is_active=True
    )
    plans_json = []
    enriched_payment_plans = []
    from decimal import Decimal
    unit_price = unit.price if unit.price else Decimal('0')
    
    for p in payment_plans:
        # Build JSON for old JS calculator
        plans_json.append({
            'id': p.id,
            'name_ar': p.name_ar,
            'down_payment_type': p.down_payment_type,
            'down_payment_value': float(p.down_payment_value),
            'num_installments': p.num_installments,
            'installment_interval_months': p.installment_interval_months,
            'interest_rate': float(p.interest_rate),
        })
        
        # Build enriched data for template using the exact model logic
        plan_calc = p.calculate_with_interest(unit_price)
        
        dp_amount = plan_calc['down_payment']
        dp_percent = float(Decimal(dp_amount) / unit_price * Decimal('100')) if unit_price > 0 else 0.0
        
        # Grand total is the down payment + the remaining after interest
        grand_total = dp_amount + plan_calc['total_with_interest']
        installment_value = plan_calc['installment_amount']
        
        duration_months = plan_calc['total_months']
        years = duration_months // 12
        months = duration_months % 12
        duration_str = f"{years} سنة" if years > 0 else ""
        if months > 0:
            duration_str += f" و {months} شهر" if years > 0 else f"{months} شهر"
        if not duration_str:
            duration_str = "فوري"
            
        interval_str = ""
        if p.installment_interval_months == 1: interval_str = "شهري"
        elif p.installment_interval_months == 3: interval_str = "ربع سنوي"
        elif p.installment_interval_months == 6: interval_str = "نصف سنوي"
        elif p.installment_interval_months == 12: interval_str = "سنوي"
        else: interval_str = f"كل {p.installment_interval_months} أشهر"
        
        enriched_payment_plans.append({
            'id': p.id,
            'name_ar': p.name_ar,
            'down_payment_amount': dp_amount,
            'down_payment_percent': dp_percent,
            'total_amount': grand_total,
            'installment_value': installment_value,
            'num_installments': p.num_installments,
            'duration': duration_str,
            'interval': interval_str,
            'interest_rate': p.interest_rate,
            'interest_type': p.get_interest_type_display(),
        })

    # Invoices for this unit
    from apps.payments.models import Invoice
    invoices = Invoice.objects.filter(unit=unit).exclude(status='cancelled').select_related('lead')

    # Features
    from .models import UnitFeature, UnitStatus
    features = unit.features.all()
    icon_choices = UnitFeature.ICON_CHOICES

    # Attachments
    attachments = unit.attachments.all()

    # Audit Logs
    from auditlog.models import LogEntry
    from django.contrib.contenttypes.models import ContentType
    unit_ct = ContentType.objects.get_for_model(Unit)
    audit_logs = LogEntry.objects.filter(content_type=unit_ct, object_pk=str(unit.pk)).order_by('-timestamp')

    FIELD_TRANSLATIONS = {
        'status': 'حالة الوحدة',
        'is_public': 'الظهور العام',
        'price': 'السعر',
        'client': 'العميل',
        'area': 'المساحة',
        'bedrooms': 'غرف النوم',
        'bathrooms': 'الحمامات',
    }
    from .models import UnitStatus
    status_map = {str(s.id): s.name_ar for s in UnitStatus.objects.all()}

    for log in audit_logs:
        log.human_changes = []
        actor_name = 'نظام'
        if log.actor:
            actor_name = log.actor.get_full_name() or log.actor.username
            
        if log.action == 0:
            log.human_changes.append(f"قام {actor_name} بإنشاء الوحدة")
        elif log.changes_dict:
            for k, v in log.changes_dict.items():
                if k in ['id', 'updated_at', 'created_at', 'project', 'unit_type', 'unit_number']:
                    continue
                    
                field_name = FIELD_TRANSLATIONS.get(k, k)
                old_val = str(v[0])
                new_val = str(v[1])
                
                if k == 'status':
                    new_val = status_map.get(new_val, new_val) if new_val != 'None' else 'بدون حالة'
                elif k == 'is_public':
                    new_val = 'عام' if new_val == 'True' else 'خاص'
                    
                if new_val == 'None':
                    new_val = 'فارغ'
                    
                log.human_changes.append(f"قام {actor_name} بتغيير {field_name} إلى {new_val}")


    # Statuses and Leads for the quick status change form
    statuses = UnitStatus.objects.filter(is_active=True).order_by('order')
    from apps.leads.models import Lead
    leads = Lead.objects.all().order_by('-created_at')[:100]

    from .forms import QuickReservationForm, UnitResaleForm
    quick_reservation_form = QuickReservationForm()
    resale_form = UnitResaleForm(instance=unit)

    unit_share_msg = f"🏢 عرض تفاصيل الوحدة ({unit.unit_number})\nالمشروع: {unit.project.name}\nالنوع: {unit.unit_type.name_ar if unit.unit_type else ''}\nالمساحة: {unit.area} م²\nالسعر: {unit.price:,.0f} ج.م\n"
    if unit.is_resale:
        cash = unit.total_resale_required_cash or 0
        rem = unit.remaining_installments_amount or 0
        unit_share_msg += f"المطلوب كاش: {cash:,.0f} ج.م\nالمتبقي أقساط: {rem:,.0f} ج.م\n"
    if unit.project.location:
        unit_share_msg += f"الموقع: {unit.project.location}\n"

    context = {
        'unit': unit,
        'pricing_plans': pricing_plans,
        'payment_plans': payment_plans,
        'enriched_payment_plans': enriched_payment_plans,
        'plans_json': json.dumps(plans_json),
        'invoices': invoices,
        'has_payment_plans': payment_plans.exists(),
        'features': features,
        'icon_choices': icon_choices,
        'attachments': attachments,
        'audit_logs': audit_logs,
        'price_formatted': '{:,.0f}'.format(unit.price),
        'statuses': statuses,
        'leads': leads,
        'quick_reservation_form': quick_reservation_form,
        'resale_form': resale_form,
        'unit_share_msg': unit_share_msg,
    }
    return render(request, 'projects/unit_detail.html', context)


@login_required
def project_create_view(request):
    """Create new project."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية إضافة مشاريع.')
        return redirect('project_list')

    from apps.settings_app.models import SystemSettings
    sys_settings = SystemSettings.get_settings()
    plan = sys_settings.subscription_plan
    active_projects_count = Project.objects.filter(is_active=True).count()

    if plan and plan.max_projects > 0 and active_projects_count >= plan.max_projects:
        messages.error(
            request,
            f'⚠️ لقد وصلت إلى الحد الأقصى للمشاريع العقارية المسموح بها في باقتك الحالية ({plan.name_ar}: {plan.max_projects} مشاريع). يرجى الترقية لإضافة مشاريع جديدة.'
        )
        return redirect('project_list')

    if request.method == 'POST':
        form = ProjectForm(request.POST, request.FILES)
        if form.is_valid():
            project = form.save(commit=False)
            project.created_by = request.user
            project.save()
            messages.success(request, f'تم إضافة المشروع "{project.name}" بنجاح.')
            return redirect('project_detail', pk=project.pk)
    else:
        form = ProjectForm()

    return render(request, 'projects/project_form.html', {
        'form': form,
        'title': 'إضافة مشروع جديد',
        'is_create': True,
    })


@login_required
def project_update_view(request, pk):
    """Update project."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية تعديل المشاريع.')
        return redirect('project_list')

    project = get_object_or_404(Project, pk=pk)

    if request.method == 'POST':
        form = ProjectForm(request.POST, request.FILES, instance=project)
        if form.is_valid():
            form.save()
            messages.success(request, f'تم تحديث المشروع "{project.name}" بنجاح.')
            return redirect('project_detail', pk=project.pk)
    else:
        form = ProjectForm(instance=project)

    return render(request, 'projects/project_form.html', {
        'form': form,
        'title': f'تعديل - {project.name}',
        'is_create': False,
        'project': project,
    })


@login_required
def unit_create_view(request, project_pk=None):
    """Create new unit within a specific project or generally."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية إضافة وحدات.')
        if project_pk:
            return redirect('project_detail', pk=project_pk)
        return redirect('unit_list')

    project = None
    if project_pk:
        project = get_object_or_404(Project, pk=project_pk)

    from .forms import UnitForm, UnitGeneralForm

    if request.method == 'POST':
        form = UnitForm(request.POST) if project else UnitGeneralForm(request.POST)
        if form.is_valid():
            unit = form.save(commit=False)
            if project:
                unit.project = project
            unit.save()
            messages.success(request, f'تم إضافة الوحدة "{unit.unit_number}" بنجاح.')
            return redirect('unit_detail', pk=unit.pk)
    else:
        form = UnitForm() if project else UnitGeneralForm()

    return render(request, 'projects/unit_form.html', {
        'form': form,
        'project': project,
        'title': f'إضافة وحدة - {project.name}' if project else 'إضافة وحدة عقارية جديدة',
        'is_create': True,
    })


@login_required
def unit_update_view(request, pk):
    """Update unit."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية تعديل الوحدات.')
        return redirect('project_list')

    unit = get_object_or_404(Unit.objects.select_related('project'), pk=pk)

    if request.method == 'POST':
        form = UnitForm(request.POST, instance=unit)
        if form.is_valid():
            form.save()
            messages.success(request, f'تم تحديث الوحدة "{unit.unit_number}" بنجاح.')
            return redirect('project_detail', pk=unit.project.pk)
    else:
        form = UnitForm(instance=unit)

    return render(request, 'projects/unit_form.html', {
        'form': form,
        'project': unit.project,
        'title': f'تعديل وحدة - {unit.unit_number}',
        'is_create': False,
        'unit': unit,
    })


# ─── Unit Image Upload ────────────────────────────────────────────────────────

@login_required
def unit_image_upload_view(request, pk):
    """Upload images for a unit."""
    from .models import UnitImage
    unit = get_object_or_404(Unit, pk=pk)

    if request.method == 'POST':
        files = request.FILES.getlist('images')
        is_primary = request.POST.get('is_primary', False)

        for i, f in enumerate(files):
            img = UnitImage.objects.create(
                unit=unit,
                image=f,
                caption=request.POST.get('caption', ''),
                is_primary=(is_primary and i == 0),
                order=unit.images.count() + i,
            )
            # If marked as primary, unset others
            if img.is_primary:
                UnitImage.objects.filter(unit=unit).exclude(pk=img.pk).update(is_primary=False)

        messages.success(request, f'تم رفع {len(files)} صورة بنجاح.')

    return redirect('unit_detail', pk=pk)


# ─── Toggle Unit Public ───────────────────────────────────────────────────────

@login_required
def unit_toggle_public_view(request, pk):
    """Toggle unit public visibility for sharing."""
    unit = get_object_or_404(Unit, pk=pk)
    unit.is_public = not unit.is_public
    unit.save(update_fields=['is_public', 'updated_at'])

    status = 'مسموح بالعرض العام' if unit.is_public else 'العرض العام مغلق'
    messages.success(request, f'الوحدة {unit.unit_number}: {status}')

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        from django.http import JsonResponse
        return JsonResponse({'is_public': unit.is_public})
    return redirect('unit_detail', pk=pk)


# ─── Price Calculator ─────────────────────────────────────────────────────────

@login_required
def price_calculator_view(request):
    """Standalone price calculator page."""
    import json
    from apps.payments.models import PaymentPlanTemplate

    projects = Project.objects.filter(is_active=True)
    units = Unit.objects.filter(is_active=True).select_related('project', 'unit_type', 'status')

    # Units as JSON for JS filtering
    units_json = json.dumps([{
        'id': u.id,
        'project_id': u.project_id,
        'unit_number': u.unit_number,
        'unit_type': u.unit_type.name_ar,
        'area': float(u.area),
        'price': float(u.price),
        'status': u.status.name_ar,
        'status_color': u.status.color,
        'bedrooms': u.bedrooms,
        'floor': u.floor,
    } for u in units])

    # Payment plans as JSON
    plans = list(PaymentPlanTemplate.objects.filter(is_active=True).values(
        'id', 'project_id', 'name_ar', 'down_payment_type',
        'down_payment_value', 'num_installments', 'installment_interval_months',
    ))
    for p in plans:
        p['down_payment_value'] = float(p['down_payment_value'])
    plans_json = json.dumps(plans)

    return render(request, 'projects/price_calculator.html', {
        'projects': projects,
        'units_json': units_json,
        'plans_json': plans_json,
    })


# ─── Public Unit Views ────────────────────────────────────────────────────────

def public_units_list_view(request):
    """Public landing page showing available units for sharing."""
    from apps.settings_app.models import SystemSettings
    settings = SystemSettings.get_settings()

    units = Unit.objects.filter(
        is_active=True,
        is_public=True,
        status__name__in=['Available', 'متاح'],
    ).select_related('project', 'unit_type', 'status').prefetch_related('images')

    project_filter = request.GET.get('project', '')
    if project_filter:
        units = units.filter(project_id=project_filter)

    projects = Project.objects.filter(
        is_active=True,
        units__is_public=True,
    ).distinct()

    return render(request, 'projects/public_units.html', {
        'units': units,
        'projects': projects,
        'project_filter': project_filter,
        'company': settings,
    })


def public_unit_detail_view(request, pk):
    """Public unit detail page for sharing."""
    from apps.settings_app.models import SystemSettings
    settings = SystemSettings.get_settings()

    unit = get_object_or_404(
        Unit.objects.filter(is_public=True, is_active=True).select_related(
            'project', 'unit_type', 'status',
        ).prefetch_related('images', 'pricing_plans'),
        pk=pk,
    )

    return render(request, 'projects/public_unit_detail.html', {
        'unit': unit,
        'company': settings,
    })


# ─── Project File Upload ──────────────────────────────────────────────────────

@login_required
def project_file_upload_view(request, pk):
    """Upload files (PDF, images, etc.) for a project."""
    project = get_object_or_404(Project, pk=pk)

    if request.method == 'POST':
        files = request.FILES.getlist('files')
        file_type = request.POST.get('file_type', 'other')
        title = request.POST.get('title', '')

        for f in files:
            ProjectFile.objects.create(
                project=project,
                file=f,
                title=title or f.name,
                file_type=file_type,
                uploaded_by=request.user,
            )

        messages.success(request, f'تم رفع {len(files)} ملف بنجاح.')

    return redirect('project_detail', pk=pk)


@login_required
def project_file_delete_view(request, pk):
    """Delete a project file."""
    file_obj = get_object_or_404(ProjectFile, pk=pk)
    project_pk = file_obj.project.pk
    file_obj.file.delete(save=False)
    file_obj.delete()
    messages.success(request, 'تم حذف الملف بنجاح.')
    return redirect('project_detail', pk=project_pk)


@login_required
def project_image_upload_view(request, pk):
    """Upload images for a project."""
    project = get_object_or_404(Project, pk=pk)

    if request.method == 'POST':
        files = request.FILES.getlist('images')
        caption = request.POST.get('caption', '')
        is_primary = request.POST.get('is_primary', False)

        for i, f in enumerate(files):
            img = ProjectImage.objects.create(
                project=project,
                image=f,
                caption=caption,
                is_primary=(is_primary and i == 0),
                order=project.images.count() + i,
            )
            if img.is_primary:
                ProjectImage.objects.filter(project=project).exclude(pk=img.pk).update(is_primary=False)

        messages.success(request, f'تم رفع {len(files)} صورة بنجاح.')

    return redirect('project_detail', pk=pk)


@login_required
def unit_add_feature_view(request, pk):
    """Add a feature to a unit."""
    unit = get_object_or_404(Unit, pk=pk)
    if request.method == 'POST':
        from .models import UnitFeature
        label = request.POST.get('label', '').strip()
        value = request.POST.get('value', '').strip()
        icon = request.POST.get('icon', 'bi-star')
        if label and value:
            UnitFeature.objects.create(
                unit=unit, label=label, value=value, icon=icon,
                order=unit.features.count(),
            )
            messages.success(request, f'تم إضافة ميزة "{label}" بنجاح.')
    return redirect('unit_detail', pk=pk)


@login_required
def unit_delete_feature_view(request, pk):
    """Delete a unit feature."""
    from .models import UnitFeature
    feature = get_object_or_404(UnitFeature, pk=pk)
    unit_pk = feature.unit_id
    feature.delete()
    messages.success(request, 'تم حذف الميزة.')
    return redirect('unit_detail', pk=unit_pk)


@login_required
def unit_attachment_upload_view(request, pk):
    """Upload documents/attachments for a unit."""
    unit = get_object_or_404(Unit, pk=pk)
    if request.method == 'POST':
        from .models import UnitAttachment
        files = request.FILES.getlist('attachments')
        title = request.POST.get('title', '')
        for f in files:
            UnitAttachment.objects.create(
                unit=unit,
                file=f,
                title=title or f.name
            )
        messages.success(request, f'تم رفع {len(files)} ملف بنجاح.')
    return redirect('unit_detail', pk=pk)


@login_required
def unit_status_change_view(request, pk):
    """Change unit status and optionally assign a client."""
    unit = get_object_or_404(Unit, pk=pk)
    if request.method == 'POST':
        status_id = request.POST.get('status')
        client_id = request.POST.get('client')
        if status_id:
            new_status = get_object_or_404(UnitStatus, pk=status_id)
            unit.status = new_status
            if client_id and new_status.name in ['Reserved', 'Sold', 'محجوز', 'مباع']:
                unit.client_id = client_id
            else:
                unit.client = None
            unit.save()
            messages.success(request, 'تم تحديث حالة الوحدة بنجاح.')
    return redirect('unit_detail', pk=pk)


@login_required
def unit_convert_to_resale_view(request, pk):
    """Convert a unit into a Resale listing or update its resale terms."""
    unit = get_object_or_404(Unit, pk=pk)
    if not has_role(request.user, 'admin', 'sales_manager', 'sales_agent'):
        messages.error(request, 'ليس لديك صلاحية لإجراء هذا التعديل.')
        return redirect('unit_detail', pk=pk)

    if request.method == 'POST':
        from .forms import UnitResaleForm
        from django.utils import timezone
        post_data = request.POST.copy()
        for f in ['original_contract_price', 'paid_amount_to_developer', 'over_price', 'remaining_installments_amount', 'commission_amount']:
            if f in post_data and isinstance(post_data[f], str):
                post_data[f] = post_data[f].replace(',', '').strip()
        form = UnitResaleForm(post_data, instance=unit)
        if form.is_valid():
            resale_unit = form.save(commit=False)
            resale_unit.is_resale = True
            if not resale_unit.resale_listed_at:
                resale_unit.resale_listed_at = timezone.now()
            
            # If total resale price is computed, update unit.price
            if resale_unit.total_resale_price:
                resale_unit.price = resale_unit.total_resale_price
            
            # Set status to Available so it can be bought
            avail_status = UnitStatus.objects.filter(name__iexact='Available').first()
            if avail_status:
                resale_unit.status = avail_status
            
            resale_unit.save()
            messages.success(request, f'✅ تم طرح الوحدة "{unit.unit_number}" لإعادة البيع (Resale) بنجاح.')
        else:
            messages.error(request, f'بيانات غير صحيحة: {form.errors}')

    return redirect('unit_detail', pk=pk)


@login_required
def quick_reserve_unit_view(request, pk):
    """Quick reservation for a unit with deposit and expiry date."""
    unit = get_object_or_404(Unit, pk=pk)
    if request.method == 'POST':
        from .forms import QuickReservationForm
        from datetime import timedelta
        from django.utils import timezone
        from apps.notifications.models import Notification
        
        form = QuickReservationForm(request.POST)
        if form.is_valid():
            client = form.cleaned_data['client']
            deposit = form.cleaned_data.get('reservation_deposit')
            days = form.cleaned_data.get('reservation_days') or 7
            notes = form.cleaned_data.get('notes')
            
            res_status = UnitStatus.objects.filter(name__iexact='Reserved').first()
            if res_status:
                unit.status = res_status
            unit.client = client
            unit.reservation_deposit = deposit
            unit.reservation_expires_at = timezone.now().date() + timedelta(days=days)
            unit.reserved_by = request.user
            if notes:
                unit.description = f"{unit.description or ''}\n[حجز: {notes}]".strip()
            unit.save()

            # Create notification for client's assigned agent
            if client.assigned_to and client.assigned_to != request.user:
                Notification.objects.create(
                    user=client.assigned_to,
                    title="حجز وحدة لعميلك",
                    message=f"تم حجز الوحدة {unit.unit_number} بمشروع {unit.project.name} لعميلك {client.full_name}.",
                    notification_type="system",
                    url=f"/projects/units/{unit.pk}/"
                )

            messages.success(request, f'✅ تم حجز الوحدة "{unit.unit_number}" بنجاح للعميل "{client.full_name}".')
        else:
            messages.error(request, f'تعذر إتمام الحجز: {form.errors}')

    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    return redirect(next_url or f'/projects/units/{pk}/')


@login_required
def unit_cancel_reservation_view(request, pk):
    """Cancel unit reservation and revert status to Available."""
    unit = get_object_or_404(Unit, pk=pk)
    if not has_role(request.user, 'admin', 'sales_manager', 'sales_agent'):
        messages.error(request, 'ليس لديك صلاحية إلغاء الحجز.')
        return redirect('unit_detail', pk=pk)

    avail_status = UnitStatus.objects.filter(name__iexact='Available').first()
    if avail_status:
        unit.status = avail_status
    unit.client = None
    unit.reservation_deposit = None
    unit.reservation_expires_at = None
    unit.reserved_by = None
    unit.save()

    messages.success(request, f'تم إلغاء حجز الوحدة "{unit.unit_number}" وإعادتها لقائمة المتاح بنجاح.')
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    return redirect(next_url or f'/projects/units/{pk}/')


@login_required
def unit_sync_resale_from_contract_view(request, pk):
    """Sync paid amount and remaining installments for a resale unit from its latest contract/invoice."""
    unit = get_object_or_404(Unit, pk=pk)
    contract = unit.latest_contract
    if not contract:
        messages.warning(request, '⚠️ لم يتم العثور على عقد رسمي مسجل لهذه الوحدة.')
        return redirect('unit_detail', pk=pk)

    unit.paid_amount_to_developer = contract.paid_amount
    unit.remaining_installments_amount = contract.remaining_amount
    unit.original_contract_price = contract.total_amount
    if unit.is_resale and unit.total_resale_price:
        unit.price = unit.total_resale_price
    unit.save()

    messages.success(request, f'✅ تم تحديث الأرقام المالية للوحدة #{unit.unit_number} بنجاح من العقد (المدفوع: {contract.paid_amount:,.0f} ج.م، المتبقي: {contract.remaining_amount:,.0f} ج.م).')
    return redirect('unit_detail', pk=pk)


@login_required
def unit_cancel_resale_view(request, pk):
    """Cancel resale status and revert to Sold state."""
    unit = get_object_or_404(Unit, pk=pk)
    if request.method == 'POST':
        unit.is_resale = False
        sold_status = UnitStatus.objects.filter(name__iexact='Sold').first()
        if sold_status:
            unit.status = sold_status
        if unit.original_contract_price:
            unit.price = unit.original_contract_price
        unit.save()
        messages.success(request, f'✅ تم إلغاء طرح الوحدة #{unit.unit_number} من سوق الريسيل وإعادتها لحالة مباع.')
    return redirect('unit_detail', pk=pk)


# ─── Project Launches (Sales Phases) Views ──────────────────────────────

@login_required
def project_launch_create_view(request, project_pk):
    """Add a new sales launch / phase to a project."""
    project = get_object_or_404(Project, pk=project_pk)
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية لإضافة طروحات بيعية للمشروع.')
        return redirect('project_detail', pk=project_pk)

    if request.method == 'POST':
        form = ProjectLaunchForm(request.POST)
        if form.is_valid():
            launch = form.save(commit=False)
            launch.project = project
            launch.created_by = request.user
            launch.save()
            messages.success(request, f'✅ تم إضافة الطرح "{launch.name}" بنجاح.')
        else:
            messages.error(request, '⚠️ يرجى تصحيح الأخطاء في استمارة الطرح.')

    return redirect(f'/projects/{project_pk}/#tab-launches')


@login_required
def project_launch_update_view(request, pk):
    """Edit an existing sales launch."""
    launch = get_object_or_404(ProjectLaunch, pk=pk)
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية لتعديل بيانات الطرح.')
        return redirect('project_detail', pk=launch.project.pk)

    if request.method == 'POST':
        form = ProjectLaunchForm(request.POST, instance=launch)
        if form.is_valid():
            form.save()
            messages.success(request, f'✅ تم تحديث بيانات الطرح "{launch.name}" بنجاح.')
        else:
            messages.error(request, '⚠️ يرجى تصحيح الأخطاء في الاستمارة.')

    return redirect(f'/projects/{launch.project.pk}/#tab-launches')


@login_required
def project_launch_delete_view(request, pk):
    """Delete a sales launch (units are unlinked)."""
    launch = get_object_or_404(ProjectLaunch, pk=pk)
    project_id = launch.project.pk
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية لحذف الطرح.')
        return redirect('project_detail', pk=project_id)

    if request.method == 'POST':
        launch_name = launch.name
        launch.delete()
        messages.success(request, f'✅ تم حذف الطرح "{launch_name}" بنجاح.')

    return redirect(f'/projects/{project_id}/#tab-launches')


@login_required
def project_launch_status_toggle_view(request, pk, new_status):
    """Quickly change launch status (active, sold_out, closed, etc.)."""
    launch = get_object_or_404(ProjectLaunch, pk=pk)
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية لتعديل حالة الطرح.')
        return redirect('project_detail', pk=launch.project.pk)

    valid_statuses = dict(ProjectLaunch.STATUS_CHOICES)
    if new_status in valid_statuses:
        launch.status = new_status
        launch.save()
        messages.success(request, f'✅ تم تغيير حالة الطرح "{launch.name}" إلى: {valid_statuses[new_status]}.')

    return redirect(f'/projects/{launch.project.pk}/#tab-launches')


# ─── Project Milestones & Construction Progress Views ────────────────────

@login_required
def project_milestone_create_view(request, project_pk):
    """Add a new construction milestone to a project."""
    project = get_object_or_404(Project, pk=project_pk)
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية لإضافة مراحل تنفيذ للمشروع.')
        return redirect('project_detail', pk=project_pk)

    if request.method == 'POST':
        form = ProjectMilestoneForm(request.POST, request.FILES)
        if form.is_valid():
            milestone = form.save(commit=False)
            milestone.project = project
            milestone.created_by = request.user
            milestone.save()

            if milestone.progress_percentage > 0:
                MilestoneProgressUpdate.objects.create(
                    milestone=milestone,
                    progress_percentage=milestone.progress_percentage,
                    notes='تسجيل مبدئي لمرحلة التنفيذ',
                    photo=milestone.featured_image,
                    created_by=request.user
                )

            messages.success(request, f'✅ تم إضافة مرحلة التنفيذ "{milestone.title}" بنجاح.')
        else:
            messages.error(request, '⚠️ يرجى تصحيح الأخطاء في استمارة مرحلة التنفيذ.')

    return redirect(f'/projects/{project_pk}/#tab-milestones')


@login_required
def project_milestone_update_view(request, pk):
    """Edit milestone details."""
    milestone = get_object_or_404(ProjectMilestone, pk=pk)
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية لتعديل مرحلة التنفيذ.')
        return redirect('project_detail', pk=milestone.project.pk)

    if request.method == 'POST':
        form = ProjectMilestoneForm(request.POST, request.FILES, instance=milestone)
        if form.is_valid():
            milestone = form.save()
            messages.success(request, f'✅ تم تحديث مرحلة التنفيذ "{milestone.title}" بنجاح.')
        else:
            messages.error(request, '⚠️ يرجى تصحيح أخطاء الاستمارة.')

    return redirect(f'/projects/{milestone.project.pk}/#tab-milestones')


@login_required
def project_milestone_delete_view(request, pk):
    """Delete a construction milestone."""
    milestone = get_object_or_404(ProjectMilestone, pk=pk)
    project_id = milestone.project.pk
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية لحذف مرحلة التنفيذ.')
        return redirect('project_detail', pk=project_id)

    if request.method == 'POST':
        title = milestone.title
        milestone.delete()
        messages.success(request, f'✅ تم حذف مرحلة التنفيذ "{title}" بنجاح.')

    return redirect(f'/projects/{project_id}/#tab-milestones')


@login_required
def project_milestone_progress_update_view(request, pk):
    """Log a new progress report / photo update for a milestone."""
    milestone = get_object_or_404(ProjectMilestone, pk=pk)
    if not has_role(request.user, 'admin', 'sales_manager', 'sales_agent'):
        messages.error(request, 'ليس لديك صلاحية لتسجيل تحديثات الموقع.')
        return redirect('project_detail', pk=milestone.project.pk)

    if request.method == 'POST':
        form = MilestoneProgressUpdateForm(request.POST, request.FILES)
        if form.is_valid():
            update = form.save(commit=False)
            update.milestone = milestone
            update.created_by = request.user
            update.save()

            # Update milestone current percentage and status
            milestone.progress_percentage = update.progress_percentage
            if update.photo:
                milestone.featured_image = update.photo
            if update.progress_percentage >= 100:
                milestone.status = 'completed'
                from django.utils import timezone
                if not milestone.actual_completion_date:
                    milestone.actual_completion_date = timezone.now().date()
            elif update.progress_percentage > 0 and milestone.status == 'not_started':
                milestone.status = 'in_progress'
            milestone.save()

            messages.success(request, f'✅ تم تسجيل تحديث إنجاز للمرحلة "{milestone.title}" بنسبة {update.progress_percentage}%.')
        else:
            messages.error(request, '⚠️ يرجى إدخال البيانات بصورة صحيحة.')

    return redirect(f'/projects/{milestone.project.pk}/#tab-milestones')


# ─── Project Payment Plans Views ─────────────────────────────────────────

@login_required
def project_payment_plan_create_view(request, project_pk):
    """Add a new payment plan template to a project directly from the project detail page modal."""
    project = get_object_or_404(Project, pk=project_pk)
    if not has_role(request.user, 'admin', 'sales_manager', 'general_manager') and not request.user.is_superuser:
        messages.error(request, 'ليس لديك صلاحية لإضافة خطط سداد للمشروع.')
        return redirect('project_detail', pk=project_pk)

    if request.method == 'POST':
        form = ProjectPaymentPlanForm(request.POST)
        if form.is_valid():
            plan = form.save(commit=False)
            plan.project = project
            if not plan.name:
                plan.name = plan.name_ar
            plan.save()
            messages.success(request, f'✅ تم إضافة خطة السداد "{plan.name_ar}" للمشروع بنجاح.')
        else:
            errors = ' - '.join([f'{f}: {e[0]}' for f, e in form.errors.items()])
            messages.error(request, f'⚠️ تعذر حفظ خطة السداد: {errors}')

    return redirect(f'/projects/{project_pk}/#tab-payment-plans')


@login_required
def project_payment_plan_delete_view(request, pk):
    """Delete a payment plan template from a project."""
    from apps.payments.models import PaymentPlanTemplate
    plan = get_object_or_404(PaymentPlanTemplate, pk=pk)
    project_id = plan.project.pk
    if not has_role(request.user, 'admin', 'sales_manager', 'general_manager') and not request.user.is_superuser:
        messages.error(request, 'ليس لديك صلاحية لحذف خطة السداد.')
        return redirect('project_detail', pk=project_id)

    if request.method == 'POST':
        plan_name = plan.name_ar
        plan.delete()
        messages.success(request, f'✅ تم حذف خطة السداد "{plan_name}" بنجاح.')

    return redirect(f'/projects/{project_id}/#tab-payment-plans')


