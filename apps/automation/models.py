from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class AutomationRule(models.Model):
    """قاعدة أتمتة ديناميكية وسير عمل قابل للتخصيص الكامل"""

    MODULE_CHOICES = [
        ('leads', 'العملاء المحتملين (Leads)'),
        ('pipeline', 'مراحل البيع (Pipeline)'),
        ('activities', 'الأنشطة والمكالمات'),
        ('contracts', 'العقود والمبيعات'),
        ('installments', 'الأقساط والتحصيل'),
        ('finance', 'المالية والحسابات'),
        ('brokers', 'شركات البروكرز'),
    ]

    TRIGGER_TYPE_CHOICES = [
        # Instant Events
        ('lead_created', 'عند تسجيل عميل جديد (New Lead)'),
        ('lead_stage_changed', 'عند تغيير مرحلة العميل (Stage Changed)'),
        ('contract_created', 'عند تسجيل/توقيع عقد جديد (Contract Signed)'),
        ('payment_received', 'عند تحصيل دفعة أو سند قبض (Payment Received)'),
        ('call_completed', 'عند إتمام مكالمة هاتفية (Call Logged)'),
        # Relative Time Triggers
        ('installment_due_relative', 'قبل موعد استحقاق القسط بـ X أيام'),
        ('installment_overdue_relative', 'بعد تأخر سداد القسط بـ X أيام'),
        # Periodic Reports
        ('periodic_report', 'تقرير دوري (يومي / أسبوعي / شهري)'),
        # Financial Threshold
        ('financial_threshold', 'عند وصول إجمالي التحصيلات إلى عتبة معينة'),
    ]

    INTERVAL_CHOICES = [
        ('none', 'بدون تكرار دوري'),
        ('daily', 'يومياً (صباحاً)'),
        ('weekly', 'أسبوعياً (كل بداية أسبوع)'),
        ('monthly', 'شهرياً (أول كل شهر)'),
    ]

    name = models.CharField(max_length=200, verbose_name="اسم القاعدة")
    description = models.TextField(blank=True, verbose_name="وصف القاعدة")
    module = models.CharField(max_length=50, choices=MODULE_CHOICES, default='leads', verbose_name="الموديول المستهدف")
    trigger_type = models.CharField(max_length=50, choices=TRIGGER_TYPE_CHOICES, verbose_name="نوع الحدث المشغل")
    
    # Timing & Relative Offsets
    relative_days = models.IntegerField(default=0, help_text="عدد الأيام (موجب قبل الموعد أو بعد التأخر)", verbose_name="فرق الأيام")
    periodic_interval = models.CharField(max_length=20, choices=INTERVAL_CHOICES, default='none', verbose_name="التكرار الدوري")
    threshold_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True, verbose_name="قيمة العتبة المالية (ج.م)")

    # Target Filter Criteria (Dynamic JSON Conditions)
    conditions = models.JSONField(
        default=list,
        blank=True,
        help_text="شروط إضافية بتنسيق JSON (مثل: مصدر العميل = فيسبوك، أو قيمة العقد >= 5000000)",
        verbose_name="الشروط والمعايير"
    )

    # Multi-Channel Flags
    channel_email = models.BooleanField(default=True, verbose_name="تنبيه بالبريد الإلكتروني (Email)")
    channel_whatsapp = models.BooleanField(default=False, verbose_name="تنبيه عبر الواتساب (WhatsApp)")
    channel_in_app = models.BooleanField(default=True, verbose_name="إشعار داخل النظام (In-App)")
    channel_sms = models.BooleanField(default=False, verbose_name="رسالة نصية قصيرة (SMS)")

    # Dynamic Recipients
    notify_client = models.BooleanField(default=False, verbose_name="إشعار العميل صاحب المعاملة")
    notify_agent = models.BooleanField(default=False, verbose_name="إشعار البائع / الموظف المسؤول")
    notify_manager = models.BooleanField(default=False, verbose_name="إشعار مدير المبيعات")
    notify_accountant = models.BooleanField(default=False, verbose_name="إشعار المحاسب المالي")
    notify_admins = models.BooleanField(default=False, verbose_name="إشعار جميع مسؤولي النظام")
    specific_users = models.ManyToManyField(User, blank=True, related_name='assigned_automation_rules', verbose_name="مستخدمين محددين بالاسم")
    
    # Custom Extra Recipients
    custom_emails = models.CharField(max_length=500, blank=True, help_text="إيميلات إضافية مفصولة بفواصل (,)", verbose_name="إيميلات مخصصة")
    custom_phones = models.CharField(max_length=500, blank=True, help_text="أرقام هواتف إضافية مفصولة بفواصل (,)", verbose_name="أرقام هواتف مخصصة")

    # Dynamic Notification Template Content
    email_subject = models.CharField(max_length=255, blank=True, default="تنبيه من عقار CRM", verbose_name="عنوان البريد الإلكتروني")
    message_template = models.TextField(
        verbose_name="قالب نص الرسالة",
        help_text="يمكنك استخدام المتغيرات مثل: {{ client_name }}, {{ client_phone }}, {{ contract_amount }}, {{ due_date }}, {{ agent_name }}..."
    )

    # Status and Metrics
    is_active = models.BooleanField(default=True, verbose_name="مفعلة")
    execution_count = models.PositiveIntegerField(default=0, verbose_name="مرات التنفيذ")
    last_run_at = models.DateTimeField(null=True, blank=True, verbose_name="آخر تشغيل")
    
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_automation_rules', verbose_name="تم الإنشاء بواسطة")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإنشاء")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="آخر تعديل")

    class Meta:
        verbose_name = "قاعدة أتمتة"
        verbose_name_plural = "قواعد الأتمتة وسير العمل"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.get_trigger_type_display()})"

    @property
    def channels_list(self):
        """Returns list of active channel names."""
        channels = []
        if self.channel_email:
            channels.append("إيميل")
        if self.channel_whatsapp:
            channels.append("واتساب")
        if self.channel_in_app:
            channels.append("إشعار نظام")
        if self.channel_sms:
            channels.append("SMS")
        return channels


class AutomationTemplate(models.Model):
    """قالب أتمتة جاهز للاستخدام ومصنف في مكتبة القوالب"""

    CATEGORY_CHOICES = [
        ('leads', 'العملاء والليدز (Leads & CRM)'),
        ('sales', 'المبيعات والمعاينات (Sales & Follow-ups)'),
        ('accounting', 'المحاسبة والإدارة المالية (Accounting)'),
        ('contracts', 'العقود والتوثيق (Contracts & Closings)'),
        ('installments', 'الأقساط والتحصيل (Installments & Collections)'),
        ('finance', 'التقارير التنفيذية والمالية (Executive Reports)'),
        ('customer_service', 'خدمة العملاء وما بعد البيع (Customer Care)'),
        ('vip', 'المستثمرون وكبار العملاء (VIP & Investors)'),
        ('brokers', 'شركات البروكرز والتسويق (Brokers & Marketing)'),
        ('general', 'عام وفريق العمل (General & Team)'),
    ]

    name = models.CharField(max_length=200, verbose_name="اسم القالب")
    description = models.TextField(verbose_name="وصف القالب وسيناريو الاستخدام")
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='leads', verbose_name="التصنيف")
    
    # Visual Styling
    icon = models.CharField(max_length=50, default='bi-magic', verbose_name="الأيقونة (Bootstrap Icon)")
    badge_color = models.CharField(max_length=30, default='primary', verbose_name="لون الشارة")

    # Workflow Definition
    module = models.CharField(max_length=50, choices=AutomationRule.MODULE_CHOICES, default='leads', verbose_name="الموديول المستهدف")
    trigger_type = models.CharField(max_length=50, choices=AutomationRule.TRIGGER_TYPE_CHOICES, verbose_name="نوع الحدث المشغل")
    relative_days = models.IntegerField(default=0, verbose_name="فرق الأيام")
    periodic_interval = models.CharField(max_length=20, choices=AutomationRule.INTERVAL_CHOICES, default='none', verbose_name="التكرار الدوري")
    threshold_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True, verbose_name="قيمة العتبة المالية (ج.م)")

    # Channels
    channel_email = models.BooleanField(default=True, verbose_name="إيميل")
    channel_whatsapp = models.BooleanField(default=False, verbose_name="واتساب")
    channel_in_app = models.BooleanField(default=True, verbose_name="إشعار نظام")
    channel_sms = models.BooleanField(default=False, verbose_name="SMS")

    # Recipients
    notify_client = models.BooleanField(default=False, verbose_name="العميل")
    notify_agent = models.BooleanField(default=False, verbose_name="البائع")
    notify_manager = models.BooleanField(default=False, verbose_name="مدير المبيعات")
    notify_accountant = models.BooleanField(default=False, verbose_name="المحاسب المالي")
    notify_admins = models.BooleanField(default=False, verbose_name="مسؤولو النظام")
    specific_users = models.ManyToManyField(User, blank=True, related_name='assigned_automation_templates', verbose_name="مستخدمين محددين")
    custom_emails = models.CharField(max_length=500, blank=True, verbose_name="إيميلات إضافية")
    custom_phones = models.CharField(max_length=500, blank=True, verbose_name="أرقام إضافية")

    # Message Template Content
    email_subject = models.CharField(max_length=255, blank=True, default="تنبيه من عقار CRM", verbose_name="عنوان البريد")
    message_template = models.TextField(verbose_name="نص القالب")

    # Favorites & Social
    favorited_by = models.ManyToManyField(User, blank=True, related_name='favorite_automation_templates', verbose_name="المفضلة لدى")
    usage_count = models.PositiveIntegerField(default=0, verbose_name="مرات الاستخدام")
    is_system = models.BooleanField(default=True, verbose_name="قالب نظام رسمي")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "قالب أتمتة"
        verbose_name_plural = "مكتبة قوالب الأتمتة"
        ordering = ['category', '-usage_count', 'name']

    def __str__(self):
        return f"[{self.get_category_display()}] {self.name}"

    @property
    def channels_list(self):
        channels = []
        if self.channel_email:
            channels.append("إيميل")
        if self.channel_whatsapp:
            channels.append("واتساب")
        if self.channel_in_app:
            channels.append("إشعار نظام")
        if self.channel_sms:
            channels.append("SMS")
        return channels


class AutomationLog(models.Model):
    """سجل تاريخ تنفيذ قواعد الأتمتة مع تتبع النتائج والحالات"""

    STATUS_CHOICES = [
        ('success', 'ناجح بالكامل'),
        ('partial', 'ناجح جزئياً'),
        ('failed', 'فشل الإرسال'),
        ('skipped', 'تم التخطي'),
    ]

    rule = models.ForeignKey(AutomationRule, on_delete=models.CASCADE, related_name='logs', verbose_name="قاعدة الأتمتة")
    trigger_event = models.CharField(max_length=100, verbose_name="الحدث المشغل")
    target_object_id = models.CharField(max_length=100, blank=True, verbose_name="معرف السجل")
    target_object_repr = models.CharField(max_length=255, blank=True, verbose_name="وصف السجل المستهدف")
    channels_used = models.CharField(max_length=100, verbose_name="القنوات المستخدمة")
    recipients_summary = models.TextField(verbose_name="المستلمون")
    rendered_message = models.TextField(blank=True, verbose_name="الرسالة المرسلة")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='success', verbose_name="حالة التنفيذ")
    details = models.TextField(blank=True, verbose_name="تفاصيل الاستجابة أو الخطأ")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ ووقت التنفيذ")

    class Meta:
        verbose_name = "سجل الأتمتة"
        verbose_name_plural = "سجلات الأتمتة والتنفيذ"
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.get_status_display()}] {self.rule.name} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"
