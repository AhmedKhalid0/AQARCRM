"""
VoIP App Views - Settings, Click-to-Call, Softphone endpoints,
Missed Calls Dashboard, and Call Log History.
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
from functools import wraps
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.http import JsonResponse, HttpResponse, HttpResponseForbidden
from django.contrib import messages
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import Q, Count

from .models import VoIPConfig, UserVoIPExtension, CallRecord
from .services.voip_manager import (
    initiate_outbound_call,
    handle_inbound_call_event,
    handle_call_completion,
)
from .services.ai_call_analyzer import analyze_call_with_ai
from apps.leads.models import Lead
from apps.settings_app.decorators import require_module

logger = logging.getLogger(__name__)


def forbid_broker_users(view_func):
    """Rejects external broker portal users from internal CRM VoIP endpoints."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if request.user.is_authenticated and hasattr(request.user, 'broker_employee_profile'):
            if (
                request.headers.get('Accept', '').startswith('application/json')
                or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            ):
                return JsonResponse({'status': 'error', 'message': 'غير مصرح لحسابات البروكرز بالوصول للسنترال.'}, status=403)
            return HttpResponseForbidden('غير مصرح لحسابات البروكرز بالوصول للسنترال.')
        return view_func(request, *args, **kwargs)
    return _wrapped


def _safe_referer_redirect(request, fallback_url_name: str):
    """Redirects to HTTP_REFERER only if it belongs to an allowed host."""
    referer = request.META.get('HTTP_REFERER', '')
    if referer and url_has_allowed_host_and_scheme(
        url=referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(referer)
    return redirect(fallback_url_name)


def _verify_twilio_signature(request, auth_token: str, provided_signature: str) -> bool:
    """Verifies Twilio X-Twilio-Signature HMAC-SHA1 request signature."""
    if not auth_token or not provided_signature:
        return False
    url = request.build_absolute_uri()
    data_str = url
    if request.POST:
        for key in sorted(request.POST.keys()):
            data_str += f"{key}{request.POST[key]}"
    computed = base64.b64encode(
        hmac.new(auth_token.encode('utf-8'), data_str.encode('utf-8'), hashlib.sha1).digest()
    ).decode('utf-8')
    return hmac.compare_digest(provided_signature, computed)


@login_required
@forbid_broker_users
@require_module('voip')
def voip_settings_view(request):
    """
    Control panel settings for VoIP & Call Center module.
    Allows enabling/disabling, provider selection, AMI/Cloud config,
    inbound routing, missed calls automation, and user extensions mapping.
    """
    # Permission check: staff / superuser or sales manager
    if not request.user.is_staff and not request.user.is_superuser:
        messages.error(request, 'غير مصرح لك بالوصول لإعدادات السنترال والكول سنتر.')
        return redirect('dashboard')

    config = VoIPConfig.get_solo()
    extensions = UserVoIPExtension.objects.select_related('user').all()
    all_users = User.objects.filter(is_active=True).order_by('first_name', 'username')

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'save_config':
            config.is_active = request.POST.get('is_active') == 'on'
            config.provider = request.POST.get('provider', 'mock')
            config.company_caller_id = request.POST.get('company_caller_id', '0233445566')

            # Local PBX
            config.server_host = request.POST.get('server_host', '127.0.0.1')
            config.server_port = int(request.POST.get('server_port') or 5060)
            config.ami_port = int(request.POST.get('ami_port') or 5038)
            config.ami_username = request.POST.get('ami_username', '')
            config.ami_secret = request.POST.get('ami_secret', '')
            config.webrtc_wss_url = request.POST.get('webrtc_wss_url', '')
            config.context_name = request.POST.get('context_name', 'from-internal')

            # Cloud
            config.account_sid = request.POST.get('account_sid', '')
            config.auth_token = request.POST.get('auth_token', '')
            config.from_number = request.POST.get('from_number', '')

            # Routing & Working hours
            config.inbound_routing_strategy = request.POST.get('inbound_routing_strategy', 'dedicated_agent')
            config.working_hours_start = request.POST.get('working_hours_start', '09:00')
            config.working_hours_end = request.POST.get('working_hours_end', '18:00')
            config.after_hours_action = request.POST.get('after_hours_action', 'voicemail_lead')
            config.after_hours_forward_number = request.POST.get('after_hours_forward_number', '')
            config.after_hours_message_ar = request.POST.get('after_hours_message_ar', '')

            # Missed calls & AI
            config.auto_create_lead_on_unknown = request.POST.get('auto_create_lead_on_unknown') == 'on'
            config.auto_whatsapp_on_missed = request.POST.get('auto_whatsapp_on_missed') == 'on'
            config.missed_call_whatsapp_template = request.POST.get('missed_call_whatsapp_template', '')
            config.missed_call_sla_minutes = int(request.POST.get('missed_call_sla_minutes') or 15)
            config.auto_ai_analysis = request.POST.get('auto_ai_analysis') == 'on'
            config.ai_api_key = request.POST.get('ai_api_key', '')

            config.save()
            messages.success(request, 'تم حفظ وتحديث إعدادات السنترال والكول سنتر بنجاح ✅')
            return redirect('voip:settings')

        elif action == 'save_extension':
            user_id = request.POST.get('user_id')
            ext_num = request.POST.get('extension_number')
            sip_pass = (request.POST.get('sip_password') or '').strip() or secrets.token_urlsafe(12)
            forward_mob = request.POST.get('forward_to_mobile', '')
            webrtc_on = request.POST.get('is_webrtc_enabled') == 'on'

            target_user = get_object_or_404(User, id=user_id)
            UserVoIPExtension.objects.update_or_create(
                user=target_user,
                defaults={
                    'extension_number': ext_num,
                    'sip_password': sip_pass,
                    'forward_to_mobile': forward_mob,
                    'is_webrtc_enabled': webrtc_on,
                }
            )
            messages.success(request, f'تم ربط التحويلة {ext_num} للمستخدم {target_user.username} بنجاح.')
            return redirect('voip:settings')

        elif action == 'delete_extension':
            ext_id = request.POST.get('extension_id')
            UserVoIPExtension.objects.filter(id=ext_id).delete()
            messages.info(request, 'تم حذف التحويلة بنجاح.')
            return redirect('voip:settings')

    context = {
        'config': config,
        'extensions': extensions,
        'all_users': all_users,
    }
    return render(request, 'voip/settings.html', context)


@login_required
@forbid_broker_users
@require_module('voip')
def initiate_call_view(request):
    """
    API endpoint for Click-to-Call initiation from any button or dialpad.
    """
    phone = request.GET.get('phone') or request.POST.get('phone')
    lead_id = request.GET.get('lead_id') or request.POST.get('lead_id')
    
    lead = None
    if lead_id:
        lead = Lead.objects.filter(id=lead_id).first()

    if not phone and lead:
        phone = lead.phone or lead.phone_alt

    if not phone:
        return JsonResponse({'status': 'error', 'message': 'رقم الهاتف مطلوب لبدء الاتصال.'}, status=400)

    result = initiate_outbound_call(request.user, phone, lead)
    status_code = 200 if result.get('status') == 'success' else 400
    return JsonResponse(result, status=status_code)


@login_required
@forbid_broker_users
def hangup_call_view(request):
    """
    Finalizes a call, records duration and notes.
    """
    if request.method == 'POST':
        call_id = request.POST.get('call_id')
        duration = request.POST.get('duration_seconds', 0)
        status = request.POST.get('status', 'answered')
        notes = request.POST.get('notes', '')

        rec = handle_call_completion(
            call_id=call_id,
            duration_seconds=duration,
            status=status,
            notes=notes
        )

        if rec:
            return JsonResponse({
                'status': 'success',
                'call_id': rec.call_id,
                'duration': rec.duration_formatted,
                'summary': rec.call_summary,
                'sentiment': rec.sentiment,
            })
        return JsonResponse({'status': 'error', 'message': 'CallRecord not found'}, status=404)

    return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)


@login_required
@forbid_broker_users
@require_module('voip')
def call_list_view(request):
    """
    List of all call records with comprehensive filters.
    """
    calls = CallRecord.objects.select_related('agent', 'lead').all()

    # Scope permissions: agents see their calls only unless staff/manager
    if not request.user.is_staff and not request.user.is_superuser:
        calls = calls.filter(agent=request.user)

    direction = request.GET.get('direction')
    if direction:
        calls = calls.filter(direction=direction)

    status = request.GET.get('status')
    if status:
        calls = calls.filter(call_status=status)

    q = request.GET.get('q')
    if q:
        calls = calls.filter(
            Q(caller_number__icontains=q) |
            Q(destination_number__icontains=q) |
            Q(lead__full_name__icontains=q) |
            Q(call_id__icontains=q)
        )

    sentiment = request.GET.get('sentiment')
    if sentiment:
        calls = calls.filter(sentiment=sentiment)

    paginator = Paginator(calls, 25)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'calls': page_obj.object_list,
        'total_calls': calls.count(),
        'selected_direction': direction,
        'selected_status': status,
        'selected_sentiment': sentiment,
        'search_query': q,
    }
    return render(request, 'voip/call_list.html', context)


@login_required
@forbid_broker_users
@require_module('voip')
def missed_calls_dashboard_view(request):
    """
    Dedicated dashboard for unreturned missed calls with SLA countdown.
    """
    missed_calls = CallRecord.objects.filter(
        call_status__in=['missed', 'no_answer', 'voicemail']
    ).select_related('agent', 'lead', 'callback_agent').order_by('-start_time')

    if not request.user.is_staff and not request.user.is_superuser:
        missed_calls = missed_calls.filter(Q(agent=request.user) | Q(agent__isnull=True))

    unreturned_count = missed_calls.filter(is_callback_completed=False).count()
    returned_count = missed_calls.filter(is_callback_completed=True).count()

    filter_mode = request.GET.get('filter', 'unreturned')
    if filter_mode == 'unreturned':
        missed_calls = missed_calls.filter(is_callback_completed=False)
    elif filter_mode == 'returned':
        missed_calls = missed_calls.filter(is_callback_completed=True)

    paginator = Paginator(missed_calls, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'missed_calls': page_obj.object_list,
        'unreturned_count': unreturned_count,
        'returned_count': returned_count,
        'filter_mode': filter_mode,
        'sla_minutes': VoIPConfig.get_solo().missed_call_sla_minutes,
    }
    return render(request, 'voip/missed_calls.html', context)


@login_required
@forbid_broker_users
@require_POST
def mark_callback_completed_view(request, call_id):
    """
    Marks a missed call as callback completed.
    """
    call_record = get_object_or_404(CallRecord, call_id=call_id)
    call_record.is_callback_completed = True
    call_record.callback_completed_at = timezone.now()
    call_record.callback_agent = request.user
    call_record.save()

    messages.success(request, f'تم توثيق معاودة الاتصال بالرقم {call_record.caller_number} بنجاح ✅')
    return _safe_referer_redirect(request, 'voip:missed_calls')


@login_required
@forbid_broker_users
def simulate_incoming_call_view(request):
    """
    Testing / Simulation tool for receiving an inbound call, verifying Screen Pop-up,
    auto lead creation, and routing. Restricted to DEBUG mode or superusers.
    """
    if not (settings.DEBUG or request.user.is_superuser):
        return JsonResponse(
            {'status': 'error', 'message': 'غير مصرح باستخدام أداة محاكاة المكالمات الواردة.'},
            status=403
        )

    if request.method == 'POST':
        caller_num = request.POST.get('caller_number', '01099887766')
        res = handle_inbound_call_event(caller_num)
        return JsonResponse(res)

    return JsonResponse({'status': 'error', 'message': 'POST required'}, status=405)


@login_required
@forbid_broker_users
@require_POST
def trigger_ai_analysis_view(request, call_id):
    """
    On-demand trigger to analyze or re-analyze a CallRecord with AI.
    """
    call_record = get_object_or_404(CallRecord, call_id=call_id)
    analyze_call_with_ai(call_record)

    if request.headers.get('HX-Request') or request.GET.get('partial'):
        # Return HTML snippet of the analysis card
        return render(request, 'voip/partials/_ai_analysis_card.html', {'call': call_record})

    messages.success(request, 'تم تحليل المكالمة بالذكاء الاصطناعي بنجاح ✨')
    return _safe_referer_redirect(request, 'voip:call_list')


@csrf_exempt
def call_webhook_view(request):
    """
    Generic webhook endpoint for PBX (Asterisk / FreePBX / Twilio) event notifications.
    Enforces X-VoIP-Webhook-Secret header or Twilio X-Twilio-Signature HMAC-SHA1 verification.
    """
    if request.method != 'POST':
        return HttpResponse('Method not allowed', status=405)

    config = VoIPConfig.get_solo()
    env_secret = os.getenv('VOIP_WEBHOOK_SECRET', '').strip()
    auth_token = (config.auth_token or '').strip()
    ami_secret = (config.ami_secret or '').strip()
    allowed_secrets = [s for s in (env_secret, auth_token, ami_secret) if s]

    if allowed_secrets:
        provided_secret = request.headers.get('X-VoIP-Webhook-Secret', '').strip()
        twilio_signature = request.headers.get('X-Twilio-Signature', '').strip()

        secret_ok = bool(
            provided_secret and any(hmac.compare_digest(provided_secret, s) for s in allowed_secrets)
        )
        twilio_ok = bool(
            twilio_signature and any(
                _verify_twilio_signature(request, s, twilio_signature)
                for s in [tok for tok in (auth_token, env_secret) if tok]
            )
        )

        if not (secret_ok or twilio_ok):
            logger.warning("VoIP Webhook rejected: invalid or missing webhook secret/signature.")
            return JsonResponse({'status': 'error', 'message': 'Invalid webhook signature or secret'}, status=403)
    else:
        # Reject unauthenticated webhooks in production or non-mock provider configurations
        if not settings.DEBUG or config.provider != 'mock':
            logger.warning("VoIP Webhook rejected: no webhook secret configured.")
            return JsonResponse({'status': 'error', 'message': 'Webhook secret not configured'}, status=403)

    try:
        if request.content_type and 'application/json' in request.content_type:
            data = json.loads(request.body) if request.body else {}
        elif request.POST:
            data = request.POST.dict()
        else:
            data = json.loads(request.body) if request.body else {}

        event_type = data.get('event') or data.get('CallStatus')
        call_id = data.get('call_id') or data.get('CallSid')

        logger.info(f"VoIP Webhook received: event={event_type}, call_id={call_id}")

        if event_type in ['completed', 'Hangup', 'answered']:
            duration = data.get('duration') or data.get('CallDuration', 0)
            handle_call_completion(
                call_id=call_id,
                duration_seconds=duration,
                status='answered'
            )

        return JsonResponse({'status': 'ok'})
    except Exception as e:
        logger.error(f"VoIP Webhook error: {str(e)}")
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
