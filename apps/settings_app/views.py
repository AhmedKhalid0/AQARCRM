"""Settings Views"""
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.accounts.permissions import has_role
from .models import SystemSettings, DynamicChoice, DynamicChoiceOption

@login_required
def settings_dashboard_view(request):
    if not has_role(request.user, 'admin'):
        messages.error(request, 'ليس لديك صلاحية الوصول.')
        return redirect('dashboard')
    sys_settings = SystemSettings.get_settings()
    dynamic_choices = DynamicChoice.objects.prefetch_related('options').filter(is_active=True)
    context = {
        'sys_settings': sys_settings,
        'dynamic_choices': dynamic_choices,
    }
    return render(request, 'settings_app/settings_dashboard.html', context)
