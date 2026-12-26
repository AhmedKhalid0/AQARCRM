"""
AI Assistant API Views.
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions, status
from django.utils.timezone import now
from .models import AIChatSession, AIChatMessage
from .services.ai_engine import AIAssistantEngine
from .services.rate_limiter import check_ai_rate_limits
from .services.sql_guardrail import check_prompt_injection
from apps.leads.models import Lead


from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers


class AIChatAPIView(APIView):
    """إرسال استفسار تحليلي للمساعد الذكي واسترجاع الإجابة والبيانات"""
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        summary="إرسال سؤال واستفسار للمساعد الذكي AI",
        description="يقوم بتحليل السؤال بالذكاء الاصطناعي مع تطبيق فلاتر الأمان (SQL Guardrail & Rate Limiting) وإرجاع الإجابة والرسوم البيانية المناسبة.",
        request=inline_serializer(
            name='AIChatRequest',
            fields={
                'question': serializers.CharField(help_text='نص السؤال التحليلي'),
                'session_id': serializers.IntegerField(required=False, help_text='معرف جلسة المحادثة (اختياري)'),
            }
        ),
        responses={
            200: inline_serializer(
                name='AIChatResponse',
                fields={
                    'session_id': serializers.IntegerField(),
                    'answer': serializers.CharField(),
                    'chart_type': serializers.CharField(),
                    'chart_data': serializers.JSONField(allow_null=True),
                    'table_data': serializers.JSONField(allow_null=True),
                    'execution_time': serializers.FloatField(allow_null=True),
                }
            )
        }
    )
    def post(self, request):
        if hasattr(request.user, 'broker_employee_profile'):
            return Response(
                {'error': 'غير مصرح لحسابات البروكرز بالوصول للمساعد الذكي.'},
                status=status.HTTP_403_FORBIDDEN
            )

        question = request.data.get('question', '').strip()
        session_id = request.data.get('session_id')

        if not question:
            return Response({'error': 'نص السؤال مطلوب.'}, status=status.HTTP_400_BAD_REQUEST)

        # Check rate limits
        is_allowed, auth_error = check_ai_rate_limits(request.user)
        if not is_allowed:
            return Response({'error': auth_error}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        # Check prompt injection
        is_safe, block_reason = check_prompt_injection(question)
        if not is_safe:
            return Response({'error': block_reason}, status=status.HTTP_400_BAD_REQUEST)

        # Retrieve or create active chat session
        if session_id:
            try:
                session = AIChatSession.objects.get(pk=session_id, user=request.user)
            except AIChatSession.DoesNotExist:
                session = AIChatSession.objects.create(
                    user=request.user,
                    title=f'محادثة تحليلات - {now().strftime("%Y/%m/%d %H:%M")}'
                )
        else:
            session, _ = AIChatSession.objects.get_or_create(
                user=request.user,
                is_active=True,
                defaults={'title': f'محادثة تحليلات - {now().strftime("%Y/%m/%d")}'}
            )

        # Save user message
        AIChatMessage.objects.create(
            session=session,
            sender='user',
            content=question
        )

        # Execute AI query engine
        engine = AIAssistantEngine()
        ai_response = engine.process_user_query(user_question=question, user=request.user)
        answer = ai_response.get('content', '')
        chart_data = ai_response.get('chart_config')
        table_data = ai_response.get('raw_data')
        execution_time = ai_response.get('execution_time_ms')

        # Save assistant message
        AIChatMessage.objects.create(
            session=session,
            sender='assistant',
            content=answer,
            chart_config_json=chart_data,
            raw_data_json=table_data,
            execution_time_ms=execution_time or 0
        )

        return Response({
            'session_id': session.id,
            'answer': answer,
            'chart_type': 'chart' if chart_data else 'none',
            'chart_data': chart_data,
            'table_data': table_data,
            'execution_time': execution_time,
        })


class AILeadSummaryAPIView(APIView):
    """توليد تحليل وتوصيات ذكية لعميل محدد"""
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        summary="تحليل بيانات وتوصيات العميل بالذكاء الاصطناعي",
        description="توليد ملخص تنفيذي ذكي لبيانات العميل ومساره البيعي وأفضل إجراء تالي للبائع.",
        responses={
            200: inline_serializer(
                name='AILeadSummaryResponse',
                fields={
                    'lead_id': serializers.IntegerField(),
                    'lead_name': serializers.CharField(),
                    'stage': serializers.CharField(),
                    'ai_insights': serializers.CharField(),
                }
            )
        }
    )
    def get(self, request, lead_id):
        if hasattr(request.user, 'broker_employee_profile'):
            return Response(
                {'error': 'غير مصرح لحسابات البروكرز بالوصول للمساعد الذكي.'},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            lead = Lead.objects.get(pk=lead_id)
        except Lead.DoesNotExist:
            return Response({'error': 'العميل غير موجود.'}, status=status.HTTP_404_NOT_FOUND)

        # Prompt AI engine for lead insights
        question = f"لخص لي بيانات العميل {lead.full_name} ومرحلته الحالية {lead.current_stage.name_ar if lead.current_stage else ''} والأنشطة والعقود المسجلة له وقدم لي أفضل خطوة قادمة للبائع."
        engine = AIAssistantEngine()
        ai_response = engine.process_user_query(user_question=question, user=request.user)

        return Response({
            'lead_id': lead.id,
            'lead_name': lead.full_name,
            'stage': lead.current_stage.name_ar if lead.current_stage else '',
            'ai_insights': ai_response.get('content', ''),
        })

