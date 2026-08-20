"""
Inbound Call Router & Agent Distribution Engine.
Handles automatic lead lookup/creation and intelligent routing strategies:
- Dedicated/Sticky Agent
- Round-Robin Rotation
- Workload Balancing (Fewest calls today)
- Ring-All (Broadcast)
"""
import logging
from django.db.models import Count, Q
from django.utils import timezone
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.voip.models import VoIPConfig, UserVoIPExtension, CallRecord

logger = logging.getLogger(__name__)


def normalize_phone(phone_str):
    """Clean phone number string to digits only"""
    if not phone_str:
        return ''
    digits = ''.join(c for c in str(phone_str) if c.isdigit())
    if digits.startswith('20') and len(digits) == 12:
        return '0' + digits[2:]
    return digits


def get_or_create_inbound_lead(caller_number):
    """
    Finds existing lead by phone number or creates a new Lead record automatically.
    """
    clean_num = normalize_phone(caller_number)
    if not clean_num:
        return None, False

    # Search existing lead
    lead = Lead.objects.filter(
        Q(phone__icontains=clean_num) | Q(phone_alt__icontains=clean_num)
    ).first()

    if lead:
        return lead, False

    config = VoIPConfig.get_solo()
    if not config.auto_create_lead_on_unknown:
        return None, False

    # Create new inbound lead
    source, _ = LeadSource.objects.get_or_create(
        name='Inbound Call',
        defaults={'name_ar': 'اتصال هاتفي وارد (كول سنتر)'}
    )
    stage = Stage.objects.filter(is_default=True).first() or Stage.objects.first()
    if not stage:
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1, is_default=True)

    new_lead = Lead.objects.create(
        full_name=f"عميل اتصال وارد ({clean_num})",
        phone=clean_num,
        source=source,
        current_stage=stage,
        notes=f"تم إنشاء ملف العميل تلقائياً إثر اتصال هاتفي وارد بتاريخ {timezone.localtime().strftime('%Y/%m/%d %H:%M')}"
    )
    logger.info(f"Auto-created new lead id={new_lead.id} for caller {clean_num}")
    return new_lead, True


def select_agent_for_inbound_call(lead=None):
    """
    Selects the target sales agent extension based on configured routing strategy.
    Returns: UserVoIPExtension instance or list of extensions (for ring_all), or None.
    """
    config = VoIPConfig.get_solo()
    available_exts = UserVoIPExtension.objects.filter(
        is_available_for_calls=True,
        user__is_active=True
    ).select_related('user')

    if not available_exts.exists():
        logger.warning("No available VoIP extensions found for inbound call.")
        return None

    strategy = config.inbound_routing_strategy

    # 1. Dedicated / Sticky Agent Strategy
    if strategy == 'dedicated_agent' and lead and lead.assigned_to:
        agent_ext = available_exts.filter(user=lead.assigned_to).first()
        if agent_ext:
            return agent_ext
        # Fallback to round-robin if dedicated agent is busy/offline

    # 2. Ring-All (Broadcast to all active extensions)
    if strategy == 'ring_all':
        return list(available_exts)

    # 3. Workload Balancing (Fewest calls today)
    if strategy == 'workload':
        today = timezone.localtime().date()
        exts_with_count = available_exts.annotate(
            calls_count=Count(
                'user__voip_calls',
                filter=Q(user__voip_calls__start_time__date=today)
            )
        ).order_by('calls_count', 'id')
        return exts_with_count.first()

    # 4. Round-Robin Rotation (Default)
    today = timezone.localtime().date()
    last_call = CallRecord.objects.filter(
        start_time__date=today,
        direction='inbound',
        agent__isnull=False
    ).order_by('-start_time').first()

    if not last_call or not last_call.agent:
        return available_exts.first()

    ext_list = list(available_exts)
    try:
        last_idx = [e.user_id for e in ext_list].index(last_call.agent_id)
        next_idx = (last_idx + 1) % len(ext_list)
        return ext_list[next_idx]
    except ValueError:
        return available_exts.first()
