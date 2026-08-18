from django.db import models
from django.utils.translation import gettext_lazy as _


class MetaLeadGenConfig(models.Model):
    """إعدادات ربط استمارات إعلانات فيسبوك وإنستجرام (Meta Lead Ads)"""
    page_id = models.CharField(max_length=100, blank=True, verbose_name='معرف صفحة فيسبوك (Page ID)')
    page_name = models.CharField(max_length=200, blank=True, verbose_name='اسم الصفحة')
    page_access_token = models.TextField(blank=True, verbose_name='رمز وصول الصفحة الدائم (Page Access Token)')
    verify_token = models.CharField(max_length=255, default='aqar_crm_meta_leadgen_secret_2026',
                                    verbose_name='رمز التحقق للـ Webhook (Verify Token)')
    app_id = models.CharField(max_length=100, blank=True, verbose_name='معرف تطبيق فيسبوك (App ID)')
    app_secret = models.CharField(max_length=255, blank=True, verbose_name='المفتاح السري للتطبيق (App Secret)')
    is_active = models.BooleanField(default=False, verbose_name='تفعيل الاستقبال اللحظي للاستمارات')
    auto_distribute = models.BooleanField(default=True, verbose_name='توزيع العملاء آلياً على البائعين فور الاستلام')
    default_lead_source = models.ForeignKey(
        'leads.LeadSource',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='المصدر الافتراضي لليدز فيسبوك'
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'إعدادات ربط إعلانات فيسبوك'
        verbose_name_plural = 'إعدادات ربط إعلانات فيسبوك'

    def __str__(self):
        return f"إعدادات إعلانات فيسبوك ({self.page_name or self.page_id or 'غير مهيأة'})"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj


class MetaLeadFormMapping(models.Model):
    """ربط استمارة فيسبوك بمشروع عقاري ونوع وحدة في الـ CRM"""
    form_id = models.CharField(max_length=100, unique=True, db_index=True, verbose_name='معرف الاستمارة (Form ID)')
    form_name = models.CharField(max_length=200, verbose_name='اسم الاستمارة في فيسبوك')
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='meta_form_mappings',
        verbose_name='المشروع العقاري المرتبط'
    )
    default_unit_type = models.ForeignKey(
        'projects.UnitType',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='meta_form_mappings',
        verbose_name='نوع الوحدة الافتراضي'
    )
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    notes = models.CharField(max_length=255, blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'ربط استمارة فيسبوك بمشروع'
        verbose_name_plural = 'ربط استمارات فيسبوك بالمشاريع'
        ordering = ['-created_at']

    def __str__(self):
        proj_name = self.project.name if self.project else "غير محدد"
        return f"{self.form_name} ({self.form_id}) ➔ {proj_name}"


class MetaLeadGenLog(models.Model):
    """سجل تدقيق لكافة الليدات الواردة من استمارات فيسبوك وإنستجرام"""
    STATUS_CHOICES = [
        ('processed', 'تم بنجاح وإنشاء عميل'),
        ('duplicate', 'عميل مسجل مسبقاً (تم تحديث السجل)'),
        ('error', 'خطأ في جلب البيانات أو المعالجة'),
        ('pending', 'قيد المعالجة'),
    ]

    leadgen_id = models.CharField(max_length=100, unique=True, db_index=True, verbose_name='معرف الليد (Lead ID)')
    form_id = models.CharField(max_length=100, db_index=True, verbose_name='معرف الاستمارة')
    form_name = models.CharField(max_length=200, blank=True, verbose_name='اسم الاستمارة')
    page_id = models.CharField(max_length=100, blank=True, verbose_name='معرف الصفحة')
    ad_id = models.CharField(max_length=100, blank=True, verbose_name='معرف الإعلان')
    ad_name = models.CharField(max_length=200, blank=True, verbose_name='اسم الإعلان')
    campaign_id = models.CharField(max_length=100, blank=True, verbose_name='معرف الحملة')
    campaign_name = models.CharField(max_length=200, blank=True, verbose_name='اسم الحملة الإعلانية')
    
    full_name = models.CharField(max_length=200, blank=True, verbose_name='الاسم الكامل')
    phone = models.CharField(max_length=30, blank=True, verbose_name='رقم الهاتف')
    email = models.CharField(max_length=200, blank=True, verbose_name='البريد الإلكتروني')
    
    lead = models.ForeignKey(
        'leads.Lead',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='meta_leadgen_logs',
        verbose_name='العميل المنشأ في الـ CRM'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='حالة المعالجة')
    raw_data = models.JSONField(default=dict, blank=True, verbose_name='البيانات الأصلية من فيسبوك')
    error_message = models.TextField(blank=True, verbose_name='رسالة الخطأ إن وجدت')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ ووقت الاستلام')

    class Meta:
        verbose_name = 'سجل ليد استمارة فيسبوك'
        verbose_name_plural = 'سجل ليدات استمارات فيسبوك'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.full_name or self.phone or self.leadgen_id} [{self.get_status_display()}]"
