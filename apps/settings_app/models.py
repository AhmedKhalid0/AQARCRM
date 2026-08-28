"""Settings App Models - Dynamic choices and system configuration."""
from django.db import models


class SubscriptionPlan(models.Model):
    """باقات الاشتراك لنظام الـ SaaS"""
    name_ar = models.CharField(max_length=100, verbose_name='اسم الباقة (عربي)')
    name = models.CharField(max_length=100, blank=True, verbose_name='اسم الباقة (إنجليزي)')
    code = models.CharField(max_length=50, unique=True, verbose_name='كود الباقة')
    description = models.TextField(blank=True, verbose_name='وصف ومميزات الباقة')
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='السعر الشهري')
    ai_monthly_token_quota = models.BigIntegerField(default=1000000, verbose_name='كوتا التوكنز الشهرية للذكاء الاصطناعي')
    max_users = models.PositiveIntegerField(default=10, verbose_name='أقصى عدد مستخدمين (0 = غير محدود)')
    max_projects = models.PositiveIntegerField(default=0, verbose_name='أقصى عدد مشاريع (0 = غير محدود)')
    max_leads_monthly = models.PositiveIntegerField(default=0, verbose_name='أقصى عدد عملاء شهرياً (0 = غير محدود)')
    has_whatsapp = models.BooleanField(default=True, verbose_name='تفعيل رسائل ومحادثات الواتساب')
    has_sms = models.BooleanField(default=True, verbose_name='تفعيل رسائل الـ SMS القصيرة')
    has_voip = models.BooleanField(default=True, verbose_name='تفعيل السنترال والمكالمات السحابية VoIP')
    has_meta_leads = models.BooleanField(default=True, verbose_name='تفعيل استيراد إعلانات ميتا (Facebook Lead Ads)')
    has_ai_assistant = models.BooleanField(default=True, verbose_name='تفعيل المساعد التحليلي الذكي (AI Assistant)')
    has_automation = models.BooleanField(default=True, verbose_name='تفعيل محرك الأتمتة وسير العمل (Automation Engine)')
    has_cheques = models.BooleanField(default=True, verbose_name='تفعيل إدارة وحوافظ الشيكات (Cheques Module)')
    has_commissions = models.BooleanField(default=True, verbose_name='تفعيل إدارة العمولات والوسطاء (Commissions & Brokers)')
    has_reports_advanced = models.BooleanField(default=True, verbose_name='تفعيل التقارير والتدفقات النقدية المتقدمة')
    is_active = models.BooleanField(default=True, verbose_name='نشطة')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')

    class Meta:
        verbose_name = 'باقة اشتراك'
        verbose_name_plural = 'باقات الاشتراك'
        ordering = ['order', 'price']

    def __str__(self):
        return f"{self.name_ar} ({self.price} ج.م/شهر)"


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
    company_commercial_register = models.CharField(max_length=100, blank=True, verbose_name='رقم السجل التجاري')
    company_tax_card = models.CharField(max_length=100, blank=True, verbose_name='رقم البطاقة الضريبية')
    company_representative = models.CharField(max_length=150, blank=True, verbose_name='الممثل القانوني / المفوض بالتوقيع')
    company_representative_title = models.CharField(max_length=100, default='رئيس مجلس الإدارة', blank=True, verbose_name='صفة الممثل القانوني')
    default_language = models.CharField(max_length=5, default='ar',
                                        choices=[('ar', 'العربية'), ('en', 'English')],
                                        verbose_name='اللغة الافتراضية')
    items_per_page = models.PositiveIntegerField(default=25, verbose_name='عناصر لكل صفحة')
    notification_enabled = models.BooleanField(default=True, verbose_name='تفعيل الإشعارات')

    # ─── Subscription & Plan Settings ───
    subscription_plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='companies_subscribed',
        verbose_name='باقة الاشتراك الحالية'
    )
    SUBSCRIPTION_STATUSES = [
        ('active', 'نشط (Active)'),
        ('trial', 'فترة تجريبية (Trial)'),
        ('past_due', 'متأخر السداد (Past Due)'),
        ('suspended', 'موقوف مؤقتاً (Suspended)'),
        ('cancelled', 'ملغي (Cancelled)'),
    ]
    subscription_status = models.CharField(
        max_length=20,
        choices=SUBSCRIPTION_STATUSES,
        default='active',
        verbose_name='حالة الاشتراك'
    )
    subscription_start_date = models.DateField(null=True, blank=True, verbose_name='تاريخ بداية الاشتراك')
    subscription_end_date = models.DateField(null=True, blank=True, verbose_name='تاريخ انتهاء الاشتراك / التجديد')
    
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

    # ─── AI Assistant Governance & Quota Settings ───
    ai_assistant_enabled = models.BooleanField(
        default=True,
        verbose_name='تفعيل المساعد التحليلي الذكي (AI Assistant)'
    )
    ai_monthly_token_quota = models.BigIntegerField(
        default=1000000,
        verbose_name='الحد الشهري لتوكنز الذكاء الاصطناعي',
        help_text='0 تعني غير محدود (أو الاعتماد على المفتاح الخاص)'
    )
    ai_tokens_used_this_month = models.BigIntegerField(
        default=0,
        verbose_name='التوكنز المستهلكة هذا الشهر'
    )
    ai_extra_tokens_balance = models.BigIntegerField(
        default=0,
        verbose_name='رصيد التوكنز الإضافية المشتراة'
    )
    ai_last_reset_date = models.DateField(
        null=True,
        blank=True,
        verbose_name='تاريخ آخر تصفير شهري'
    )
    custom_gemini_api_key = models.CharField(
        max_length=255,
        blank=True,
        verbose_name='مفتاح Gemini API خاص بالشركة (BYOK)',
        help_text='اختياري: إذا وُضع، يتم استخدام مفتاح الشركة مباشرة وإلغاء قيود الكوتا'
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

    # ─── Cloudflare R2 Cloud Storage Settings (BYOS) ───
    storage_type = models.CharField(
        max_length=30,
        default='system_shared',
        choices=[
            ('system_shared', 'حاوية النظام المركزية المشتركة (Master R2)'),
            ('custom_company_r2', 'حساب وحاوية Cloudflare R2 خاصة بالشركة (BYOS)'),
        ],
        verbose_name='نوع التخزين السحابي'
    )
    r2_account_id = models.CharField(max_length=255, blank=True, verbose_name='معرف حساب Cloudflare (Account ID)')
    r2_access_key_id = models.CharField(max_length=255, blank=True, verbose_name='مفتاح وصول R2 (Access Key ID)')
    r2_secret_access_key = models.CharField(max_length=255, blank=True, verbose_name='المفتاح السري لـ R2 (Secret Access Key)')
    r2_bucket_name = models.CharField(max_length=255, blank=True, verbose_name='اسم حاوية R2 (Bucket Name)')
    r2_custom_domain = models.CharField(max_length=255, blank=True, verbose_name='الدومين الخاص بـ R2 (Custom Domain)')

    @property
    def is_custom_ai_key_active(self):
        """التحقق مما إذا كانت الشركة تستخدم مفتاح Gemini خاصاً بها"""
        return bool(self.custom_gemini_api_key and self.custom_gemini_api_key.strip())

    @property
    def total_ai_token_limit(self):
        """إجمالي رصيد التوكنز المتاح (الكوتا الشهرية + الرصيد الإضافي)"""
        return self.ai_monthly_token_quota + self.ai_extra_tokens_balance

    @property
    def ai_tokens_remaining(self):
        """التوكنز المتبقية في رصيد الشهر الحالي"""
        if self.is_custom_ai_key_active:
            return 999999999
        remaining = self.total_ai_token_limit - self.ai_tokens_used_this_month
        return max(0, remaining)

    @property
    def ai_quota_usage_percent(self):
        """نسبة استهلاك التوكنز المئوية"""
        if self.is_custom_ai_key_active:
            return 0
        total = self.total_ai_token_limit
        if total <= 0:
            return 100 if self.ai_tokens_used_this_month > 0 else 0
        pct = (self.ai_tokens_used_this_month / total) * 100
        return min(100, round(pct, 1))

    @property
    def is_ai_quota_exceeded(self):
        """هل تم تجاوز كوتا الذكاء الاصطناعي للشهر الحالي؟"""
        if self.is_custom_ai_key_active:
            return False
        if self.total_ai_token_limit <= 0:
            return False
        return self.ai_tokens_used_this_month >= self.total_ai_token_limit

    def is_module_enabled(self, module_name: str) -> bool:
        """
        التحقق مما إذا كان موديول معين مفعلاً في باقة الشركة الحالية.
        إذا لم تكن هناك باقة محددة، يُعتبر الموديول مفعلاً افتراضياً.
        """
        if not self.subscription_plan:
            return True
        plan = self.subscription_plan
        module_map = {
            'ai': plan.has_ai_assistant,
            'ai_assistant': plan.has_ai_assistant,
            'whatsapp': plan.has_whatsapp,
            'sms': plan.has_sms,
            'voip': plan.has_voip,
            'meta_leads': plan.has_meta_leads,
            'automation': plan.has_automation,
            'cheques': plan.has_cheques,
            'commissions': plan.has_commissions,
            'brokers': plan.has_commissions,
            'reports_advanced': plan.has_reports_advanced,
        }
        return module_map.get(module_name.lower().strip(), True)

    # ─── Celery & Automation Governance Settings ───
    # 1. Activities & Visit Reminders
    auto_activity_reminder_client_enabled = models.BooleanField(
        default=False,
        verbose_name='إرسال رسالة تذكير تلقائية للعميل بميعاد الزيارة (WhatsApp/SMS)',
        help_text='إذا تم تعطيلها، لن يتم إرسال أي رسالة للعميل وتقتصر التنبيهات على الموظف فقط أو الإرسال اليدوي'
    )
    auto_activity_reminder_agent_enabled = models.BooleanField(
        default=True,
        verbose_name='تنبيه مسؤول المبيعات داخلياً بميعاد الزيارة / الموعد القادم'
    )
    activity_reminder_minutes_before = models.PositiveIntegerField(
        default=30,
        verbose_name='وقت التذكير المسبق بالموعد (بالدقائق)',
        help_text='مثلاً 30 دقيقة قبل موعد النشاط أو الزيارة'
    )

    # 2. Installments & Payments Automations
    auto_installment_reminder_client_enabled = models.BooleanField(
        default=False,
        verbose_name='إرسال تذكير تلقائي للعميل قبل ميعاد استحقاق القسط'
    )
    installment_reminder_days_before = models.PositiveIntegerField(
        default=3,
        verbose_name='إرسال تذكير القسط قبل موعده بـ (أيام)'
    )
    auto_overdue_installment_enabled = models.BooleanField(
        default=True,
        verbose_name='تحويل الأقساط المستحقة المتأخرة إلى متأخرة (Overdue) آلياً'
    )

    # 3. Cheques Automations
    auto_cheque_maturity_alert_enabled = models.BooleanField(
        default=True,
        verbose_name='تنبيه الخزينة والمحاسبين بالشيكات المقتربة من موعد الصرف'
    )
    cheque_alert_days_before = models.PositiveIntegerField(
        default=3,
        verbose_name='تنبيه الشيكات قبل تاريخ استحقاقها بـ (أيام)'
    )

    # 4. Stale Leads Automations
    auto_stale_lead_alert_enabled = models.BooleanField(
        default=True,
        verbose_name='فحص وتنبيه العملاء الراكدين (Stale Leads) آلياً'
    )

    # 5. Client Requests Matching Engine
    auto_match_client_requests_enabled = models.BooleanField(
        default=True,
        verbose_name='مطابقة طلبات العملاء المعلقة مع الوحدات الجديدة المتاحة تلقائياً'
    )

    # 6. Notifications Cleanup
    auto_notification_cleanup_enabled = models.BooleanField(
        default=True,
        verbose_name='تنظيف وأرشفة الإشعارات المقروءة القديمة أسبوعياً'
    )
    notification_cleanup_days = models.PositiveIntegerField(
        default=60,
        verbose_name='حذف الإشعارات المقروءة الأقدم من (أيام)'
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
