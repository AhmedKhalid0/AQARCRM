from django.db import models
from django.contrib.auth.models import User
from decimal import Decimal


class SMSGatewayConfig(models.Model):
    """إعدادات بوابة الرسائل النصية القصيرة (Solo Model)"""
    PROVIDER_CHOICES = [
        ('mock', 'وضع المحاكاة والتجربة (Mock Simulator)'),
        ('victorylink', '1. VictoryLink (فيكتوري لينك مصر)'),
        ('smsmisr', '2. SMS Misr (إس إم إس مصر - smsmisr.com)'),
        ('vodafone', '3. Vodafone Egypt SMS (فودافون مصر للأعمال)'),
        ('orange', '4. Orange Egypt SMS (أورانج مصر للأعمال)'),
        ('cequens', '5. CEQUENS Egypt (سيكوينز مصر)'),
        ('twilio', 'Twilio SMS Gateway (دولي)'),
        ('generic_http', 'بوابة مخصصة (Generic HTTP / REST API)'),
    ]

    provider = models.CharField(
        max_length=50,
        choices=PROVIDER_CHOICES,
        default='mock',
        verbose_name='مزود خدمة الرسائل'
    )
    is_active = models.BooleanField(default=True, verbose_name='تفعيل خدمة الرسائل')
    sender_id = models.CharField(
        max_length=50,
        default='AQAR CRM',
        verbose_name='اسم الراسل (Sender ID)',
        help_text='اسم الراسل المعتمد لدى شبكات المحمول'
    )

    # Twilio / API Credentials
    account_sid = models.CharField(max_length=255, blank=True, verbose_name='Account SID / Username')
    auth_token = models.CharField(max_length=255, blank=True, verbose_name='Auth Token / Password')
    api_key = models.CharField(max_length=255, blank=True, verbose_name='API Key')
    api_secret = models.CharField(max_length=255, blank=True, verbose_name='API Secret')
    from_number = models.CharField(max_length=50, blank=True, verbose_name='From Number (Twilio)')

    # Custom Generic HTTP Configuration
    custom_api_url = models.URLField(
        blank=True,
        verbose_name='رابط الـ API المخصص',
        help_text='مثال: https://api.sms-provider.com/v1/send'
    )
    custom_http_method = models.CharField(
        max_length=10,
        choices=[('POST', 'POST'), ('GET', 'GET')],
        default='POST',
        verbose_name='طريقة الطلب (HTTP Method)'
    )
    custom_headers_json = models.TextField(
        blank=True,
        default='{"Content-Type": "application/json"}',
        verbose_name='رؤوس الطلب (Headers JSON)'
    )
    custom_payload_template = models.TextField(
        blank=True,
        default='{"to": "{to}", "text": "{text}", "sender": "{sender}"}',
        verbose_name='قالب البيانات (Payload Template)'
    )

    # Testing & Balance
    test_recipient = models.CharField(
        max_length=30,
        blank=True,
        default='01000000000',
        verbose_name='رقم هاتف التجربة'
    )
    cached_balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name='الرصيد المتاح'
    )
    balance_currency = models.CharField(max_length=10, default='EGP', verbose_name='عملة الرصيد')
    last_balance_check = models.DateTimeField(null=True, blank=True, verbose_name='آخر فحص للرصيد')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='آخر تحديث')

    class Meta:
        verbose_name = 'إعدادات بوابة الرسائل'
        verbose_name_plural = 'إعدادات بوابة الرسائل'

    def __str__(self):
        return f"SMS Gateway ({self.get_provider_display()})"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class SMSTemplate(models.Model):
    """قوالب الرسائل النصية الجاهزة"""
    CATEGORY_CHOICES = [
        ('general', 'عام'),
        ('welcome', 'ترحيب بعميل جديد'),
        ('payment_reminder', 'تذكير بموعد قسط'),
        ('cheque_reminder', 'تذكير بموعد استحقاق شيك'),
        ('cheque_collected', 'إشعار تحصيل شيك'),
        ('meeting_confirmation', 'تأكيد موعد اجتماع/معاينة'),
        ('promotional', 'عرض ترويجي / إطلاق مشروع'),
    ]

    title = models.CharField(max_length=150, verbose_name='عنوان القالب')
    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES,
        default='general',
        verbose_name='تصنيف القالب'
    )
    message_body = models.TextField(
        verbose_name='نص الرسالة',
        help_text='المتغيرات المدعومة: {full_name}, {phone}, {company_name}, {assigned_agent}, {project_name}, {unit_number}, {due_date}, {amount}, {invoice_number}'
    )
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sms_templates',
        verbose_name='تم الإنشاء بواسطة'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='تاريخ التعديل')

    class Meta:
        verbose_name = 'قالب رسالة SMS'
        verbose_name_plural = 'قوالب رسائل SMS'
        ordering = ['category', 'title']

    def __str__(self):
        return f"{self.title} ({self.get_category_display()})"


class SMSCampaign(models.Model):
    """سجل حملات الإرسال الجماعي"""
    title = models.CharField(max_length=200, verbose_name='اسم الحملة')
    target_description = models.CharField(max_length=255, blank=True, verbose_name='الفئة المستهدفة')
    template = models.ForeignKey(
        SMSTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='campaigns',
        verbose_name='القالب المستخدم'
    )
    message_body = models.TextField(verbose_name='نص الرسالة المستخدم')
    total_recipients = models.PositiveIntegerField(default=0, verbose_name='إجمالي المستلمين')
    sent_count = models.PositiveIntegerField(default=0, verbose_name='المرسل بنجاح')
    failed_count = models.PositiveIntegerField(default=0, verbose_name='الفاشل')
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sms_campaigns',
        verbose_name='المرسل'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإرسال')

    class Meta:
        verbose_name = 'حملة رسائل جماعية'
        verbose_name_plural = 'حملات الرسائل الجماعية'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.sent_count}/{self.total_recipients})"

    @property
    def success_rate(self):
        if self.total_recipients > 0:
            return min(100, int((self.sent_count / self.total_recipients) * 100))
        return 0


class SMSMessageLog(models.Model):
    """سجل الرسائل المرسلة الفردية والجماعية"""
    STATUS_CHOICES = [
        ('pending', 'قيد الإرسال'),
        ('sent', 'تم الإرسال'),
        ('delivered', 'تم التسليم'),
        ('failed', 'فشل الإرسال'),
    ]

    recipient_phone = models.CharField(max_length=50, db_index=True, verbose_name='رقم الهاتف المستلم')
    lead = models.ForeignKey(
        'leads.Lead',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sms_logs',
        verbose_name='العميل المرتبط'
    )
    message_body = models.TextField(verbose_name='نص الرسالة')
    provider = models.CharField(max_length=50, verbose_name='مزود الخدمة')
    sender_id = models.CharField(max_length=50, blank=True, verbose_name='اسم الراسل')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='sent',
        db_index=True,
        verbose_name='حالة الرسالة'
    )
    parts_count = models.PositiveIntegerField(default=1, verbose_name='عدد أجزاء الرسالة')
    cost_or_units = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('1.00'),
        verbose_name='التكلفة / الوحدات'
    )
    provider_message_id = models.CharField(max_length=150, blank=True, verbose_name='معرف الرسالة من المزود')
    error_message = models.TextField(blank=True, verbose_name='تفاصيل الخطأ إن وجد')
    campaign = models.ForeignKey(
        SMSCampaign,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='messages',
        verbose_name='الحملة المرتبطة'
    )
    sent_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_sms_messages',
        verbose_name='المستخدم المرسل'
    )
    sent_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name='وقت الإرسال')

    class Meta:
        verbose_name = 'سجل رسالة SMS'
        verbose_name_plural = 'سجل رسائل SMS'
        ordering = ['-sent_at']

    def __str__(self):
        return f"{self.recipient_phone} - {self.get_status_display()} ({self.sent_at.strftime('%Y-%m-%d %H:%M')})"
