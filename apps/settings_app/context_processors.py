"""Context processor for global system settings."""
from django.core.cache import cache


def system_settings(request):
    """Make system settings available in all templates."""
    settings = cache.get('system_settings')
    if settings is None:
        from .models import SystemSettings
        try:
            settings_obj = SystemSettings.get_settings()
            settings = {
                'sys_company_name': settings_obj.company_name,
                'sys_currency_code': settings_obj.currency_code,
                'sys_currency_symbol': settings_obj.currency_symbol,
                'sys_items_per_page': settings_obj.items_per_page,
            }
        except Exception:
            settings = {
                'sys_company_name': 'AQAR CRM',
                'sys_currency_code': 'EGP',
                'sys_currency_symbol': 'ج.م',
                'sys_items_per_page': 25,
            }
        cache.set('system_settings', settings, 3600)
    return settings
