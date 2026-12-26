from functools import wraps
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db.models import Sum, Count
from django.http import JsonResponse
from .models import Tenant, TenantBackup
from .forms import TenantCreationForm, TenantUpdateForm
from .services.provisioner_service import TenantProvisionerService
from apps.settings_app.models import SubscriptionPlan


def _admin_required(view_func):
    """
    Requires user to be an authenticated platform superuser.
    Explicitly blocks external broker accounts and regular tenant admins.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if hasattr(request.user, 'broker_employee_profile') or not request.user.is_superuser:
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return _wrapped_view



@login_required
@_admin_required
def saas_dashboard_view(request):
    """Main SaaS Master Dashboard showing all tenant companies, global revenue, and AI consumption."""
    tenants = Tenant.objects.select_related('plan').all()
    
    # Global KPIs
    total_tenants_count = tenants.count()
    active_tenants_count = tenants.filter(status__in=['active', 'trial']).count()
    suspended_tenants_count = tenants.filter(status='suspended').count()
    
    total_ai_tokens_consumed = tenants.aggregate(total=Sum('ai_tokens_used_this_month'))['total'] or 0
    total_ai_quota_allocated = tenants.aggregate(total=Sum('ai_monthly_token_quota'))['total'] or 0
    
    # Storage Quotas & Consumption KPIs
    total_storage_used_bytes = tenants.aggregate(total=Sum('storage_used_bytes'))['total'] or 0
    total_storage_used_gb = round(total_storage_used_bytes / (1024 * 1024 * 1024), 2)
    total_storage_quota_gb = tenants.aggregate(total=Sum('storage_quota_gb'))['total'] or 0
    total_storage_files = tenants.aggregate(total=Sum('storage_files_count'))['total'] or 0

    # Calculate estimated monthly ARR/MRR
    mrr_total = sum(t.plan.price for t in tenants if t.plan and t.is_active)
    
    # Plans for quick filter
    plans = SubscriptionPlan.objects.filter(is_active=True)
    recent_backups = TenantBackup.objects.select_related('tenant').order_by('-created_at')[:10]

    context = {
        'tenants': tenants,
        'total_tenants_count': total_tenants_count,
        'active_tenants_count': active_tenants_count,
        'suspended_tenants_count': suspended_tenants_count,
        'total_ai_tokens_consumed': total_ai_tokens_consumed,
        'total_ai_quota_allocated': total_ai_quota_allocated,
        'total_storage_used_gb': total_storage_used_gb,
        'total_storage_quota_gb': total_storage_quota_gb,
        'total_storage_files': total_storage_files,
        'mrr_total': mrr_total,
        'plans': plans,
        'recent_backups': recent_backups,
        'creation_form': TenantCreationForm(),
    }
    return render(request, 'saas_master/master_dashboard.html', context)


@login_required
@_admin_required
def saas_tenant_create_view(request):
    """Handles submission of the new tenant provisioning form."""
    if request.method == 'POST':
        form = TenantCreationForm(request.POST)
        if form.is_valid():
            try:
                data = form.cleaned_data
                tenant, res = TenantProvisionerService.provision_new_tenant(
                    name_ar=data['name_ar'],
                    name_en=data.get('name_en', ''),
                    slug=data['slug'],
                    primary_domain=data['primary_domain'],
                    custom_domain=data.get('custom_domain'),
                    plan=data.get('plan'),
                    plan_code=data.get('plan_code', 'pro'),
                    admin_email=data.get('admin_email'),
                    admin_password=data.get('admin_password'),
                    admin_name=data.get('admin_name', 'مدير النظام'),
                    contact_person=data.get('contact_person', ''),
                    contact_phone=data.get('contact_phone', ''),
                    ai_monthly_quota=data.get('ai_monthly_token_quota', 2000000),
                    storage_quota_gb=data.get('storage_quota_gb', 10),
                    notes=data.get('notes', ''),
                    issue_ssl=data.get('issue_ssl', False),
                )
                messages.success(request, f"تم إنشاء وتهيئة شركة '{tenant.name_ar}' بنجاح! الرابط: http://{tenant.primary_domain}")
                return redirect('saas_master:dashboard')
            except Exception as e:
                messages.error(request, f"حدث خطأ أثناء تهيئة الشركة: {e}")
        else:
            messages.error(request, "يرجى مراجعة البيانات المدخلة وتصحيح الأخطاء.")
    return redirect('saas_master:dashboard')


@login_required
@_admin_required
def saas_tenant_edit_view(request, tenant_id):
    """View and edit tenant settings, plan, and quota."""
    tenant = get_object_or_404(Tenant, pk=tenant_id)
    if request.method == 'POST':
        form = TenantUpdateForm(request.POST, instance=tenant)
        if form.is_valid():
            form.save()
            messages.success(request, f"تم تحديث بيانات شركة '{tenant.name_ar}' بنجاح.")
            return redirect('saas_master:dashboard')
    else:
        form = TenantUpdateForm(instance=tenant)

    context = {
        'tenant': tenant,
        'form': form,
    }
    return render(request, 'saas_master/tenant_edit.html', context)


@login_required
@_admin_required
@require_POST
def saas_tenant_toggle_status_view(request, tenant_id):
    """Toggles a tenant status between active and suspended (POST-only)."""
    tenant = get_object_or_404(Tenant, pk=tenant_id)
    new_status = 'suspended' if tenant.status == 'active' else 'active'
    
    try:
        TenantProvisionerService.toggle_tenant_status(tenant, new_status)
        action_name = "تعليق" if new_status == 'suspended' else "تفعيل"
        messages.success(request, f"تم {action_name} حساب شركة '{tenant.name_ar}' بنجاح.")
    except Exception as e:
        messages.error(request, f"تعذر تغيير حالة الشركة: {e}")

    return redirect('saas_master:dashboard')


@login_required
@_admin_required
@require_POST
def saas_tenant_backup_view(request, tenant_id):
    """Triggers an instant database backup for the specified tenant (POST-only)."""
    tenant = get_object_or_404(Tenant, pk=tenant_id)
    try:
        backup = TenantProvisionerService.create_tenant_backup(tenant, backup_type='manual')
        messages.success(request, f"تم إنشاء نسخة احتياطية لشركة '{tenant.name_ar}' بنجاح ({backup.file_size_mb} MB).")
    except Exception as e:
        messages.error(request, f"فشل إنشاء النسخة الاحتياطية: {e}")

    return redirect('saas_master:dashboard')


@login_required
@_admin_required
def saas_tenant_recharge_tokens_view(request, tenant_id):
    """Adds booster tokens to a tenant's extra balance."""
    tenant = get_object_or_404(Tenant, pk=tenant_id)
    if request.method == 'POST':
        try:
            amount = int(request.POST.get('amount', 0))
            if amount > 0:
                tenant.ai_extra_tokens_balance += amount
                tenant.save(update_fields=['ai_extra_tokens_balance', 'updated_at'])
                messages.success(request, f"تم شحن +{amount:,} توكن لشركة '{tenant.name_ar}' بنجاح.")
        except Exception as e:
            messages.error(request, f"خطأ في الشحن: {e}")
    return redirect('saas_master:dashboard')


@login_required
@_admin_required
def saas_tenant_update_storage_quota_view(request, tenant_id):
    """Updates cloud storage quota limit (in GB) for a tenant."""
    tenant = get_object_or_404(Tenant, pk=tenant_id)
    if request.method == 'POST':
        try:
            quota_gb = int(request.POST.get('storage_quota_gb', 10))
            if quota_gb > 0:
                tenant.storage_quota_gb = quota_gb
                tenant.save(update_fields=['storage_quota_gb', 'updated_at'])
                messages.success(request, f"تم تحديث كوتا مساحة التخزين السحابي لشركة '{tenant.name_ar}' إلى {quota_gb} GB بنجاح.")
        except Exception as e:
            messages.error(request, f"خطأ في تحديث مساحة التخزين: {e}")
    return redirect('saas_master:dashboard')
