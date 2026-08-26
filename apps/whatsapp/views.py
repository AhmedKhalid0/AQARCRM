import json
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse, HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.db.models import Q
from django.utils import timezone
from django.contrib.auth.models import User
from django.contrib import messages

from .models import WhatsAppConfig, WhatsAppConversation, WhatsAppMessage
from .forms import WhatsAppConfigForm
from .services import MetaCloudApiService
from apps.settings_app.decorators import require_module


def _get_conversation_queryset(user):
    """
    فلترة المحادثات بناءً على الصلاحيات:
    - الأدمن ومدير المبيعات: يرون جميع محادثات الشركة بالكامل.
    - مندوب المبيعات: يرى فقط محادثات العملاء المسندين إليه (assigned_to = user).
    """
    profile = getattr(user, 'profile', None)
    is_admin = user.is_superuser or (profile and profile.is_admin)
    is_manager = profile and profile.is_manager

    qs = WhatsAppConversation.objects.select_related('lead', 'assigned_to', 'lead__assigned_to')

    if is_admin or is_manager:
        return qs
    return qs.filter(assigned_to=user)


@login_required
@require_module('whatsapp')
def inbox_view(request):
    """صندوق محادثات الواتساب الموحد"""
    user = request.user
    profile = getattr(user, 'profile', None)
    is_manager_or_admin = user.is_superuser or (profile and (profile.is_admin or profile.is_manager))

    qs = _get_conversation_queryset(user)

    # Search filter
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(phone__icontains=q) |
            Q(profile_name__icontains=q) |
            Q(lead__full_name__icontains=q) |
            Q(last_message_preview__icontains=q)
        )

    # Agent filter (for managers)
    agent_id = request.GET.get('agent', '')
    if is_manager_or_admin and agent_id:
        qs = qs.filter(assigned_to_id=agent_id)

    conversations = qs.order_by('-last_message_at')

    # Selected conversation
    active_chat_id = request.GET.get('chat')
    active_conversation = None
    if active_chat_id:
        active_conversation = _get_conversation_queryset(user).filter(pk=active_chat_id).first()
    elif conversations.exists():
        active_conversation = conversations.first()

    chat_messages = []
    if active_conversation:
        chat_messages = active_conversation.messages.all().order_by('created_at')
        if active_conversation.unread_count > 0:
            active_conversation.unread_count = 0
            active_conversation.save(update_fields=['unread_count'])

    # Sales agents list for manager filtering
    agents = User.objects.filter(is_active=True, profile__role__name='sales_agent') if is_manager_or_admin else []

    config = WhatsAppConfig.get_solo()

    context = {
        'conversations': conversations,
        'active_conversation': active_conversation,
        'chat_messages': chat_messages,
        'search_query': q,
        'selected_agent': agent_id,
        'agents': agents,
        'is_manager_or_admin': is_manager_or_admin,
        'config': config,
    }
    return render(request, 'whatsapp/inbox.html', context)


@login_required
def conversation_thread_view(request, pk):
    """عرض رسائل محادثة معينة داخل صندوق الواتساب (HTMX Partial)"""
    conversation = _get_conversation_queryset(request.user).filter(pk=pk).first()
    if not conversation:
        return HttpResponseForbidden("ليس لديك صلاحية للوصول إلى هذه المحادثة.")

    # Mark as read
    if conversation.unread_count > 0:
        conversation.unread_count = 0
        conversation.save(update_fields=['unread_count'])

    chat_messages = conversation.messages.all().order_by('created_at')
    context = {
        'active_conversation': conversation,
        'chat_messages': chat_messages,
    }
    return render(request, 'whatsapp/partials/conversation_thread.html', context)


@login_required
@require_POST
@require_module('whatsapp')
def send_message_view(request, pk):
    """إرسال رسالة نصية للعميل عبر Meta Cloud API وحفظها في المحادثة"""
    conversation = _get_conversation_queryset(request.user).filter(pk=pk).first()
    if not conversation:
        return HttpResponseForbidden("ليس لديك صلاحية للإرسال في هذه المحادثة.")

    text = request.POST.get('text', '').strip()
    if not text:
        return HttpResponse("نص الرسالة فارغ", status=400)

    api = MetaCloudApiService()
    res = api.send_text_message(conversation.phone, text)

    is_success = res.get('status') == 'success'
    wamid = res.get('wamid') or f"outbound_{timezone.now().timestamp()}"
    error_msg = res.get('message', '') if not is_success else ''

    # Save outbound message
    msg = WhatsAppMessage.objects.create(
        conversation=conversation,
        message_id=wamid,
        direction='outbound',
        message_type='text',
        text=text,
        status='sent' if is_success else 'failed',
        error_message=error_msg,
        sent_by=request.user,
        raw_payload=res
    )

    # Update conversation last message
    conversation.last_message_at = timezone.now()
    conversation.last_message_preview = text[:200]
    conversation.save(update_fields=['last_message_at', 'last_message_preview'])

    # Return refreshed thread partial if requested by HTMX
    if request.headers.get('HX-Request'):
        chat_messages = conversation.messages.all().order_by('created_at')
        return render(request, 'whatsapp/partials/conversation_thread.html', {
            'active_conversation': conversation,
            'chat_messages': chat_messages,
        })

    return JsonResponse({
        'status': 'ok' if is_success else 'error',
        'message_id': msg.pk,
        'error': error_msg
    })


@login_required
def lead_chat_widget_view(request, lead_id):
    """ودجت الشات المباشر المدمج داخل صفحة تفاصيل العميل"""
    from apps.leads.models import Lead
    lead = get_object_or_404(Lead, pk=lead_id)

    # Check permission on lead
    user = request.user
    profile = getattr(user, 'profile', None)
    if not (user.is_superuser or (profile and (profile.is_admin or profile.is_manager))):
        if lead.assigned_to != user:
            return HttpResponseForbidden("ليس لديك صلاحية للوصول لمحادثات هذا العميل.")

    conversation = WhatsAppConversation.objects.filter(lead=lead).first()
    if not conversation and lead.phone:
        from .services import clean_phone_number
        phone_clean = clean_phone_number(lead.phone)
        conversation = WhatsAppConversation.objects.filter(phone=phone_clean).first()
        if conversation and not conversation.lead:
            conversation.lead = lead
            conversation.assigned_to = lead.assigned_to
            conversation.save(update_fields=['lead', 'assigned_to'])

    chat_messages = conversation.messages.all().order_by('created_at') if conversation else []

    context = {
        'lead': lead,
        'conversation': conversation,
        'chat_messages': chat_messages,
    }
    return render(request, 'whatsapp/partials/lead_chat_widget.html', context)


@login_required
def settings_view(request):
    """شاشة ضبط إعدادات Meta WhatsApp Cloud API"""
    user = request.user
    profile = getattr(user, 'profile', None)
    if not (user.is_superuser or (profile and (profile.is_admin or profile.is_manager))):
        messages.error(request, "عذراً، هذه الصفحة متاحة لمدراء النظام فقط.")
        return redirect('dashboard')

    config = WhatsAppConfig.get_solo()
    if request.method == 'POST':
        form = WhatsAppConfigForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(request, "تم حفظ إعدادات واتساب السحابي بنجاح.")
            return redirect('whatsapp_settings')
    else:
        form = WhatsAppConfigForm(instance=config)

    webhook_url = request.build_absolute_uri('/api/whatsapp/webhook/')

    context = {
        'form': form,
        'config': config,
        'webhook_url': webhook_url,
    }
    return render(request, 'whatsapp/settings.html', context)


@login_required
@require_POST
def test_connection_view(request):
    """فحص الاتصال الفوري مع سيرفرات Meta"""
    user = request.user
    profile = getattr(user, 'profile', None)
    if not (user.is_superuser or (profile and (profile.is_admin or profile.is_manager))):
        return HttpResponseForbidden("غير مصرح.")

    api = MetaCloudApiService()
    res = api.test_connection()
    return JsonResponse(res)
