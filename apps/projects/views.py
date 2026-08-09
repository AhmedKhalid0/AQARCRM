"""
Projects Views - Template-based views.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Count

from .models import Project, Unit, UnitType, UnitStatus
from .forms import ProjectForm, UnitForm
from apps.accounts.permissions import has_role


@login_required
def project_list_view(request):
    """List all projects."""
    projects = Project.objects.filter(is_active=True).prefetch_related('units')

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

    context = {
        'projects': projects,
        'search': search,
        'ownership': ownership,
    }
    return render(request, 'projects/project_list.html', context)


@login_required
def project_detail_view(request, pk):
    """Project detail with units."""
    project = get_object_or_404(
        Project.objects.prefetch_related('units__unit_type', 'units__status', 'images'),
        pk=pk
    )

    units = project.units.filter(is_active=True).select_related('unit_type', 'status')

    # Unit filters
    unit_type_filter = request.GET.get('unit_type', '')
    status_filter = request.GET.get('status', '')

    if unit_type_filter:
        units = units.filter(unit_type_id=unit_type_filter)
    if status_filter:
        units = units.filter(status_id=status_filter)

    context = {
        'project': project,
        'units': units,
        'unit_types': UnitType.objects.filter(is_active=True),
        'unit_statuses': UnitStatus.objects.filter(is_active=True),
        'unit_type_filter': unit_type_filter,
        'status_filter': status_filter,
    }
    return render(request, 'projects/project_detail.html', context)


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
