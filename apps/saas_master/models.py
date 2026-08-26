"""
AQAR CRM - SaaS Master Multi-Tenant Models
Central directory of all client companies, subscriptions, AI usage, and backups.
"""
from django.db import models
from django.utils import timezone
from apps.settings_app.models import SubscriptionPlan


class Tenant(models.Model):
    """Represents a client company (tenant) using AQAR CRM."""
    STATUS_CHOICES = (
        ('active', 'نشط (Active)'),
        ('trial', 'فترة تجريبية (Trial)'),
        ('suspended', 'معلق / متأخر في السداد (Suspended)'),
        ('expired', 'منتهي الصلاحية (Expired)'),
        ('pending', 'قيد التهيئة (Pending)'),
    )

    name_ar = models.CharField(max_length=255, verbose_name="اسم الشركة بالعربية")
    name_en = models.CharField(max_length=255, blank=True, verbose_name="اسم الشركة بالإنجليزية")
    slug = models.SlugField(max_length=100, unique=True, verbose_name="كود / معرف الشركة الفريد")
    
    primary_domain = models.CharField(max_length=255, unique=True, verbose_name="الدومين الرئيسي (Subdomain)")
    custom_domain = models.CharField(max_length=255, blank=True, null=True, unique=True, verbose_name="الدومين الخاص (Custom Domain)")
    
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name="tenants", verbose_name="باقة الاشتراك")
    plan_code = models.CharField(max_length=50, default='pro', verbose_name="كود الباقة")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name="حالة الاشتراك")
    
    db_name = models.CharField(max_length=120, verbose_name="اسم قاعدة البيانات المعزولة")
    admin_email = models.EmailField(verbose_name="البريد الإلكتروني لمدير الشركة")
    contact_person = models.CharField(max_length=150, blank=True, verbose_name="مسؤول التواصل")
    contact_phone = models.CharField(max_length=50, blank=True, verbose_name="رقم هاتف التواصل")
    
    # AI Token Quota & Consumption
    ai_monthly_token_quota = models.BigIntegerField(default=2000000, verbose_name="كوتا التوكنز الشهرية")
    ai_tokens_used_this_month = models.BigIntegerField(default=0, verbose_name="التوكنز المستهلكة هذا الشهر")
    ai_extra_tokens_balance = models.BigIntegerField(default=0, verbose_name="رصيد التوكنز الإضافي المشحون")
    custom_gemini_api_key = models.CharField(max_length=255, blank=True, verbose_name="مفتاح API الخاص بالشركة (BYOK)")
    
    start_date = models.DateField(default=timezone.now, verbose_name="تاريخ بدء الاشتراك")
    end_date = models.DateField(null=True, blank=True, verbose_name="تاريخ انتهاء الاشتراك")
    
    notes = models.TextField(blank=True, verbose_name="ملاحظات وسجل العميل")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإنشاء")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="تاريخ آخر تحديث")

    class Meta:
        verbose_name = "شركة عميلة (Tenant)"
        verbose_name_plural = "الشركات العميلة (Tenants)"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name_ar} ({self.slug})"

    @property
    def is_active(self):
        return self.status in ['active', 'trial']

    @property
    def total_ai_token_limit(self):
        return self.ai_monthly_token_quota + self.ai_extra_tokens_balance

    @property
    def ai_tokens_remaining(self):
        return max(0, self.total_ai_token_limit - self.ai_tokens_used_this_month)

    @property
    def ai_usage_percent(self):
        total = self.total_ai_token_limit
        if total <= 0:
            return 0
        return min(100, round((self.ai_tokens_used_this_month / total) * 100, 1))

    @property
    def status_color(self):
        mapping = {
            'active': 'success',
            'trial': 'primary',
            'suspended': 'danger',
            'expired': 'secondary',
            'pending': 'warning',
        }
        return mapping.get(self.status, 'secondary')


class TenantBackup(models.Model):
    """Records database backups created for tenants."""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="backups", verbose_name="الشركة")
    filename = models.CharField(max_length=255, verbose_name="اسم ملف النسخة")
    filepath = models.CharField(max_length=500, blank=True, verbose_name="مسار الملف")
    file_size_mb = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="حجم الملف (MB)")
    backup_type = models.CharField(max_length=20, default='manual', choices=[('manual', 'يدوي'), ('automated', 'تلقائي')], verbose_name="نوع النسخ")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ النسخ")

    class Meta:
        verbose_name = "نسخة احتياطية لشركة"
        verbose_name_plural = "النسخ الاحتياطية للشركات"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.tenant.name_ar} - {self.filename}"
