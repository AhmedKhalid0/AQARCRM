"""
Projects Views - Template-based views.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count
from django.core.paginator import Paginator

from .models import Project, Unit, UnitType, UnitStatus, ProjectFile, ProjectImage
from .forms import ProjectForm, UnitForm
from apps.accounts.permissions import has_role


@login_required
def project_list_view(request):
    """List all projects as modern card dashboard."""
    projects = Project.objects.filter(is_active=True).prefetch_related(
        'units', 'units__status', 'images', 'files'
    ).annotate(
        unit_count=Count('units', filter=Q(units__is_active=True)),
    )

    search = request.GET.get('search', '')
    if search:
        projects = projects.filter(
            Q(name__icontains=search) | Q(location__icontains=search)
        )

    ownership = request.GET.get('ownership', '')
    if ownership == 'own':
        projects = projects.filter(is_own_project=True)
    elif ownership == 'external':
        projects = projects.filter(is_own_project=False)

    # Global stats
    total_projects = projects.count()
    total_all_units = Unit.objects.filter(is_active=True).count()
    total_available = Unit.objects.filter(is_active=True, status__name='Available').count()
    total_sold = Unit.objects.filter(is_active=True, status__name='Sold').count()

    context = {
        'projects': projects,
        'search': search,
        'ownership': ownership,
        'total_projects': total_projects,
        'total_all_units': total_all_units,
        'total_available': total_available,
        'total_sold': total_sold,
    }
    return render(request, 'projects/project_list.html', context)



@login_required
def unit_list_view(request):
    """List all units across all projects."""
    units = Unit.objects.filter(is_active=True).select_related('project', 'unit_type', 'status')

    search = request.GET.get('search', '')
    if search:
        units = units.filter(
            Q(unit_number__icontains=search) | 
            Q(project__name__icontains=search)
        )

    project_filter = request.GET.get('project', '')
    unit_type_filter = request.GET.get('unit_type', '')
    status_filter = request.GET.get('status', '')

    if project_filter:
        units = units.filter(project_id=project_filter)
    if unit_type_filter:
        units = units.filter(unit_type_id=unit_type_filter)
    if status_filter:
        units = units.filter(status_id=status_filter)

    # Total cards
    all_active_units = Unit.objects.filter(is_active=True)
    total_count = all_active_units.count()
    available_count = all_active_units.filter(status__name__in=['Available', 'متاح']).count()
    sold_count = all_active_units.filter(status__name__in=['Sold', 'مباع']).count()
    reserved_count = all_active_units.filter(status__name__in=['Reserved', 'محجوز']).count()

    paginator = Paginator(units, 24)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'units': page_obj,
        'page_obj': page_obj,
        'search': search,
        'projects': Project.objects.filter(is_active=True),
        'unit_types': UnitType.objects.filter(is_active=True),
        'unit_statuses': UnitStatus.objects.filter(is_active=True),
        'project_filter': project_filter,
        'unit_type_filter': unit_type_filter,
        'status_filter': status_filter,
        'total_count': total_count,
        'available_count': available_count,
        'sold_count': sold_count,
        'reserved_count': reserved_count,
    }
    return render(request, 'projects/unit_list.html', context)


@login_required
def project_detail_view(request, pk):
    """Project detail with units."""
    import json
    from django.db.models import Min, Max, Avg

    project = get_object_or_404(
        Project.objects.prefetch_related('units__unit_type', 'units__status', 'images', 'files'),
        pk=pk
    )

    units = project.units.filter(is_active=True).select_related('unit_type', 'status')

    # Unit filters
    unit_type_filter = request.GET.get('unit_type', '')
    status_filter = request.GET.get('status', '')

    filtered_units = units
    if unit_type_filter:
        filtered_units = filtered_units.filter(unit_type_id=unit_type_filter)
    if status_filter:
        filtered_units = filtered_units.filter(status_id=status_filter)

    # Calculate unit stats
    total_units = units.count()
    available_units = units.filter(status__name__iexact='Available').count()
    sold_units = units.filter(status__name__iexact='Sold').count()
    reserved_units = units.filter(status__name__iexact='Reserved').count()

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
    payment_plans = PaymentPlanTemplate.objects.filter(project=project, is_active=True)

    context = {
        'project': project,
        'units': filtered_units,
        'unit_types': UnitType.objects.filter(is_active=True),
        'unit_statuses': UnitStatus.objects.filter(is_active=True),
        'unit_type_filter': unit_type_filter,
        'status_filter': status_filter,
        'payment_plans': payment_plans,
        'stats': {
            'total': total_units,
            'available': available_units,
            'sold': sold_units,
            'reserved': reserved_units,
            'available_percent': round((available_units / total_units * 100), 1) if total_units > 0 else 0,
            'sold_percent': round((sold_units / total_units * 100), 1) if total_units > 0 else 0,
            'reserved_percent': round((reserved_units / total_units * 100), 1) if total_units > 0 else 0,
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
    for p in payment_plans:
        plans_json.append({
            'id': p.id,
            'name_ar': p.name_ar,
            'down_payment_type': p.down_payment_type,
            'down_payment_value': float(p.down_payment_value),
            'num_installments': p.num_installments,
            'installment_interval_months': p.installment_interval_months,
            'interest_rate': float(p.interest_rate),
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
    leads = Lead.objects.all().order_by('-created_at')[:100]  # Just recent ones or use search in future

    context = {
        'unit': unit,
        'pricing_plans': pricing_plans,
        'payment_plans': payment_plans,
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
    }
    return render(request, 'projects/unit_detail.html', context)


@login_required
def project_create_view(request):
    """Create new project."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية إضافة مشاريع.')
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
def unit_create_view(request, project_pk):
    """Create new unit within a project."""
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية إضافة وحدات.')
        return redirect('project_detail', pk=project_pk)

    project = get_object_or_404(Project, pk=project_pk)

    if request.method == 'POST':
        form = UnitForm(request.POST)
        if form.is_valid():
            unit = form.save(commit=False)
            unit.project = project
            unit.save()
            messages.success(request, f'تم إضافة الوحدة "{unit.unit_number}" بنجاح.')
            return redirect('project_detail', pk=project.pk)
    else:
        form = UnitForm()

    return render(request, 'projects/unit_form.html', {
        'form': form,
        'project': project,
        'title': f'إضافة وحدة - {project.name}',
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
