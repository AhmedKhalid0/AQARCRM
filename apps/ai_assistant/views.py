"""Views for AI Executive Assistant & Chat with CRM Data."""
import io
import json
from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST, require_GET
from django.utils.timezone import now
import openpyxl

from .models import AIChatSession, AIChatMessage
from .services.ai_engine import AIAssistantEngine


from .services.rate_limiter import check_ai_rate_limits
from .services.sql_guardrail import check_prompt_injection


@login_required
def ai_chat_drawer_view(request):
    """Renders the AI chat drawer with active conversation and quick prompt chips."""
    # Check authorization
    is_allowed, auth_error = check_ai_rate_limits(request.user)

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
    }
    
    if request.headers.get('HX-Request'):
        return render(request, 'ai_assistant/_chat_drawer_content.html', context)
    
    return render(request, 'ai_assistant/_chat_drawer.html', context)


@login_required
@require_POST
def ai_chat_send_message_view(request):
    """Processes user question through AI engine and returns the response bubble."""
    question = request.POST.get('question', '').strip()
    session_id = request.POST.get('session_id')

    if not question:
        return HttpResponse('<div class="alert alert-warning p-2 small m-2">يرجى كتابة سؤال أو اختيار أحد الاقتراحات السريعة.</div>')

    # 1. Rate Limit & Governance Check
    is_allowed, rate_error = check_ai_rate_limits(request.user)
    if not is_allowed:
        session, _ = AIChatSession.objects.get_or_create(user=request.user, is_active=True)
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
        session, _ = AIChatSession.objects.get_or_create(user=request.user, is_active=True)
        user_msg = AIChatMessage.objects.create(session=session, sender='user', content=question)
        bot_msg = AIChatMessage.objects.create(
            session=session,
            sender='assistant',
            content=f"🛡️ **صمام الأمان:**\n{injection_error}",
            is_error=True
        )
        return render(request, 'ai_assistant/_message_pair.html', {'user_msg': user_msg, 'msg': bot_msg, 'session': session})

    if session_id:
        session = get_object_or_404(AIChatSession, id=session_id, user=request.user)
    else:
        session, _ = AIChatSession.objects.get_or_create(
            user=request.user,
            is_active=True,
            defaults={'title': question[:50]}
        )

    # 3. Save user message
    user_msg = AIChatMessage.objects.create(
        session=session,
        sender='user',
        content=question
    )

    # 4. Process via AI Engine
    engine = AIAssistantEngine()
    ai_result = engine.process_user_query(question)

    # 5. Save assistant message
    assistant_msg = AIChatMessage.objects.create(
        session=session,
        sender='assistant',
        content=ai_result.get('content', ''),
        sql_query=ai_result.get('sql_query'),
        raw_data_json=ai_result.get('raw_data'),
        chart_config_json=ai_result.get('chart_config'),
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
        return render(request, 'ai_assistant/_message_pair.html', context)
    
    return JsonResponse({
        'success': ai_result.get('success', False),
        'content': assistant_msg.content,
        'sql': assistant_msg.sql_query,
        'has_chart': bool(assistant_msg.chart_config_json),
    })


@login_required
@require_POST
def ai_chat_clear_view(request):
    """Clears messages in the active session."""
    session = AIChatSession.objects.filter(user=request.user, is_active=True).first()
    if session:
        session.messages.all().delete()
        session.title = f'محادثة تحليلات - {now().strftime("%Y/%m/%d")}'
        session.save()

    return render(request, 'ai_assistant/_empty_state.html', {
        'session': session,
        'quick_prompts': [
            {"icon": "bi-trophy-fill", "color": "text-warning", "category": "المبيعات", "text": "من هو البائع الأكثر إغلاقاً للصفقات هذا الشهر وإجمالي مبيعاته؟"},
            {"icon": "bi-exclamation-triangle-fill", "color": "text-danger", "category": "المتأخرات", "text": "ما هو إجمالي الأقساط المتأخرة المستحقة حتى اليوم وتوزيعها؟"},
            {"icon": "bi-buildings-fill", "color": "text-primary", "category": "المخزون", "text": "كم عدد الوحدات المتاحة للبيع حالياً وتوزيعها حسب نوع الوحدة؟"},
            {"icon": "bi-cash-coin", "color": "text-success", "category": "السيولة", "text": "ما هو إجمالي المبالغ المحصلة في عقود البيع مقارنة بالإجمالي؟"},
            {"icon": "bi-bank", "color": "text-info", "category": "الشيكات", "text": "اعرض لي الشيكات تحت التحصيل المستحقة وتواريخها"},
        ]
    })


@login_required
@require_GET
def ai_chat_export_excel_view(request, message_id):
    """Exports raw query results from an AI message to an Excel file."""
    msg = get_object_or_404(AIChatMessage, id=message_id, session__user=request.user)
    raw_data = msg.raw_data_json

    if not raw_data or not isinstance(raw_data, list):
        return HttpResponse('لا توجد بيانات قابلة للتصدير في هذه الرسالة.', status=400)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CRM Analytics Data"
    ws.sheet_view.rightToLeft = True

    # Headers
    headers = list(raw_data[0].keys())
    ws.append(headers)

    # Style Header Row
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = openpyxl.styles.Font(bold=True, color="FFFFFF")
        cell.fill = openpyxl.styles.PatternFill(start_color="1E40AF", end_color="1E40AF", fill_type="solid")
        cell.alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")

    # Data Rows
    for row_dict in raw_data:
        ws.append([str(v) if v is not None else "" for v in row_dict.values()])

    # Adjust Column Widths
    for col in ws.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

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


# ─── AI Recommendations & Smart Matching Views ───

from apps.leads.models import Lead
from apps.projects.models import Unit
from .services.recommendation_engine import (
    recommend_units_for_lead,
    recommend_leads_for_unit,
    generate_ai_whatsapp_pitch,
)


@login_required
def ai_lead_recommendations_view(request, lead_id):
    """Returns top recommended units for a lead (HTML partial)."""
    lead = get_object_or_404(Lead, id=lead_id)
    recommendations = recommend_units_for_lead(lead, limit=6)
    
    return render(request, 'leads/partials/_ai_recommendations_tab.html', {
        'lead': lead,
        'recommendations': recommendations,
    })


@login_required
def ai_unit_buyers_match_view(request, unit_id):
    """Returns top matched buyers/leads for a unit (HTML partial)."""
    unit = get_object_or_404(Unit, id=unit_id)
    matched_leads = recommend_leads_for_unit(unit, limit=10)
    
    return render(request, 'projects/partials/_ai_buyers_tab.html', {
        'unit': unit,
        'matched_leads': matched_leads,
    })


@login_required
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

