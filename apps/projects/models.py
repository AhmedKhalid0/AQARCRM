"""
Projects App - Project and Unit management.
"""
from django.db import models
from django.contrib.auth.models import User


class UnitType(models.Model):
    """نوع الوحدة - ديناميكي"""
    name = models.CharField(max_length=100, unique=True, verbose_name='Name')
    name_ar = models.CharField(max_length=100, verbose_name='الاسم بالعربية')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'نوع وحدة'
        verbose_name_plural = 'أنواع الوحدات'
        ordering = ['name_ar']

    def __str__(self):
        return self.name_ar


class UnitStatus(models.Model):
    """حالة الوحدة - ديناميكية"""
    name = models.CharField(max_length=100, unique=True, verbose_name='Name')
    name_ar = models.CharField(max_length=100, verbose_name='الاسم بالعربية')
    color = models.CharField(max_length=7, default='#6c757d', verbose_name='اللون')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'حالة وحدة'
        verbose_name_plural = 'حالات الوحدات'
        ordering = ['order']

    def __str__(self):
        return self.name_ar


class Project(models.Model):
    """مشروع عقاري"""
    name = models.CharField(max_length=200, verbose_name='اسم المشروع')
    location = models.CharField(max_length=300, verbose_name='الموقع')
    description = models.TextField(blank=True, verbose_name='الوصف')
    developer = models.CharField(max_length=200, blank=True,
                                 verbose_name='المطور العقاري',
                                 help_text='اسم شركة التطوير')
    is_own_project = models.BooleanField(default=True,
                                         verbose_name='مشروع الشركة',
                                         help_text='مشروعنا أم مشروع مطور خارجي')
    logo = models.ImageField(upload_to='projects/logos/', blank=True, null=True,
                             verbose_name='الشعار')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                   related_name='created_projects',
                                   verbose_name='أضيف بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'مشروع'
        verbose_name_plural = 'المشاريع'
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    @property
    def total_units(self):
        return self.units.filter(is_active=True).count()

    @property
    def available_units(self):
        return self.units.filter(
            is_active=True,
            status__name='Available'
        ).count()

    @property
    def sold_units(self):
        return self.units.filter(
            is_active=True,
            status__name='Sold'
        ).count()


class ProjectImage(models.Model):
    """صور المشروع"""
    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                related_name='images', verbose_name='المشروع')
    image = models.ImageField(upload_to='projects/images/', verbose_name='الصورة')
    caption = models.CharField(max_length=200, blank=True, verbose_name='التعليق')
    is_primary = models.BooleanField(default=False, verbose_name='صورة رئيسية')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')

    class Meta:
        verbose_name = 'صورة مشروع'
        verbose_name_plural = 'صور المشاريع'
        ordering = ['order']

    def __str__(self):
        return f'{self.project.name} - {self.caption or "صورة"}'


class Unit(models.Model):
    """وحدة عقارية"""
    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                related_name='units', verbose_name='المشروع')
    unit_number = models.CharField(max_length=50, verbose_name='رقم الوحدة')
    unit_type = models.ForeignKey(UnitType, on_delete=models.PROTECT,
                                  related_name='units', verbose_name='نوع الوحدة')
    status = models.ForeignKey(UnitStatus, on_delete=models.PROTECT,
                               related_name='units', verbose_name='الحالة')
    area = models.DecimalField(max_digits=10, decimal_places=2,
                               verbose_name='المساحة (م²)')
    price = models.DecimalField(max_digits=12, decimal_places=2,
                                verbose_name='السعر')
    bedrooms = models.PositiveIntegerField(default=0, verbose_name='غرف النوم')
    bathrooms = models.PositiveIntegerField(default=0, verbose_name='الحمامات')
    floor = models.CharField(max_length=20, blank=True, verbose_name='الطابق')
    view = models.CharField(max_length=100, blank=True, verbose_name='الإطلالة')
    description = models.TextField(blank=True, verbose_name='الوصف')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'وحدة'
        verbose_name_plural = 'الوحدات'
        unique_together = [('project', 'unit_number')]
        ordering = ['unit_number']
        indexes = [
            models.Index(fields=['project', 'status'], name='idx_unit_project_status'),
            models.Index(fields=['price'], name='idx_unit_price'),
            models.Index(fields=['unit_type', 'status'], name='idx_unit_type_status'),
        ]

    def __str__(self):
        return f'{self.project.name} - {self.unit_number}'
