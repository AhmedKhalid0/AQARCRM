"""Leads App - Stub for Phase 2"""
from django.db import models
from django.contrib.auth.models import User


class LeadSource(models.Model):
    """مصدر العميل - ديناميكي"""
    name = models.CharField(max_length=100, unique=True)
    name_ar = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مصدر عميل'
        verbose_name_plural = 'مصادر العملاء'
        ordering = ['name_ar']

    def __str__(self):
        return self.name_ar


class Lead(models.Model):
    """عميل محتمل"""
    full_name = models.CharField(max_length=200, verbose_name='الاسم الكامل')
    phone = models.CharField(max_length=20, verbose_name='الهاتف')
    phone_alt = models.CharField(max_length=20, blank=True, verbose_name='هاتف بديل')
    email = models.EmailField(blank=True, verbose_name='البريد الإلكتروني')
    national_id = models.CharField(max_length=30, blank=True, verbose_name='رقم الهوية')
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='assigned_leads', verbose_name='البائع المسؤول')
    current_stage = models.ForeignKey('pipeline.Stage', on_delete=models.PROTECT,
                                     verbose_name='المرحلة الحالية')
    source = models.ForeignKey(LeadSource, on_delete=models.SET_NULL, null=True, blank=True,
                               verbose_name='المصدر')
    budget_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                    verbose_name='الحد الأدنى للميزانية')
    budget_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                    verbose_name='الحد الأقصى للميزانية')
    preferred_project = models.ForeignKey('projects.Project', null=True, blank=True,
                                         on_delete=models.SET_NULL, verbose_name='المشروع المفضل')
    preferred_unit_type = models.ForeignKey('projects.UnitType', null=True, blank=True,
                                           on_delete=models.SET_NULL, verbose_name='نوع الوحدة المفضل')
    preferred_area_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                            verbose_name='أقل مساحة')
    preferred_area_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                            verbose_name='أكبر مساحة')
    preferred_bedrooms = models.PositiveIntegerField(null=True, blank=True, verbose_name='غرف النوم المفضلة')
    preferred_location = models.CharField(max_length=200, blank=True, verbose_name='الموقع المفضل')
    monthly_income = models.DecimalField(max_digits=12, decimal_places=0, null=True, blank=True,
                                         verbose_name='الدخل الشهري')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    loss_reason = models.TextField(blank=True, verbose_name='سبب الخسارة')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                   related_name='created_leads', verbose_name='أضيف بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'عميل'
        verbose_name_plural = 'العملاء'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['assigned_to', 'current_stage'], name='idx_lead_assigned_stage'),
            models.Index(fields=['phone'], name='idx_lead_phone'),
            models.Index(fields=['-created_at'], name='idx_lead_created'),
        ]

    def __str__(self):
        return self.full_name

class LeadDocument(models.Model):
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name='documents')
    title = models.CharField(max_length=200, verbose_name='اسم المستند')
    file = models.FileField(upload_to='lead_documents/%Y/%m/', verbose_name='الملف')
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'مستند العميل'
        verbose_name_plural = 'مستندات العملاء'
        ordering = ['-uploaded_at']
        
    def __str__(self):
        return self.title
