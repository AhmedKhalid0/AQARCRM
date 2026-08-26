"""
Decorators for Modular Feature Access & SaaS Plan Enforcement.
"""
from functools import wraps
from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponseForbidden
from django.contrib import messages


def require_module(module_name: str):
    """
    Decorator to restrict view access based on the tenant's SubscriptionPlan.
    If the module is disabled for the current company:
      - Returns 403 JSON response for HTMX / AJAX requests.
      - Renders 'settings_app/module_locked.html' with upgrade prompt for standard browser requests.
    """
    MODULE_LABELS = {
        'ai_assistant': 'المساعد التحليلي الذكي (AI Assistant)',
        'ai': 'المساعد التحليلي الذكي (AI Assistant)',
        'whatsapp': 'صندوق محادثات ورسائل الواتساب (WhatsApp)',
        'sms': 'بوابة الرسائل النصية القصيرة (SMS)',
        'voip': 'السنترال والمكالمات السحابية (VoIP PBX)',
        'meta_leads': 'ربط واستيراد إعلانات ميتا (Facebook Lead Ads)',
        'automation': 'محرك الأتمتة وسير العمل (Automation Engine)',
        'cheques': 'إدارة وحوافظ الشيكات (Cheques Module)',
        'commissions': 'إدارة عمولات الوسطاء والمسوقين (Commissions & Brokers)',
        'brokers': 'إدارة عمولات الوسطاء والمسوقين (Commissions & Brokers)',
        'reports_advanced': 'التقارير المالية والتدفقات النقدية المتقدمة',
    }

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            # Superusers always have full access for debugging and support
            if getattr(request.user, 'is_superuser', False):
                return view_func(request, *args, **kwargs)

            from apps.settings_app.models import SystemSettings
            sys_settings = SystemSettings.get_settings()

            if not sys_settings.is_module_enabled(module_name):
                label = MODULE_LABELS.get(module_name, module_name)
                plan = sys_settings.subscription_plan

                # If AJAX or HTMX request
                if request.headers.get('HX-Request') or request.headers.get('Accept') == 'application/json':
                    return JsonResponse({
                        'error': f'ميزة "{label}" غير مشمولة في باقة اشتراككم الحالية.',
                        'module': module_name,
                        'upgrade_required': True,
                    }, status=403)

                # Standard HTML view
                return render(request, 'settings_app/module_locked.html', {
                    'module_code': module_name,
                    'module_label': label,
                    'plan': plan,
                }, status=403)

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator
