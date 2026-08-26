"""
Accounts App - User management, roles, and authentication.
"""
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class Role(models.Model):
    """أدوار ومسميات المستخدمين - مصفوفة صلاحيات ديناميكية"""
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
        return self.name == 'admin' or self.permissions.get('full_access', False)

    def has_module_access(self, module_id):
        """التحقق من إمكانية الوصول إلى موديول معين"""
        if self.has_full_access:
            return True
        modules_cfg = self.permissions.get('modules', {})
        if module_id in modules_cfg:
            return bool(modules_cfg[module_id].get('enabled', False))
        # Intelligent fallback for preset role names
        from apps.accounts.permissions import ROLE_PRESETS
        preset = ROLE_PRESETS.get(self.name)
        if preset:
            return preset['permissions']['modules'].get(module_id, {}).get('enabled', False)
        return False

    def has_perm(self, module_id, action_id='view'):
        """التحقق من صلاحية فرعية محددة داخل الموديول"""
        if self.has_full_access:
            return True
        modules_cfg = self.permissions.get('modules', {})
        if module_id in modules_cfg:
            mod_data = modules_cfg[module_id]
            if not mod_data.get('enabled', False):
                return False
            return bool(mod_data.get(action_id, False))
        # Intelligent fallback for preset role names
        from apps.accounts.permissions import ROLE_PRESETS
        preset = ROLE_PRESETS.get(self.name)
        if preset:
            mod_data = preset['permissions']['modules'].get(module_id, {})
            if not mod_data.get('enabled', False):
                return False
            return bool(mod_data.get(action_id, False))
        return False

    def get_scope(self, module_id):
        """جلب نطاق البيانات: 'all' (كل بيانات الشركة) أو 'assigned_only' (ما يخصه فقط)"""
        if self.has_full_access:
            return 'all'
        modules_cfg = self.permissions.get('modules', {})
        if module_id in modules_cfg and 'scope' in modules_cfg[module_id]:
            return modules_cfg[module_id]['scope']
        # Fallback preset
        from apps.accounts.permissions import ROLE_PRESETS
        preset = ROLE_PRESETS.get(self.name)
        if preset:
            return preset['permissions']['modules'].get(module_id, {}).get('scope', 'assigned_only')
        return 'assigned_only'

    def get_enabled_modules(self):
        """إرجاع قائمة بمعرفات الموديولات المتاحة لهذا الدور"""
        from apps.accounts.permissions import MODULES_REGISTRY
        return [m['id'] for m in MODULES_REGISTRY if self.has_module_access(m['id'])]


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
        return self.role.name == 'admin' or self.role.has_full_access or self.role.has_perm('settings', 'manage_users')

    @property
    def is_manager(self):
        return self.is_admin or self.role.name == 'sales_manager' or self.role.get_scope('leads') == 'all'

    @property
    def is_sales(self):
        return self.role.name == 'sales_agent' or (self.can_access_module('leads') and self.get_scope('leads') == 'assigned_only')

    @property
    def is_accountant(self):
        return self.role.name == 'accountant' or (self.can_access_module('finance') and not self.can_access_module('leads'))

    def can_access_module(self, module_id):
        if not self.is_active or not self.role.is_active:
            return False
        return self.role.has_module_access(module_id)

    def has_perm(self, module_id, action_id='view'):
        if not self.is_active or not self.role.is_active:
            return False
        return self.role.has_perm(module_id, action_id)

    def get_scope(self, module_id):
        if not self.is_active or not self.role.is_active:
            return 'assigned_only'
        return self.role.get_scope(module_id)
