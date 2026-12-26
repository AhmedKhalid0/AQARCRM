"""
VoIP Manager - Central Orchestrator for all VoIP & Call Center Operations.
Handles Outbound Click-to-Call, Inbound Routing, Missed Calls Automation,
SLA Callback Tasks, and WhatsApp Auto-Apology Messaging.
"""
import uuid
import logging
from django.utils import timezone
from datetime import timedelta
from apps.voip.models import VoIPConfig, UserVoIPExtension, CallRecord
from apps.voip.services.inbound_router import get_or_create_inbound_lead, select_agent_for_inbound_call
from apps.voip.services.asterisk_service import AsteriskAMIService
from apps.voip.services.twilio_service import TwilioVoiceService
from apps.voip.services.ai_call_analyzer import analyze_call_with_ai
from apps.activities.models import Activity, ActivityType
from apps.leads.models import Lead

logger = logging.getLogger(__name__)


def initiate_outbound_call(user, phone_number, lead=None):
    """
    Initiates an outbound Click-to-Call request from an agent to a phone number or Lead.
    """
    config = VoIPConfig.get_solo()
    if not config.is_active:
        return {
            'status': 'error',
            'message': 'موديول السنترال والمكالمات معطل حالياً من إعدادات النظام.'
        }

    # Ensure phone number
    if not phone_number and lead:
        phone_number = lead.phone or lead.phone_alt

    if not phone_number:
        return {'status': 'error', 'message': 'رقم هاتف العميل غير متوفر.'}

    # Get user extension if available
    user_ext = getattr(user, 'voip_extension', None)
    extension_num = user_ext.extension_number if user_ext else '101'

    call_id = f"CALL-{uuid.uuid4().hex[:10].upper()}"

    # Create initial CallRecord
    call_record = CallRecord.objects.create(
        call_id=call_id,
        direction='outbound',
        call_status='answered',
        agent=user,
        lead=lead,
        caller_number=extension_num,
        destination_number=str(phone_number),
        start_time=timezone.now(),
    )

    provider = config.provider

    # 1. Mock Simulator
    if provider == 'mock':
        return {
            'status': 'success',
            'provider': 'mock',
            'call_id': call_id,
            'message': f'تم بدء محاكاة الاتصال بالرقم {phone_number} بنجاح.',
            'lead_id': lead.id if lead else None,
            'lead_name': lead.full_name if lead else str(phone_number),
        }

    # 2. Asterisk AMI / FreePBX
    elif provider in ['asterisk_ami', 'freepbx', 'grandstream', 'sip_trunk']:
        ami = AsteriskAMIService(config)
        res = ami.originate_call(extension_num, phone_number, config.company_caller_id)
        if res.get('status') == 'success':
            return {
                'status': 'success',
                'provider': provider,
                'call_id': call_id,
                'message': f'جاري رنين تحويلتك ({extension_num}) لربط المكالمة بالعميل {phone_number}...',
            }
        else:
            call_record.call_status = 'failed'
            call_record.save()
            return {'status': 'error', 'message': f"فشل بدء الاتصال عبر السنترال: {res.get('message')}"}

    # 3. Twilio Cloud
    elif provider == 'twilio':
        tw = TwilioVoiceService(config)
        res = tw.originate_call(extension_num, phone_number)
        if res.get('status') == 'success':
            return {
                'status': 'success',
                'provider': 'twilio',
                'call_id': call_id,
                'twilio_sid': res.get('call_sid'),
                'message': f'جاري الاتصال السحابي بالرقم {phone_number}...',
            }
        else:
            call_record.call_status = 'failed'
            call_record.save()
            return {'status': 'error', 'message': f"فشل الاتصال السحابي: {res.get('message')}"}

    return {'status': 'error', 'message': f'مزود الخدمة {provider} غير مدعوم.'}


def handle_inbound_call_event(caller_number, destination_number=None, call_id=None):
    """
    Handles an incoming call event from PBX / SIP Trunk.
    - Matches or auto-creates the Lead.
    - Decides agent routing.
    - Handles after-hours routing if outside working hours.
    """
    config = VoIPConfig.get_solo()
    call_id = call_id or f"IN-{uuid.uuid4().hex[:10].upper()}"

    # 1. Lead lookup or auto-creation
    lead, was_created = get_or_create_inbound_lead(caller_number)

    # 2. Check working hours
    is_work_time = config.is_during_working_hours()
    
    if not is_work_time:
        # After-hours handling
        call_record = CallRecord.objects.create(
            call_id=call_id,
            direction='inbound',
            call_status='voicemail',
            lead=lead,
            caller_number=str(caller_number),
            destination_number=str(destination_number or config.company_caller_id),
            start_time=timezone.now(),
            agent_notes="مكالمة واردة خارج أوقات العمل الرسمية."
        )
        
        # Trigger after-hours automation (WhatsApp catalog engagement)
        if config.after_hours_action == 'whatsapp_reply' or config.auto_whatsapp_on_missed:
            send_missed_call_whatsapp(lead or caller_number, is_after_hours=True)

        return {
            'status': 'after_hours',
            'action': config.after_hours_action,
            'message': config.after_hours_message_ar,
            'call_id': call_id,
            'lead_id': lead.id if lead else None,
            'forward_number': config.after_hours_forward_number
        }

    # 3. Select Target Agent
    target_agent_ext = select_agent_for_inbound_call(lead)
    assigned_user = None

    if isinstance(target_agent_ext, UserVoIPExtension):
        assigned_user = target_agent_ext.user
    elif isinstance(target_agent_ext, list) and target_agent_ext:
        assigned_user = target_agent_ext[0].user

    # Create CallRecord
    call_record = CallRecord.objects.create(
        call_id=call_id,
        direction='inbound',
        call_status='answered',
        agent=assigned_user,
        lead=lead,
        caller_number=str(caller_number),
        destination_number=str(destination_number or config.company_caller_id),
        start_time=timezone.now(),
    )

    return {
        'status': 'success',
        'call_id': call_id,
        'lead_id': lead.id if lead else None,
        'lead_name': lead.full_name if lead else str(caller_number),
        'target_extension': target_agent_ext.extension_number if isinstance(target_agent_ext, UserVoIPExtension) else 'ALL',
        'agent_id': assigned_user.id if assigned_user else None,
        'agent_name': assigned_user.get_full_name() if assigned_user else 'غير محدد',
    }


def handle_call_completion(call_id, duration_seconds=0, status='answered', recording_file=None, notes=''):
    """
    Finalizes a call, records duration and audio, handles missed call SLA/WhatsApp,
    and runs AI Call Intelligence if enabled.
    """
    call_record = CallRecord.objects.filter(call_id=call_id).first()
    if not call_record:
        logger.warning(f"CallRecord not found for call_id={call_id}")
        return None

    call_record.duration_seconds = int(duration_seconds)
    call_record.call_status = status
    call_record.end_time = timezone.now()
    if notes:
        call_record.agent_notes = notes
    if recording_file:
        call_record.recording_file = recording_file

    call_record.save()

    config = VoIPConfig.get_solo()

    # 1. Missed Call Handling (Missed / No Answer / Busy)
    if status in ['missed', 'no_answer']:
        # Auto WhatsApp Apology
        if config.auto_whatsapp_on_missed:
            send_missed_call_whatsapp(call_record.lead or call_record.caller_number)

        # Create SLA Callback Task
        create_sla_callback_task(call_record)

    # 2. AI Call Intelligence Analysis
    if config.auto_ai_analysis and status == 'answered':
        analyze_call_with_ai(call_record)

    return call_record


def send_missed_call_whatsapp(lead_or_phone, is_after_hours=False):
    """
    Sends an automated WhatsApp apology/engagement message for missed or after-hours calls.
    Integrates with apps.whatsapp if configured.
    """
    config = VoIPConfig.get_solo()
    phone = lead_or_phone.phone if isinstance(lead_or_phone, Lead) else str(lead_or_phone)
    if not phone:
        return False

    try:
        from apps.whatsapp.services import WhatsAppCloudApiService
        
        company_name = "عقار CRM"
        from apps.settings_app.models import SystemSettings
        sys_settings = SystemSettings.objects.first()
        if sys_settings and sys_settings.company_name:
            company_name = sys_settings.company_name

        if is_after_hours:
            msg = f"أهلاً بحضرتك في {company_name}، نعتذر لعدم الرد لانتهاء مواعيد العمل الرسمية اليوم. يسعدنا اطلاعك على أحدث المشروعات والعروض المتاحة، وسيقوم مستشارك العقاري بالتواصل معك صباح الغد."
        else:
            msg = config.missed_call_whatsapp_template.format(company_name=company_name)

        lead_obj = lead_or_phone if isinstance(lead_or_phone, Lead) else None
        res = WhatsAppCloudApiService.send_text_message(recipient_phone=phone, message_text=msg, lead=lead_obj)
        logger.info(f"Sent auto missed call WhatsApp to {phone}: {res}")
        return True
    except Exception as e:
        logger.info(f"WhatsApp auto-response skipped or failed: {str(e)}")
        return False


def create_sla_callback_task(call_record):
    """
    Creates an urgent Callback Activity task with SLA countdown for the assigned agent.
    """
    config = VoIPConfig.get_solo()
    lead = call_record.lead
    if not lead:
        return None

    act_type, _ = ActivityType.objects.get_or_create(
        name='Call',
        defaults={'name_ar': 'مكالمة هاتفية', 'icon': 'bi-telephone', 'color': '#dc2626'}
    )

    due_time = timezone.now() + timedelta(minutes=config.missed_call_sla_minutes)

    task = Activity.objects.create(
        lead=lead,
        activity_type=act_type,
        title=f"⚠️ مكالمة فائتة عاجلة - إعادة الاتصال بـ {lead.full_name}",
        description=f"مكالمة هاتفية واردة لم يُرد عليها بتاريخ {timezone.localtime().strftime('%H:%M')}. مهلة الـ SLA المحددة للمعاودة: {config.missed_call_sla_minutes} دقيقة.",
        scheduled_at=due_time,
        priority='urgent',
        assigned_to=call_record.agent or lead.assigned_to,
        created_by=call_record.agent
    )
    logger.info(f"Created SLA Callback task id={task.id} for lead={lead.id}")
    return task
