"""
VoIP Context Processor - Injects VoIP status and user extension to templates.
"""
from apps.voip.models import VoIPConfig, UserVoIPExtension


def voip_context(request):
    """Provides voip configuration status and current user extension to templates"""
    if not request.user.is_authenticated:
        return {'sys_voip_active': False}

    config = VoIPConfig.get_solo()
    if not config.is_active:
        return {
            'sys_voip_active': False,
            'sys_voip_config': config
        }

    user_ext = UserVoIPExtension.objects.filter(user=request.user).first()

    return {
        'sys_voip_active': True,
        'sys_voip_config': config,
        'user_voip_extension': user_ext,
    }
