"""AI Assistant Models - Stores Chat Sessions, Messages, and Analytics Metadata."""
from django.db import models
from django.contrib.auth import get_user_model
from django.core.serializers.json import DjangoJSONEncoder

User = get_user_model()


class AIChatSession(models.Model):
    """جلسة محادثة مع المساعد التحليلي الذكي"""
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='ai_chat_sessions',
        verbose_name='المستخدم'
    )
    title = models.CharField(
        max_length=255,
        default='محادثة تحليلات جديدة',
        verbose_name='عنوان المحادثة'
    )
    is_active = models.BooleanField(default=True, verbose_name='نشطة')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='آخر تحديث')

    class Meta:
        verbose_name = 'جلسة محادثة ذكية'
        verbose_name_plural = 'جلسات المحادثة الذكية'
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.title} - {self.user.get_full_name() or self.user.username}"


class AIChatMessage(models.Model):
    """رسالة ضمن جلسة المحادثة الذكية"""
    SENDER_CHOICES = [
        ('user', 'المستخدم'),
        ('assistant', 'المساعد الذكي'),
        ('system', 'النظام'),
    ]

    session = models.ForeignKey(
        AIChatSession,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name='الجلسة'
    )
    sender = models.CharField(
        max_length=20,
        choices=SENDER_CHOICES,
        default='user',
        verbose_name='المرسل'
    )
    content = models.TextField(verbose_name='محتوى الرسالة')
    sql_query = models.TextField(blank=True, null=True, verbose_name='استعلام SQL المنفذ')
    raw_data_json = models.JSONField(blank=True, null=True, encoder=DjangoJSONEncoder, verbose_name='بيانات الجدول المستخرجة')
    chart_config_json = models.JSONField(blank=True, null=True, encoder=DjangoJSONEncoder, verbose_name='إعدادات الرسم البياني')
    pending_action_json = models.JSONField(blank=True, null=True, encoder=DjangoJSONEncoder, verbose_name='الإجراء التفاعلي المقترح')
    execution_time_ms = models.PositiveIntegerField(default=0, verbose_name='وقت التنفيذ (مللي ثانية)')
    is_error = models.BooleanField(default=False, verbose_name='حدث خطأ')
    error_message = models.TextField(blank=True, null=True, verbose_name='رسالة الخطأ')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإرسال')

    class Meta:
        verbose_name = 'رسالة ذكاء اصطناعي'
        verbose_name_plural = 'رسائل الذكاء الاصطناعي'
        ordering = ['created_at']

    @property
    def chart_config_json_str(self):
        import json
        if self.chart_config_json:
            return json.dumps(self.chart_config_json, ensure_ascii=False)
        return ""

    @property
    def raw_data_json_str(self):
        import json
        if self.raw_data_json:
            return json.dumps(self.raw_data_json, ensure_ascii=False)
        return ""

    @property
    def has_pending_action(self):
        return bool(self.pending_action_json and isinstance(self.pending_action_json, dict))

    @property
    def pending_action_data(self):
        return self.pending_action_json if self.has_pending_action else {}

    @property
    def is_action_completed(self):
        return self.pending_action_data.get('status') == 'completed'

    @property
    def is_action_cancelled(self):
        return self.pending_action_data.get('status') == 'cancelled'

    @property
    def follow_up_suggestions(self):
        """Extracts dynamic or contextual follow-up questions for the UI."""
        import re
        content = self.content or ""
        sug_match = re.search(r'\[SUGGESTIONS:\s*([^\]]+)\]', content, re.IGNORECASE)
        if sug_match:
            raw_sugs = sug_match.group(1).split('|')
            items = [s.strip() for s in raw_sugs if len(s.strip()) > 3]
            if items:
                return items[:3]

        if any(w in content for w in ('بائع', 'سيلز', 'مبيعات', 'صفقات')):
            return [
                "ما هي تفاصيل عقود أعلى بائع؟",
                "قارن بين إجمالي مبيعات البائعين هذا الشهر والشهر الماضي",
                "من هم العملاء الأكثر تحقيقاً للمبيعات؟"
            ]
        elif any(w in content for w in ('قسط', 'أقساط', 'متأخر', 'تحصيل', 'شيك')):
            return [
                "من هم العملاء الأكثر تأخيراً في سداد الأقساط؟",
                "ما هي إجمالي الأقساط المتوقع تحصيلها خلال 3 شهور؟",
                "ما هي الشيكات المستحقة للتحصيل قريباً؟"
            ]
        elif any(w in content for w in ('وحدة', 'مشروع', 'متاح', 'مخزون', 'شقة')):
            return [
                "ما هي الوحدات المتاحة الأكثر تميزاً في هذا المشروع؟",
                "من هم العملاء المهتمون بهذا النوع من الوحدات؟",
                "ما هو متوسط أسعار الوحدات المتاحة حالياً؟"
            ]
        return [
            "ما هو إجمالي المبيعات المحققة هذا الشهر؟",
            "ما هي الأقساط المستحقة خلال الـ 30 يوماً القادمة؟",
            "من هم أفضل البائعين أداءً هذا العام؟"
        ]

    @property
    def suggested_actions(self):
        """Returns contextual 1-click execution action buttons for the executive."""
        content = self.content or ""
        actions = []
        if any(w in content for w in ('قسط', 'أقساط', 'متأخر', 'تحصيل')):
            actions.append({
                "type": "quick_automation",
                "label": "⚡ تفعيل أتمتة تذكير للأقساط",
                "url": "/automation/rules/create/?trigger_type=installment_overdue",
                "icon": "bi-lightning-charge-fill",
                "btn_class": "btn-outline-primary"
            })
        if any(w in content for w in ('وحدة', 'مشروع', 'مخزون', 'متاح')):
            actions.append({
                "type": "match_inventory",
                "label": "🎯 مطابقة المخزون بالعملاء",
                "url": "/projects/",
                "icon": "bi-bullseye",
                "btn_class": "btn-outline-warning"
            })
        if any(w in content for w in ('بائع', 'سيلز', 'مبيعات')):
            actions.append({
                "type": "reports_sales",
                "label": "📊 لوحة مؤشرات المبيعات",
                "url": "/reports/",
                "icon": "bi-graph-up-arrow",
                "btn_class": "btn-outline-info"
            })
        return actions

    def __str__(self):
        return f"[{self.get_sender_display()}] {self.content[:50]}"


class AITokenUsageLog(models.Model):
    """سجل تفصيلي لاستهلاك توكنز الذكاء الاصطناعي لكل استعلام"""
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ai_token_logs',
        verbose_name='المستخدم'
    )
    session = models.ForeignKey(
        AIChatSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='token_logs',
        verbose_name='الجلسة'
    )
    query_preview = models.CharField(max_length=255, verbose_name='نص السؤال')
    prompt_tokens = models.PositiveIntegerField(default=0, verbose_name='توكنز المدخلات (Prompt)')
    completion_tokens = models.PositiveIntegerField(default=0, verbose_name='توكنز الإجابة (Completion)')
    total_tokens = models.PositiveIntegerField(default=0, verbose_name='إجمالي التوكنز المستهلكة')
    model_used = models.CharField(max_length=100, default='gemini-2.5-flash', verbose_name='الموديل المستخدم')
    is_custom_key = models.BooleanField(default=False, verbose_name='تم بمفتاح خاص (BYOK)')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='وقت وتاريخ العملية')

    class Meta:
        verbose_name = 'سجل استهلاك الذكاء الاصطناعي'
        verbose_name_plural = 'سجلات استهلاك الذكاء الاصطناعي'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.total_tokens} tokens - {self.query_preview[:40]} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"

