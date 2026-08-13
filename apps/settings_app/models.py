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
    auto_distribute_leads = models.BooleanField(default=True, verbose_name='توزيع العملاء تلقائياً')

    class Meta:
        verbose_name = 'إعدادات النظام'
        verbose_name_plural = 'إعدادات النظام'

    def __str__(self):
        return self.company_name

    def save(self, *args, **kwargs):
        # Ensure only one settings record
        self.pk = 1
        super().save(*args, **kwargs)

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
