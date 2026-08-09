"""
Accounts App - User management, roles, and authentication.
"""
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class Role(models.Model):
    """أدوار المستخدمين - ديناميكية من الداشبورد"""
    name = models.CharField(max_length=50, unique=True, verbose_name='Role Name')
    name_ar = models.CharField(max_length=50, verbose_name='الاسم بالعربية')
    permissions = models.JSONField(default=dict, blank=True, verbose_name='Permissions')
    is_active = models.BooleanField(default=True, verbose_name='Active')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'دور'
        verbose_name_plural = 'الأدوار'
        ordering = ['name']

    def __str__(self):
        return self.name_ar

    @property
    def has_full_access(self):
        return self.permissions.get('full_access', False)


class UserProfile(models.Model):
    """ملف المستخدم الشخصي"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name='users',
                             verbose_name='الدور')
    phone = models.CharField(max_length=20, blank=True, verbose_name='الهاتف')
    avatar = models.ImageField(upload_to='profiles/', blank=True, null=True,
                               verbose_name='الصورة الشخصية')
    manager = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL,
                                related_name='team_members', verbose_name='المدير')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'ملف مستخدم'
        verbose_name_plural = 'ملفات المستخدمين'

    def __str__(self):
        return f'{self.user.get_full_name()} ({self.role.name_ar})'

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username

    @property
    def is_admin(self):
        return self.role.name == 'admin' or self.role.has_full_access

    @property
    def is_manager(self):
        return self.role.name in ('admin', 'sales_manager')

    @property
    def is_sales(self):
        return self.role.name == 'sales_agent'
