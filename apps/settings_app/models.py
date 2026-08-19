"""Settings App Models - Dynamic choices and system configuration."""
from django.db import models


class SystemSettings(models.Model):
    """إعدادات النظام العامة - سجل واحد فقط"""
    currency_code = models.CharField(max_length=10, default='EGP', verbose_name='رمز العملة')
    currency_symbol = models.CharField(max_length=10, default='ج.م', verbose_name='رمز العملة المختصر')
    company_name = models.CharField(max_length=200, default='AQAR CRM', verbose_name='اسم الشركة')
    company_logo = models.ImageField(upload_to='settings/', blank=True, null=True, verbose_name='شعار الشركة')
    company_phone = models.CharField(max_length=30, blank=True, verbose_name='هاتف الشركة')
    company_whatsapp = models.CharField(max_length=30, blank=True, verbose_name='واتساب الشركة')
    company_email = models.EmailField(blank=True, verbose_name='بريد الشركة')
    company_address = models.TextField(blank=True, verbose_name='عنوان الشركة')
    company_website = models.URLField(blank=True, verbose_name='موقع الشركة')
    default_language = models.CharField(max_length=5, default='ar',
                                        choices=[('ar', 'العربية'), ('en', 'English')],
                                        verbose_name='اللغة الافتراضية')
    items_per_page = models.PositiveIntegerField(default=25, verbose_name='عناصر لكل صفحة')
    notification_enabled = models.BooleanField(default=True, verbose_name='تفعيل الإشعارات')
    
    # ─── Lead Distribution Settings ───
    DISTRIBUTION_STRATEGIES = [
        ('workload', 'موازنة حجم العمل (الأقل انشغالاً)'),
        ('round_robin', 'توزيع تدويري عادل (Round Robin)'),
        ('project_match', 'توزيع تخصصي حسب المشروع (Project-Based)'),
        ('score_tier', 'توزيع ذكي حسب الجدية (Score-Based)'),
    ]
    auto_distribute_leads = models.BooleanField(default=True, verbose_name='تفعيل التوزيع الآلي للعملاء')
    distribution_strategy = models.CharField(
        max_length=30,
        choices=DISTRIBUTION_STRATEGIES,
        default='workload',
        verbose_name='استراتيجية التوزيع الآلي'
    )
    max_daily_leads_per_agent = models.PositiveIntegerField(
        default=0,
        verbose_name='الحد الأقصى للعملاء الجدد يومياً لكل بائع',
        help_text='0 تعني بدون حد أقصى'
    )
    auto_distribute_on_import = models.BooleanField(
        default=True,
        verbose_name='توزيع العملاء تلقائياً عند استيراد Excel'
    )
    last_assigned_agent = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
        verbose_name='آخر بائع تم التعيين له'
    )
    
    # ─── Broker Commission Policy Settings ───
    BROKER_COMMISSION_POLICIES = [
        ('first_deal_only', 'البيعة الأولى فقط لكل عميل (First Deal Per Client Only)'),
        ('all_deals', 'كافة بيعات العميل مدى الحياة (All Deals For Client / Lifetime)'),
    ]
    broker_commission_policy = models.CharField(
        max_length=30,
        choices=BROKER_COMMISSION_POLICIES,
        default='first_deal_only',
        verbose_name='سياسة استحقاق عمولة البروكر',
        help_text='تحديد ما إذا كانت عمولة البروكر تُحتسب على أول بيعة فقط للعميل أم على كافة البيعات اللاحقة لنفس العميل'
    )

    installment_reminder_days = models.PositiveIntegerField(default=10, verbose_name='إرسال تذكير الأقساط قبل (يوم)')
    
    # ─── Stale Leads Alerts Settings ───
    stale_lead_days = models.PositiveIntegerField(
        default=5,
        blank=True,
        null=True,
        verbose_name='مهلة اعتبار العميل مهملاً (أيام)'
    )
    stale_lead_alert_enabled = models.BooleanField(
        default=True,
        verbose_name='تفعيل تنبيهات العملاء المهملين'
    )
    
    whatsapp_contract_message = models.TextField(
        default="أهلاً بك عميلنا العزيز،\nمرفق لسيادتكم كشف حساب يوضح تفاصيل عقدكم وموقف الأقساط المتبقية.\n\nيمكنكم الاطلاع عليه عبر الرابط التالي:\n{public_url}\n\nشكراً لثقتكم بنا.",
        verbose_name='رسالة مشاركة العقد (واتساب)'
    )
    whatsapp_reminder_message = models.TextField(
        default="أهلاً بك عميلنا العزيز،\nيرجى العلم بأنه قد اقترب موعد سداد ({installment_title}) الخاص بالعقد رقم {invoice_number}.\n\n- تاريخ الاستحقاق: {due_date}\n- المبلغ المطلوب: {remaining_amount} ج.م\n\nنرجو من سيادتكم المبادرة بالسداد. شكراً لتعاونكم.",
        verbose_name='رسالة تذكير الأقساط (واتساب)'
    )
    whatsapp_partial_payment_message = models.TextField(
        default="أهلاً بك عميلنا العزيز،\nنشكرك على الدفعة المقدمة. نود تذكيرك بأن هناك جزء متبقي من ({installment_title}) الخاص بالعقد رقم {invoice_number}.\n\n- المبلغ المتبقي: {remaining_amount} ج.م\n\nنرجو من سيادتكم المبادرة بسداد الجزء المتبقي. شكراً لتعاونكم.",
        verbose_name='رسالة تذكير بجزء متبقي من قسط (واتساب)'
    )
    whatsapp_installment_paid_message = models.TextField(
        default="أهلاً بك عميلنا العزيز،\nتم استلام دفعة ({installment_title}) الخاص بالعقد رقم {invoice_number} بنجاح.\n\nنشكرك على التزامك، ونسعد دائماً بخدمتك.",
        verbose_name='رسالة تأكيد سداد قسط (واتساب)'
    )
    
    # ─── SMS Contract & Installment Templates ───
    sms_contract_message = models.TextField(
        default="عزيزنا {full_name}، مرفق تفاصيل كشف حساب عقدكم رقم {invoice_number} بمشروع {project_name}. للاطلاع: {public_url} - {company_name}",
        verbose_name='رسالة مشاركة العقد (SMS)'
    )
    sms_reminder_message = models.TextField(
        default="عزيزنا {full_name}، نود تذكيركم بموعد استحقاق {installment_title} للعقد {invoice_number} بمبلغ {remaining_amount} ج.م في تاريخ {due_date}. - {company_name}",
        verbose_name='رسالة تذكير الأقساط (SMS)'
    )
    sms_partial_payment_message = models.TextField(
        default="عزيزنا {full_name}، نود تذكيركم بأن هناك جزء متبقي قدره {remaining_amount} ج.م من {installment_title} للعقد {invoice_number}. - {company_name}",
        verbose_name='رسالة تذكير جزء متبقي من قسط (SMS)'
    )
    sms_installment_paid_message = models.TextField(
        default="عزيزنا {full_name}، تم استلام سداد {installment_title} للعقد {invoice_number} بنجاح. شكراً لتعاملكم مع {company_name}.",
        verbose_name='رسالة تأكيد سداد قسط (SMS)'
    )

    # ─── AI Assistant Governance & Safety Settings ───
    ai_assistant_enabled = models.BooleanField(
        default=True,
        verbose_name='تفعيل المساعد التحليلي الذكي (AI Assistant)'
    )
    ai_daily_limit_per_user = models.PositiveIntegerField(
        default=50,
        verbose_name='الحد الأقصى للأسئلة اليومية لكل مستخدم',
        help_text='0 تعني بدون حد أقصى'
    )
    ai_rate_limit_per_minute = models.PositiveIntegerField(
        default=5,
        verbose_name='الحد الأقصى للأسئلة في الدقيقة لكل مستخدم'
    )
    ai_allowed_roles = models.CharField(
        max_length=255,
        default='admin,sales_manager,general_manager',
        verbose_name='الأدوار المسموح لها باستخدام الذكاء الاصطناعي',
        help_text='قائمة الأدوار مفصولة بفواصل، مثل: admin,sales_manager,general_manager'
    )

    class Meta:
        verbose_name = 'إعدادات النظام'
        verbose_name_plural = 'إعدادات النظام'

    def __str__(self):
        return self.company_name

    def save(self, *args, **kwargs):
        # Ensure only one settings record
        self.pk = 1
        super().save(*args, **kwargs)
        from django.core.cache import cache
        cache.delete('system_settings')

    @classmethod
    def get_settings(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class DynamicChoice(models.Model):
    """فئة اختيار ديناميكية"""
    category = models.CharField(max_length=100, unique=True, verbose_name='الفئة')
    category_ar = models.CharField(max_length=100, verbose_name='الفئة بالعربية')
    description = models.TextField(blank=True, verbose_name='الوصف')
    is_active = models.BooleanField(default=True, verbose_name='نشط')

    class Meta:
        verbose_name = 'فئة ديناميكية'
        verbose_name_plural = 'الفئات الديناميكية'
        ordering = ['category_ar']

    def __str__(self):
        return self.category_ar


class DynamicChoiceOption(models.Model):
    """خيار ضمن فئة ديناميكية"""
    category = models.ForeignKey(DynamicChoice, on_delete=models.CASCADE,
                                 related_name='options', verbose_name='الفئة')
    value = models.CharField(max_length=200, verbose_name='القيمة')
    value_ar = models.CharField(max_length=200, verbose_name='القيمة بالعربية')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')
    is_active = models.BooleanField(default=True, verbose_name='نشط')

    class Meta:
        verbose_name = 'خيار ديناميكي'
        verbose_name_plural = 'الخيارات الديناميكية'
        ordering = ['order']
        unique_together = [('category', 'value')]

    def __str__(self):
        return self.value_ar
