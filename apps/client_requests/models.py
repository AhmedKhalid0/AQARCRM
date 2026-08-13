"""Client Requests Models — Dynamic request tracking."""
from django.db import models


class RequestStatus(models.Model):
    """حالة طلب العميل — ديناميكية"""
    name = models.CharField(max_length=100, unique=True, verbose_name='Name')
    name_ar = models.CharField(max_length=100, verbose_name='الاسم بالعربية')
    color = models.CharField(max_length=7, default='#6c757d', verbose_name='اللون')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'حالة طلب'
        verbose_name_plural = 'حالات الطلبات'
        ordering = ['order']

    def __str__(self):
        return self.name_ar


class ClientRequest(models.Model):
    """طلب عميل غير متوفر"""
    lead = models.ForeignKey('leads.Lead', on_delete=models.CASCADE, related_name='requests')
    description = models.TextField(verbose_name='وصف الطلب')
    preferred_unit_type = models.ForeignKey('projects.UnitType', on_delete=models.SET_NULL,
                                            null=True, blank=True, verbose_name='نوع الوحدة')
    budget_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                     verbose_name='الميزانية من')
    budget_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                     verbose_name='الميزانية إلى')
    preferred_area_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                             verbose_name='المساحة من')
    preferred_area_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                             verbose_name='المساحة إلى')
    preferred_location = models.CharField(max_length=200, blank=True, verbose_name='الموقع المفضل')
    preferred_bedrooms = models.PositiveIntegerField(null=True, blank=True, verbose_name='غرف النوم')
    status = models.ForeignKey(RequestStatus, on_delete=models.PROTECT, verbose_name='الحالة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'طلب عميل'
        verbose_name_plural = 'طلبات العملاء'
        ordering = ['-created_at']

    def __str__(self):
        return f'طلب {self.lead.full_name} - {self.status.name_ar}'
