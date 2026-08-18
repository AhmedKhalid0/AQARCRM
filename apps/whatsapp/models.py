from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta


class WhatsAppConfig(models.Model):
    """إعدادات الربط المباشر مع Meta WhatsApp Cloud API"""
    phone_number_id = models.CharField(max_length=100, blank=True, verbose_name='Phone Number ID')
    business_account_id = models.CharField(max_length=100, blank=True, verbose_name='WhatsApp Business Account ID (WABA ID)')
    access_token = models.TextField(blank=True, verbose_name='Permanent Access Token')
    verify_token = models.CharField(
        max_length=255,
        default='aqar_crm_meta_webhook_secret_2026',
        verbose_name='Webhook Verification Token (كود التحقق)'
    )
    app_secret = models.CharField(max_length=255, blank=True, verbose_name='Meta App Secret (للتحقق الأمني)')
    is_active = models.BooleanField(default=False, verbose_name='تفعيل الربط السحابي')

    # Lead Ingestion Settings
    auto_create_lead = models.BooleanField(
        default=True,
        verbose_name='إنشاء عميل (Lead) تلقائياً عند استلام رسالة من رقم جديد'
    )
    auto_reply_enabled = models.BooleanField(
        default=True,
        verbose_name='تفعيل الرد الترحيبي الآلي الفوري'
    )
    auto_reply_text = models.TextField(
        default="أهلاً بك عميلنا العزيز في شركة عقار.\nتم استلام رسالتك بنجاح، وسيقوم أحد مستشارينا العقاريين بالتواصل معك فوراً وموافاتك بكافة التفاصيل.\n\nيسعدنا دائماً خدمتك.",
        verbose_name='نص الرسالة الترحيبية الآلية'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'إعدادات واتساب السحابي'
        verbose_name_plural = 'إعدادات واتساب السحابي'

    def __str__(self):
        return f"إعدادات واتساب ({'مفعل' if self.is_active else 'معطل'})"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj


class WhatsAppConversation(models.Model):
    """جلسة محادثة واتساب مربوطة بعميل ومسؤول مبيعات"""
    lead = models.ForeignKey(
        'leads.Lead',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='whatsapp_conversations',
        verbose_name='العميل'
    )
    phone = models.CharField(max_length=30, db_index=True, verbose_name='رقم الهاتف')
    profile_name = models.CharField(max_length=150, blank=True, verbose_name='اسم بروفايل الواتساب')
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_whatsapp_conversations',
        verbose_name='المسؤول'
    )
    last_message_at = models.DateTimeField(default=timezone.now, db_index=True, verbose_name='آخر رسالة في')
    last_message_preview = models.CharField(max_length=255, blank=True, verbose_name='معاينة آخر رسالة')
    unread_count = models.PositiveIntegerField(default=0, verbose_name='الرسائل غير المقروءة')
    window_expires_at = models.DateTimeField(null=True, blank=True, verbose_name='انتهاء نافذة الـ 24 ساعة')
    is_archived = models.BooleanField(default=False, verbose_name='مؤرشفة')

    # Facebook / Instagram Ad referral attribution
    ad_id = models.CharField(max_length=100, blank=True, verbose_name='معرف إعلان فيسبوك')
    ad_title = models.CharField(max_length=255, blank=True, verbose_name='عنوان الإعلان')
    ad_source_url = models.URLField(max_length=500, blank=True, verbose_name='رابط الإعلان')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'محادثة واتساب'
        verbose_name_plural = 'محادثات الواتساب'
        ordering = ['-last_message_at']

    def __str__(self):
        name = self.lead.full_name if self.lead else (self.profile_name or self.phone)
        return f"محادثة {name} ({self.phone})"

    @property
    def display_name(self):
        if self.lead and self.lead.full_name:
            return self.lead.full_name
        return self.profile_name or self.phone

    @property
    def is_window_open(self):
        """التحقق مما إذا كانت نافذة الـ 24 ساعة المجانية للمحادثة مفتوحة حالياً"""
        if not self.window_expires_at:
            return False
        return self.window_expires_at > timezone.now()

    def touch_window(self):
        """تحديث شباك الـ 24 ساعة عند استلام رسالة جديدة من العميل"""
        self.window_expires_at = timezone.now() + timedelta(hours=24)
        self.save(update_fields=['window_expires_at'])


class WhatsAppMessage(models.Model):
    """رسالة واتساب مفردة واردة أو صادرة"""
    DIRECTION_CHOICES = [
        ('inbound', 'وارد'),
        ('outbound', 'صادر'),
    ]
    MESSAGE_TYPE_CHOICES = [
        ('text', 'نص'),
        ('image', 'صورة'),
        ('document', 'مستند'),
        ('audio', 'صوت'),
        ('video', 'فيديو'),
        ('location', 'موقع'),
        ('template', 'قالب'),
        ('other', 'أخرى'),
    ]
    STATUS_CHOICES = [
        ('pending', 'قيد الإرسال'),
        ('sent', 'تم الإرسال'),
        ('delivered', 'تم التسليم'),
        ('read', 'تمت القراءة'),
        ('failed', 'فشل الإرسال'),
    ]

    conversation = models.ForeignKey(
        WhatsAppConversation,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name='المحادثة'
    )
    message_id = models.CharField(
        max_length=150,
        unique=True,
        db_index=True,
        verbose_name='معرف الرسالة (WAMID)'
    )
    direction = models.CharField(max_length=10, choices=DIRECTION_CHOICES, verbose_name='الاتجاه')
    message_type = models.CharField(max_length=20, choices=MESSAGE_TYPE_CHOICES, default='text', verbose_name='نوع الرسالة')
    text = models.TextField(blank=True, verbose_name='نص الرسالة')
    media_url = models.URLField(max_length=500, blank=True, verbose_name='رابط الميديا')
    media_id = models.CharField(max_length=100, blank=True, verbose_name='معرف الميديا لدى Meta')
    media_mime_type = models.CharField(max_length=100, blank=True, verbose_name='نوع الملف')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='sent', verbose_name='الحالة')
    error_message = models.TextField(blank=True, verbose_name='رسالة الخطأ')
    
    sent_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_whatsapp_messages',
        verbose_name='أرسلت بواسطة'
    )
    raw_payload = models.JSONField(default=dict, blank=True, verbose_name='بيانات Meta الأصلية')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name='تاريخ الإرسال')

    class Meta:
        verbose_name = 'رسالة واتساب'
        verbose_name_plural = 'رسائل الواتساب'
        ordering = ['created_at']

    def __str__(self):
        preview = (self.text[:30] + '...') if len(self.text) > 30 else self.text
        return f"[{self.get_direction_display()}] {preview or self.message_type}"


class WhatsAppWebhookLog(models.Model):
    """سجل إشعارات Webhook للتدقيق واستكشاف الأخطاء"""
    event_type = models.CharField(max_length=50, verbose_name='نوع الحدث')
    sender_phone = models.CharField(max_length=30, blank=True, verbose_name='رقم الراسل')
    payload = models.JSONField(default=dict, verbose_name='بيانات الإشعار')
    status = models.CharField(max_length=20, default='processed', verbose_name='الحالة')
    error_details = models.TextField(blank=True, verbose_name='تفاصيل الخطأ')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'سجل إشعارات Webhook'
        verbose_name_plural = 'سجلات إشعارات Webhook'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.event_type} - {self.sender_phone} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"
