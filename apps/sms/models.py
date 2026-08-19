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

    @classmethod
    def seed_default_templates(cls):
        """إنشاء القوالب الافتراضية للرسائل إذا لم تكن موجودة"""
        defaults = [
            {
                'title': 'ترحيب بعميل جديد',
                'category': 'welcome',
                'message_body': 'مرحباً بك {full_name} في شركة {company_name}. يسعدنا اهتمامكم بمشاريعنا وسيتواصل معكم مستشارك العقاري {assigned_agent} قريباً.',
            },
            {
                'title': 'تأكيد موعد معاينة / اجتماع',
                'category': 'meeting_confirmation',
                'message_body': 'عزيزنا {full_name}، نؤكد موعدكم لمعاينة مشاريع {company_name} مع المستشار العقاري {assigned_agent}. نتطلع للقائكم.',
            },
            {
                'title': 'تذكير بموعد استحقاق قسط',
                'category': 'payment_reminder',
                'message_body': 'عزيزنا {full_name}، نود تذكيركم بموعد استحقاق قسط وحدتكم {unit_number} بمشروع {project_name} بقيمة {amount} ج.م. شكراً لتعاملكم مع {company_name}.',
            },
            {
                'title': 'تذكير بموعد استحقاق شيك',
                'category': 'cheque_reminder',
                'message_body': 'عزيزنا {full_name}، نود لفت عنايتكم بموعد استحقاق الشيك الخاص بوحدتكم {unit_number} بمشروع {project_name}. شكراً لتعاونكم مع {company_name}.',
            },
            {
                'title': 'إشعار تحصيل شيك بنجاح',
                'category': 'cheque_collected',
                'message_body': 'عزيزنا {full_name}، تم بنجاح تحصيل الشيك الخاص بوحدتكم {unit_number} بمشروع {project_name}. شكراً لالتزامكم مع {company_name}.',
            },
            {
                'title': 'عرض ترويجي / إطلاق مرحلة جديدة',
                'category': 'promotional',
                'message_body': 'عميلنا العزيز {full_name}، يسر شركة {company_name} دعوتكم للاطلاع على أحدث عروض الوحدات الحصرية بمشروع {project_name}. للتفاصيل تواصل معنا.',
            },
            {
                'title': 'تواصل عام واستفسار',
                'category': 'general',
                'message_body': 'عزيزنا {full_name}، شكراً لتواصلكم مع شركة {company_name}. مستشارك العقاري: {assigned_agent}. نتمنى لكم يوماً سعيداً.',
            },
        ]
        for item in defaults:
            cls.objects.get_or_create(
                title=item['title'],
                defaults=item
            )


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


class SMSAutomationRule(models.Model):
    """قاعدة رسالة مؤتمتة / إرسال تلقائي"""
    TRIGGER_CHOICES = [
        ('installment_reminder', 'تذكير قبل ميعاد استحقاق القسط'),
        ('installment_overdue', 'تنبيه عند تأخر سداد القسط'),
        ('contract_welcome', 'تهنئة وترحيب بعميل تعاقد جديد (شراء وحدة)'),
        ('payment_received', 'شكر وتأكيد استلام سداد القسط/الدفعة'),
        ('lead_welcome', 'ترحيب بالعميل الجديد فور تسجيله'),
        ('activity_reminder', 'تذكير بموعد المعاينة أو الاجتماع'),
    ]

    trigger_type = models.CharField(
        max_length=50,
        choices=TRIGGER_CHOICES,
        unique=True,
        verbose_name='نوع الحدث المؤتمت'
    )
    title = models.CharField(max_length=150, verbose_name='عنوان القاعدة')
    description = models.TextField(blank=True, verbose_name='وصف القاعدة وفائدتها')
    is_active = models.BooleanField(default=True, verbose_name='تفعيل الأتمتة')
    days_offset = models.IntegerField(
        default=3,
        verbose_name='عدد الأيام (قبل / بعد الحدث)',
        help_text='مثال: 3 للأقساط المستحقة بعد 3 أيام، أو 1 للأقساط المتأخرة منذ يوم'
    )
    message_template = models.TextField(
        verbose_name='قالب نص الرسالة المؤتمتة',
        help_text='المتغيرات المدعومة: {full_name}, {amount}, {due_date}, {unit_number}, {project_name}, {company_name}, {receipt_number}, {assigned_agent}'
    )
    sender_id = models.CharField(
        max_length=50,
        blank=True,
        verbose_name='اسم الراسل المخصص',
        help_text='اتركه فارغاً لاستخدام اسم الراسل الافتراضي للبوابة'
    )
    total_sent = models.PositiveIntegerField(default=0, verbose_name='إجمالي الرسائل المرسلة')
    last_run_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ آخر تشغيل')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'قاعدة رسالة مؤتمتة'
        verbose_name_plural = 'قواعد الرسائل المؤتمتة'
        ordering = ['id']

    def __str__(self):
        return f"{self.title} ({'نشط' if self.is_active else 'معطل'})"

    @classmethod
    def seed_default_rules(cls):
        """إنشاء القواعد الافتراضية الست إذا لم تكن موجودة"""
        defaults = [
            {
                'trigger_type': 'installment_reminder',
                'title': 'تذكير قبل ميعاد القسط',
                'description': 'إرسال تذكير تلقائي وودي للعميل قبل موعد استحقاق القسط بـ 3 أيام.',
                'is_active': True,
                'days_offset': 3,
                'message_template': 'عزيزنا {full_name}، نود تذكيركم بموعد استحقاق قسط وحدتكم {unit_number} بمشروع {project_name} بقيمة {amount} ج.م والمستحق بتاريخ {due_date}. شكراً لثقتكم بشركة {company_name}.',
            },
            {
                'trigger_type': 'contract_welcome',
                'title': 'تهنئة وترحيب عند شراء وحدة وتعاقد جديد',
                'description': 'إرسال تهنئة فورية للعميل بمجرد إتمام التعاقد وحجز الوحدة في النظام.',
                'is_active': True,
                'days_offset': 0,
                'message_template': 'ألف مبروك عزيزنا {full_name}! نبارك لكم تعاقدكم على الوحدة {unit_number} بمشروع {project_name}. يسعدنا دائماً خدمتكم في شركة {company_name}. مسؤول المبيعات: {assigned_agent}.',
            },
            {
                'trigger_type': 'payment_received',
                'title': 'تأكيد وشكر استلام سداد القسط',
                'description': 'إرسال إشعار فوري للعميل عند تسجيل سداد القسط وتأكيد استلام المبلغ ورقم الإيصال.',
                'is_active': True,
                'days_offset': 0,
                'message_template': 'عزيزنا {full_name}، تم بنجاح استلام سداد دفعتكم بقيمة {amount} ج.م للوحدة {unit_number} بمشروع {project_name} (إيصال رقم: {receipt_number}). شكراً لالتزامكم مع {company_name}.',
            },
            {
                'trigger_type': 'installment_overdue',
                'title': 'تنبيه تأخر سداد القسط',
                'description': 'إرسال تنبيه ودي للعميل عند تجاوز تاريخ الاستحقاق دون سداد.',
                'is_active': False,
                'days_offset': 2,
                'message_template': 'عزيزنا {full_name}، نود لفت عنايتكم بأن قسط الوحدة {unit_number} بمشروع {project_name} بقيمة {amount} ج.م كان مستحقاً بتاريخ {due_date}. يرجى التكرم بالسداد أو التواصل معنا بشركة {company_name}.',
            },
            {
                'trigger_type': 'lead_welcome',
                'title': 'ترحيب بالعميل الجديد عند التسجيل',
                'description': 'إرسال رسالة ترحيبية بالعميل فور تسجيل بياناته في النظام من الحملات أو المبيعات.',
                'is_active': True,
                'days_offset': 0,
                'message_template': 'مرحباً بك {full_name} في شركة {company_name}. يسعدنا اهتمامكم بمشاريعنا وسيقوم مستشارك العقاري {assigned_agent} بالتواصل معكم قريباً.',
            },
            {
                'trigger_type': 'activity_reminder',
                'title': 'تذكير بموعد المعاينة أو الاجتماع',
                'description': 'تذكير العميل بموعد زيارة الموقع أو جلسة المعاينة المجدولة.',
                'is_active': True,
                'days_offset': 1,
                'message_template': 'عزيزنا {full_name}، نود تذكيركم بموعدكم غداً للمعاينة الخاصة بمشاريع {company_name} مع المستشار {assigned_agent}. نتطلع للقائكم.',
            },
        ]
        for item in defaults:
            cls.objects.get_or_create(
                trigger_type=item['trigger_type'],
                defaults=item
            )


class SMSAutomationExecutionLog(models.Model):
    """سجل تنفيذ الأتمتة لمنع تكرار الإرسال لنفس الحدث/القسط"""
    rule = models.ForeignKey(SMSAutomationRule, on_delete=models.CASCADE, related_name='execution_logs')
    target_identifier = models.CharField(
        max_length=150,
        db_index=True,
        verbose_name='المعرف المستهدف',
        help_text='مثال: installment_105_due_3days أو contract_25'
    )
    recipient_phone = models.CharField(max_length=30, verbose_name='رقم الهاتف')
    lead = models.ForeignKey('leads.Lead', on_delete=models.SET_NULL, null=True, blank=True, verbose_name='العميل')
    status = models.CharField(max_length=20, default='sent', verbose_name='الحالة')
    executed_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name='وقت التنفيذ')

    class Meta:
        verbose_name = 'سجل تنفيذ أتمتة'
        verbose_name_plural = 'سجلات تنفيذ الأتمتة'
        indexes = [
            models.Index(fields=['rule', 'target_identifier']),
        ]

    def __str__(self):
        return f"{self.rule.title} -> {self.recipient_phone} ({self.executed_at.strftime('%Y-%m-%d %H:%M')})"

