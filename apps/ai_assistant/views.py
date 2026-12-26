"""Views for AI Executive Assistant & Chat with CRM Data."""
import io
import json
from functools import wraps
from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST, require_GET
from django.utils.html import escape
from django.utils.timezone import now
import openpyxl

from .models import AIChatSession, AIChatMessage
from .services.ai_engine import AIAssistantEngine, serialize_db_rows


from .services.rate_limiter import check_ai_rate_limits
from .services.sql_guardrail import check_prompt_injection
from .services.quota_service import AIQuotaService
from apps.settings_app.decorators import require_module


def forbid_broker_users(view_func):
    """Rejects external broker portal users from internal CRM AI Assistant endpoints."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if request.user.is_authenticated and hasattr(request.user, 'broker_employee_profile'):
            if request.headers.get('Accept', '').startswith('application/json'):
                return JsonResponse({'error': 'غير مصرح لحسابات البروكرز بالوصول للمساعد الذكي.'}, status=403)
            return HttpResponseForbidden('غير مصرح لحسابات البروكرز بالوصول للمساعد الذكي.')
        return view_func(request, *args, **kwargs)
    return _wrapped


@login_required
@forbid_broker_users
@require_module('ai_assistant')
def ai_chat_page_view(request):
    """Renders the dedicated standalone AI chat workspace page."""
    is_allowed, auth_error = check_ai_rate_limits(request.user)
    quota_status = AIQuotaService.get_quota_status()

    session, _ = AIChatSession.objects.get_or_create(
        user=request.user,
        is_active=True,
        defaults={'title': f'محادثة تحليلات - {now().strftime("%Y/%m/%d")}'}
    )
    messages = session.messages.all().order_by('created_at')

    context = {
        'session': session,
        'messages': messages,
        'is_allowed': is_allowed,
        'auth_error': auth_error,
        'quota_status': quota_status,
    }

    if request.headers.get('HX-Request'):
        return render(request, 'ai_assistant/_chat_drawer_content.html', context)

    return render(request, 'ai_assistant/chat_page.html', context)


@login_required
@forbid_broker_users
@require_module('ai_assistant')
def ai_chat_drawer_view(request):
    """Renders the AI chat drawer with active conversation and quick prompt chips."""
    # Check authorization
    is_allowed, auth_error = check_ai_rate_limits(request.user)
    quota_status = AIQuotaService.get_quota_status()

    session, _ = AIChatSession.objects.get_or_create(
        user=request.user,
        is_active=True,
        defaults={'title': f'محادثة تحليلات - {now().strftime("%Y/%m/%d")}'}
    )
    messages = session.messages.all().order_by('created_at')
    
    quick_prompts = [
        {"icon": "bi-trophy-fill", "color": "text-warning", "category": "المبيعات", "text": "من هو البائع الأكثر إغلاقاً للصفقات هذا الشهر وإجمالي مبيعاته؟"},
        {"icon": "bi-exclamation-triangle-fill", "color": "text-danger", "category": "المتأخرات", "text": "ما هو إجمالي الأقساط المتأخرة المستحقة حتى اليوم وتوزيعها؟"},
        {"icon": "bi-buildings-fill", "color": "text-primary", "category": "المخزون", "text": "كم عدد الوحدات المتاحة للبيع حالياً وتوزيعها حسب نوع الوحدة؟"},
        {"icon": "bi-cash-coin", "color": "text-success", "category": "السيولة", "text": "ما هو إجمالي المبالغ المحصلة في عقود البيع مقارنة بالإجمالي؟"},
        {"icon": "bi-bank", "color": "text-info", "category": "الشيكات", "text": "اعرض لي الشيكات تحت التحصيل المستحقة وتواريخها"},
    ]

    context = {
        'session': session,
        'messages': messages,
        'quick_prompts': quick_prompts,
        'is_allowed': is_allowed,
        'auth_error': auth_error,
        'quota_status': quota_status,
    }
    
    if request.headers.get('HX-Request'):
        return render(request, 'ai_assistant/_chat_drawer_content.html', context)
    
    return render(request, 'ai_assistant/_chat_drawer.html', context)


@login_required
@forbid_broker_users
@require_POST
@require_module('ai_assistant')
def ai_chat_send_message_view(request):
    """Processes user question through AI engine and returns the response bubble."""
    question = request.POST.get('question', '').strip()
    session_id = request.POST.get('session_id')

    if not question:
        return HttpResponse('<div class="alert alert-warning p-2 small m-2">يرجى كتابة سؤال أو اختيار أحد الاقتراحات السريعة.</div>')

    # Resolve active session safely (prevent ValueError and MultipleObjectsReturned)
    session = None
    if session_id and str(session_id).isdigit():
        session = AIChatSession.objects.filter(id=int(session_id), user=request.user).first()

    if not session:
        session = AIChatSession.objects.filter(user=request.user, is_active=True).first()
        if not session:
            session = AIChatSession.objects.create(
                user=request.user,
                is_active=True,
                title=question[:50] or f'محادثة - {now().strftime("%Y/%m/%d")}'
            )

    # 1. Rate Limit & Governance Check
    is_allowed, rate_error = check_ai_rate_limits(request.user)
    if not is_allowed:
        user_msg = AIChatMessage.objects.create(session=session, sender='user', content=question)
        bot_msg = AIChatMessage.objects.create(
            session=session,
            sender='assistant',
            content=f"⛔ **قيود الاستخدام:**\n{rate_error}",
            is_error=True
        )
        return render(request, 'ai_assistant/_message_pair.html', {'user_msg': user_msg, 'msg': bot_msg, 'session': session})

    # 2. Prompt Injection & Length Guardrail
    is_safe_prompt, injection_error = check_prompt_injection(question)
    if not is_safe_prompt:
        user_msg = AIChatMessage.objects.create(session=session, sender='user', content=question)
        bot_msg = AIChatMessage.objects.create(
            session=session,
            sender='assistant',
            content=f"🛡️ **صمام الأمان:**\n{injection_error}",
            is_error=True
        )
        return render(request, 'ai_assistant/_message_pair.html', {'user_msg': user_msg, 'msg': bot_msg, 'session': session})

    # Extract previous session conversation history (strictly last 4 relevant messages)
    history = []
    for m in session.messages.order_by('-created_at')[:4][::-1]:
        txt = (m.content or '').strip()
        if len(txt) >= 3 and txt not in ('مرحبا', 'أهلا', 'شكرا', 'السلام عليكم'):
            history.append({"sender": m.sender, "content": txt[:600]})

    # 3. Save user message
    user_msg = AIChatMessage.objects.create(
        session=session,
        sender='user',
        content=question
    )

    # 4. Process via AI Engine
    try:
        engine = AIAssistantEngine()
        ai_result = engine.process_user_query(question, history=history, user=request.user)
    except Exception as err:
        ai_result = {
            "success": False,
            "content": f"⚠️ **عذراً، حدث خطأ أثناء معالجة السؤال:**\n`{str(err)}`\n\nيرجى إعادة المحاولة أو التحقق من مفتاح الـ API.",
            "sql_query": None,
            "raw_data": None,
            "chart_config": None,
            "pending_action": None,
            "execution_time_ms": 0,
            "is_error": True,
        }

    # 5. Save assistant message
    assistant_msg = AIChatMessage.objects.create(
        session=session,
        sender='assistant',
        content=ai_result.get('content', ''),
        sql_query=ai_result.get('sql_query'),
        raw_data_json=serialize_db_rows(ai_result.get('raw_data')),
        chart_config_json=ai_result.get('chart_config'),
        pending_action_json=ai_result.get('pending_action'),
        execution_time_ms=ai_result.get('execution_time_ms', 0),
        is_error=ai_result.get('is_error', False),
    )

    # Update session title if first message
    if session.messages.count() <= 2:
        session.title = question[:50]
        session.save(update_fields=['title'])

    context = {
        'user_msg': user_msg,
        'msg': assistant_msg,
        'session': session,
    }

    if request.headers.get('HX-Request'):
        response = render(request, 'ai_assistant/_message_pair.html', context)
        response['HX-Trigger'] = 'sessionUpdated'
        return response
    
    return JsonResponse({
        'success': ai_result.get('success', False),
        'content': assistant_msg.content,
        'sql': assistant_msg.sql_query,
        'has_chart': bool(assistant_msg.chart_config_json),
    })


@login_required
@forbid_broker_users
@require_POST
def ai_chat_clear_view(request):
    """Clears messages in the active session."""
    session = AIChatSession.objects.filter(user=request.user, is_active=True).first()
    if session:
        session.messages.all().delete()
        session.title = f'محادثة تحليلات - {now().strftime("%Y/%m/%d")}'
        session.save()

    response = render(request, 'ai_assistant/_empty_state.html', {
        'session': session,
        'quick_prompts': [
            {"icon": "bi-trophy-fill", "color": "text-warning", "category": "المبيعات", "text": "من هو البائع الأكثر إغلاقاً للصفقات هذا الشهر وإجمالي مبيعاته؟"},
            {"icon": "bi-exclamation-triangle-fill", "color": "text-danger", "category": "المتأخرات", "text": "ما هو إجمالي الأقساط المتأخرة المستحقة حتى اليوم وتوزيعها؟"},
            {"icon": "bi-buildings-fill", "color": "text-primary", "category": "المخزون", "text": "كم عدد الوحدات المتاحة للبيع حالياً وتوزيعها حسب نوع الوحدة؟"},
            {"icon": "bi-cash-coin", "color": "text-success", "category": "السيولة", "text": "ما هو إجمالي المبالغ المحصلة في عقود البيع مقارنة بالإجمالي؟"},
            {"icon": "bi-bank", "color": "text-info", "category": "الشيكات", "text": "اعرض لي الشيكات تحت التحصيل المستحقة وتواريخها"},
        ]
    })
    response['HX-Trigger'] = 'sessionUpdated'
    return response


@login_required
@forbid_broker_users
def ai_sessions_list_view(request):
    """Returns the list of user's past chat sessions for the history drawer."""
    sessions = AIChatSession.objects.filter(user=request.user).order_by('-updated_at')
    active_session = sessions.filter(is_active=True).first()
    return render(request, 'ai_assistant/_sessions_list.html', {
        'sessions': sessions,
        'active_session': active_session,
    })


@login_required
@forbid_broker_users
@require_POST
def ai_session_new_view(request):
    """Creates a new active chat session and loads empty state."""
    AIChatSession.objects.filter(user=request.user, is_active=True).update(is_active=False)
    new_session = AIChatSession.objects.create(
        user=request.user,
        is_active=True,
        title=f'محادثة جديدة - {now().strftime("%I:%M %p")}'
    )
    context = {
        'session': new_session,
        'messages': [],
        'quick_prompts': [
            {"icon": "bi-trophy-fill", "color": "text-warning", "category": "المبيعات", "text": "من هو البائع الأكثر إغلاقاً للصفقات هذا الشهر وإجمالي مبيعاته؟"},
            {"icon": "bi-exclamation-triangle-fill", "color": "text-danger", "category": "المتأخرات", "text": "ما هو إجمالي الأقساط المتأخرة المستحقة حتى اليوم وتوزيعها؟"},
            {"icon": "bi-buildings-fill", "color": "text-primary", "category": "المخزون", "text": "كم عدد الوحدات المتاحة للبيع حالياً وتوزيعها حسب نوع الوحدة؟"},
            {"icon": "bi-cash-coin", "color": "text-success", "category": "السيولة", "text": "ما هو إجمالي المبالغ المحصلة في عقود البيع مقارنة بالإجمالي؟"},
            {"icon": "bi-bank", "color": "text-info", "category": "الشيكات", "text": "اعرض لي الشيكات تحت التحصيل المستحقة وتواريخها"},
        ]
    }
    response = render(request, 'ai_assistant/_chat_drawer_content.html', context)
    response['HX-Trigger'] = 'sessionUpdated'
    return response


@login_required
@forbid_broker_users
def ai_session_switch_view(request, session_id):
    """Switches active session and loads its messages."""
    session = get_object_or_404(AIChatSession, id=session_id, user=request.user)
    AIChatSession.objects.filter(user=request.user).update(is_active=False)
    session.is_active = True
    session.save(update_fields=['is_active'])

    messages = session.messages.all().order_by('created_at')
    context = {
        'session': session,
        'messages': messages,
        'quick_prompts': [
            {"icon": "bi-trophy-fill", "color": "text-warning", "category": "المبيعات", "text": "من هو البائع الأكثر إغلاقاً للصفقات هذا الشهر وإجمالي مبيعاته؟"},
            {"icon": "bi-exclamation-triangle-fill", "color": "text-danger", "category": "المتأخرات", "text": "ما هو إجمالي الأقساط المتأخرة المستحقة حتى اليوم وتوزيعها؟"},
            {"icon": "bi-buildings-fill", "color": "text-primary", "category": "المخزون", "text": "كم عدد الوحدات المتاحة للبيع حالياً وتوزيعها حسب نوع الوحدة؟"},
            {"icon": "bi-cash-coin", "color": "text-success", "category": "السيولة", "text": "ما هو إجمالي المبالغ المحصلة في عقود البيع مقارنة بالإجمالي؟"},
            {"icon": "bi-bank", "color": "text-info", "category": "الشيكات", "text": "اعرض لي الشيكات تحت التحصيل المستحقة وتواريخها"},
        ]
    }
    response = render(request, 'ai_assistant/_chat_drawer_content.html', context)
    response['HX-Trigger'] = 'sessionUpdated'
    return response


@login_required
@forbid_broker_users
@require_POST
def ai_session_delete_view(request, session_id):
    """Deletes a chat session."""
    session = get_object_or_404(AIChatSession, id=session_id, user=request.user)
    was_active = session.is_active
    session.delete()

    if was_active:
        remaining = AIChatSession.objects.filter(user=request.user).order_by('-updated_at').first()
        if remaining:
            remaining.is_active = True
            remaining.save(update_fields=['is_active'])
        else:
            AIChatSession.objects.create(user=request.user, is_active=True, title='محادثة جديدة')

    sessions = AIChatSession.objects.filter(user=request.user).order_by('-updated_at')
    active_session = sessions.filter(is_active=True).first()
    return render(request, 'ai_assistant/_sessions_list.html', {
        'sessions': sessions,
        'active_session': active_session,
    })


from apps.ai_assistant.services.data_formatter import get_column_arabic_title, format_table_cell_value


@login_required
@forbid_broker_users
@require_GET
def ai_chat_export_excel_view(request, message_id):
    """Exports raw query results from an AI message to an Excel file with Arabic column headers."""
    msg = get_object_or_404(AIChatMessage, id=message_id, session__user=request.user)
    raw_data = msg.raw_data_json

    if not raw_data or not isinstance(raw_data, list):
        return HttpResponse('لا توجد بيانات قابلة للتصدير في هذه الرسالة.', status=400)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "تحليلات عقاري الذكية"
    ws.sheet_view.rightToLeft = True

    # Raw keys & Translated Arabic Headers
    raw_keys = list(raw_data[0].keys())
    arabic_headers = [get_column_arabic_title(k) for k in raw_keys]
    ws.append(arabic_headers)

    # Style Header Row
    header_fill = openpyxl.styles.PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = openpyxl.styles.Font(name="Cairo", size=11, bold=True, color="FFFFFF")
    center_align = openpyxl.styles.Alignment(horizontal="center", vertical="center", wrap_text=True)

    for col_idx in range(1, len(arabic_headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align

    # Data Rows
    row_font = openpyxl.styles.Font(name="Cairo", size=10)
    for row_dict in raw_data:
        row_vals = []
        for k in raw_keys:
            val = row_dict.get(k)
            row_vals.append(val if val is not None else "")
        ws.append(row_vals)

    # Style Data Cells & Adjust Column Widths
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in row:
            cell.font = row_font
            cell.alignment = center_align

    for col in ws.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 6, 16)

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"ai_analytics_export_{msg.id}_{now().strftime('%Y%m%d_%H%M')}.xlsx"
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


@login_required
@forbid_broker_users
def ai_chat_export_pdf_view(request, message_id):
    """Generates and downloads an executive branded AI PDF report."""
    from .services.pdf_report_service import generate_ai_executive_pdf

    message = get_object_or_404(AIChatMessage, id=message_id, session__user=request.user)
    pdf_bytes = generate_ai_executive_pdf(message, user=request.user, request=request)

    if not pdf_bytes:
        return HttpResponse("تعذر إنشاء تقرير الـ PDF. يرجى المحاولة لاحقاً.", status=500)

    filename = f"aqar_ai_executive_report_{message.id}_{now().strftime('%Y%m%d_%H%M')}.pdf"
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


# ─── AI Recommendations & Smart Matching Views ───

from apps.leads.models import Lead
from apps.projects.models import Unit
from .services.recommendation_engine import (
    recommend_units_for_lead,
    recommend_leads_for_unit,
    generate_ai_whatsapp_pitch,
)


@login_required
@forbid_broker_users
def ai_lead_recommendations_view(request, lead_id):
    """Returns top recommended units for a lead (HTML partial)."""
    lead = get_object_or_404(Lead, id=lead_id)
    recommendations = recommend_units_for_lead(lead, limit=6)
    
    return render(request, 'leads/partials/_ai_recommendations_tab.html', {
        'lead': lead,
        'recommendations': recommendations,
    })


@login_required
@forbid_broker_users
def ai_unit_buyers_match_view(request, unit_id):
    """Returns top matched buyers/leads for a unit (HTML partial)."""
    unit = get_object_or_404(Unit, id=unit_id)
    matched_leads = recommend_leads_for_unit(unit, limit=10)
    
    return render(request, 'projects/partials/_ai_buyers_tab.html', {
        'unit': unit,
        'matched_leads': matched_leads,
    })


@login_required
@forbid_broker_users
def ai_generate_pitch_view(request):
    """Generates AI WhatsApp sales pitch for a specific lead and unit."""
    lead_id = request.GET.get('lead_id') or request.POST.get('lead_id')
    unit_id = request.GET.get('unit_id') or request.POST.get('unit_id')
    
    if not lead_id or not unit_id:
        return HttpResponse('<div class="alert alert-danger p-2 small">بيانات العميل أو الوحدة مفقودة.</div>', status=400)

    lead = get_object_or_404(Lead, id=lead_id)
    unit = get_object_or_404(Unit, id=unit_id)
    
    pitch_data = generate_ai_whatsapp_pitch(lead, unit)
    
    if request.headers.get('HX-Request') or request.GET.get('modal') == '1':
        return render(request, 'ai_assistant/partials/_ai_pitch_modal_content.html', {
            'lead': lead,
            'unit': unit,
            'pitch_text': pitch_data['pitch_text'],
            'whatsapp_url': pitch_data['whatsapp_url'],
        })
        
    return JsonResponse(pitch_data)


@login_required
@forbid_broker_users
@require_POST
def ai_chat_confirm_action_view(request, message_id):
    """Confirms and executes an AI-staged pending action (Human-in-the-Loop)."""
    message = get_object_or_404(AIChatMessage, id=message_id, session__user=request.user)
    from .services.action_service import execute_confirmed_ai_action
    exec_res = execute_confirmed_ai_action(message, request.user)
    
    if not exec_res.get("success"):
        err_msg = escape(exec_res.get("error", "تعذر تنفيذ الإجراء."))
        return HttpResponse(
            f'<div class="alert alert-danger p-2.5 small mb-0 rounded-3 shadow-2xs d-flex align-items-center gap-2">'
            f'<i class="bi bi-exclamation-triangle-fill text-danger fs-5"></i> <span>{err_msg}</span></div>',
            status=400
        )

    return render(request, 'ai_assistant/_action_card.html', {'msg': message})


@login_required
@forbid_broker_users
@require_POST
def ai_chat_cancel_action_view(request, message_id):
    """Cancels an AI-staged pending action."""
    message = get_object_or_404(AIChatMessage, id=message_id, session__user=request.user)
    if message.has_pending_action:
        data = dict(message.pending_action_json)
        data['status'] = 'cancelled'
        message.pending_action_json = data
        message.save(update_fields=['pending_action_json'])
        
    return render(request, 'ai_assistant/_action_card.html', {'msg': message})


