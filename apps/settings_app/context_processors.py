"""
Context Processors for System Settings, Modular Feature Flags, and Plan Toggles.
"""
from apps.settings_app.models import SystemSettings


def system_settings(request):
    """
    Exposes company settings, branding, and modular feature flags to all templates.
    """
    settings = SystemSettings.get_settings()
    plan = settings.subscription_plan

    return {
        'sys_settings': settings,
        'sys_company_name': settings.company_name,
        'sys_company_logo': settings.company_logo,
        'sys_currency_code': settings.currency_code,
        'sys_currency_symbol': settings.currency_symbol or 'ج.م',
        'tenant_plan': plan,
        # Modular Feature Flags
        'module_ai': settings.is_module_enabled('ai_assistant'),
        'module_whatsapp': settings.is_module_enabled('whatsapp'),
        'module_sms': settings.is_module_enabled('sms'),
        'module_voip': settings.is_module_enabled('voip'),
        'module_meta_leads': settings.is_module_enabled('meta_leads'),
        'module_automation': settings.is_module_enabled('automation'),
        'module_cheques': settings.is_module_enabled('cheques'),
        'module_commissions': settings.is_module_enabled('commissions'),
        'module_reports_advanced': settings.is_module_enabled('reports_advanced'),
    }


def modular_features_context(request):
    """Alias for backwards compatibility if referenced directly."""
    return system_settings(request)
