"""AI Assistant Models - Stores Chat Sessions, Messages, and Analytics Metadata."""
from django.db import models
from django.contrib.auth import get_user_model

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
    raw_data_json = models.JSONField(blank=True, null=True, verbose_name='بيانات الجدول المستخرجة')
    chart_config_json = models.JSONField(blank=True, null=True, verbose_name='إعدادات الرسم البياني')
    execution_time_ms = models.PositiveIntegerField(default=0, verbose_name='وقت التنفيذ (مللي ثانية)')
    is_error = models.BooleanField(default=False, verbose_name='حدث خطأ')
    error_message = models.TextField(blank=True, null=True, verbose_name='رسالة الخطأ')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإرسال')

    class Meta:
        verbose_name = 'رسالة ذكاء اصطناعي'
        verbose_name_plural = 'رسائل الذكاء الاصطناعي'
        ordering = ['created_at']

    def __str__(self):
        return f"[{self.get_sender_display()}] {self.content[:50]}"
