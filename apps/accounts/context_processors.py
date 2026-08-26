"""
Context Processors for User Permissions and Dynamic Modules
"""
from apps.accounts.permissions import MODULES_REGISTRY


def user_permissions_context(request):
    """
    Exposes dynamic module access and granular permissions to all Django templates.
    Usage in templates:
        {% if user_modules.finance %} ... {% endif %}
        {% if user_perms.finance.collect_installment %} ... {% endif %}
        {% if user_modules.leads %} ... {% endif %}
    """
    if not request.user.is_authenticated:
        return {
            'user_modules': {},
            'user_perms': {},
            'user_scopes': {},
            'crm_modules_registry': MODULES_REGISTRY,
        }

    profile = getattr(request.user, 'profile', None)
    if not profile or not profile.is_active:
        # Fallback for superuser without profile
        if request.user.is_superuser:
            full_modules = {m['id']: True for m in MODULES_REGISTRY}
            full_perms = {m['id']: {a['id']: True for a in m['actions']} for m in MODULES_REGISTRY}
            full_scopes = {m['id']: 'all' for m in MODULES_REGISTRY}
            return {
                'user_modules': full_modules,
                'user_perms': full_perms,
                'user_scopes': full_scopes,
                'crm_modules_registry': MODULES_REGISTRY,
            }
        return {
            'user_modules': {},
            'user_perms': {},
            'user_scopes': {},
            'crm_modules_registry': MODULES_REGISTRY,
        }

    user_modules = {}
    user_perms = {}
    user_scopes = {}

    for module in MODULES_REGISTRY:
        mod_id = module['id']
        has_access = profile.can_access_module(mod_id)
        user_modules[mod_id] = has_access
        user_scopes[mod_id] = profile.get_scope(mod_id)

        mod_actions = {}
        for action in module['actions']:
            act_id = action['id']
            mod_actions[act_id] = profile.has_perm(mod_id, act_id)
        user_perms[mod_id] = mod_actions

    return {
        'user_modules': user_modules,
        'user_perms': user_perms,
        'user_scopes': user_scopes,
        'crm_modules_registry': MODULES_REGISTRY,
    }
