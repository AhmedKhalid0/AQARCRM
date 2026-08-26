"""
Accounts Forms - User and Role Management
"""
import json
from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import AuthenticationForm
from .models import Role, UserProfile
from .permissions import MODULES_REGISTRY, ROLE_PRESETS


class LoginForm(AuthenticationForm):
    """Custom login form with Bootstrap styling."""
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': 'اسم المستخدم',
            'autofocus': True,
        }),
        label='اسم المستخدم'
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': 'كلمة المرور',
        }),
        label='كلمة المرور'
    )


class UserCreateForm(forms.ModelForm):
    """Form for creating new users with full profile fields."""
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '••••••••'}),
        label='كلمة المرور',
        min_length=8,
    )
    password_confirm = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '••••••••'}),
        label='تأكيد كلمة المرور',
    )
    role = forms.ModelChoiceField(
        queryset=Role.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='الدور الوظيفي والصلاحيات',
    )
    phone = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': '01xxxxxxxxx'}),
        label='رقم الهاتف',
    )
    manager = forms.ModelChoiceField(
        queryset=UserProfile.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='المدير المباشر',
    )

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'e.g. ahmed_khalid'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'الاسم الأول'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم العائلة'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'user@domain.com'}),
        }
        labels = {
            'username': 'اسم المستخدم (لتسجيل الدخول)',
            'first_name': 'الاسم الأول',
            'last_name': 'اسم العائلة',
            'email': 'البريد الإلكتروني',
        }

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        password_confirm = cleaned_data.get('password_confirm')
        if password and password_confirm and password != password_confirm:
            raise forms.ValidationError('كلمتا المرور غير متطابقتين.')
        return cleaned_data


class UserUpdateForm(forms.ModelForm):
    """Form for updating existing users."""
    role = forms.ModelChoiceField(
        queryset=Role.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='الدور الوظيفي والصلاحيات',
    )
    phone = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': '01xxxxxxxxx'}),
        label='رقم الهاتف',
    )
    manager = forms.ModelChoiceField(
        queryset=UserProfile.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='المدير المباشر',
    )
    is_active = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        label='حساب نشط (يمكنه الدخول للنظام)',
    )

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'الاسم الأول'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم العائلة'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'user@domain.com'}),
        }
        labels = {
            'first_name': 'الاسم الأول',
            'last_name': 'اسم العائلة',
            'email': 'البريد الإلكتروني',
        }


class RoleForm(forms.ModelForm):
    """Form for managing custom roles and dynamic permissions."""
    class Meta:
        model = Role
        fields = ['name', 'name_ar', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'e.g. sales_agent_cairo'}),
            'name_ar': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: مسؤول مبيعات أول'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'name': 'الرمز التعريفي للدور (English Slug)',
            'name_ar': 'المسمى الوظيفي بالعربية',
            'is_active': 'دور نشط ومتاح للتعيين',
        }


# ─── Self Profile & Password Forms (ACC-01 & ACC-02) ──────────────────────────

class UserProfileSelfUpdateForm(forms.ModelForm):
    """نموذج تعديل المستخدم لبياناته الشخصية ذاتياً (ACC-01)"""
    phone = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': '01xxxxxxxxx'}),
        label='رقم الهاتف الشخصي',
    )
    avatar = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        label='الصورة الشخصية',
    )

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'الاسم الأول'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم العائلة'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'user@domain.com'}),
        }
        labels = {
            'first_name': 'الاسم الأول',
            'last_name': 'اسم العائلة',
            'email': 'البريد الإلكتروني',
        }

    def __init__(self, *args, **kwargs):
        self.profile = kwargs.pop('profile', None)
        super().__init__(*args, **kwargs)
        if self.profile:
            self.fields['phone'].initial = self.profile.phone

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip()
        if email:
            qs = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError('هذا البريد الإلكتروني مسجل بالفعل لمستخدم آخر.')
        return email

    def save(self, commit=True):
        user = super().save(commit=commit)
        if self.profile:
            self.profile.phone = self.cleaned_data.get('phone', '')
            avatar_file = self.cleaned_data.get('avatar')
            if avatar_file:
                self.profile.avatar = avatar_file
            if commit:
                self.profile.save()
        return user


from django.contrib.auth.password_validation import validate_password

class UserPasswordChangeCustomForm(forms.Form):
    """نموذج تغيير كلمة المرور ذاتياً بأمان (ACC-02)"""
    old_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'أدخل كلمة المرور الحالية'}),
        label='كلمة المرور الحالية',
    )
    new_password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'كلمة المرور الجديدة (8 خانات على الأقل)'}),
        label='كلمة المرور الجديدة',
    )
    new_password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'أعد إدخال كلمة المرور الجديدة'}),
        label='تأكيد كلمة المرور الجديدة',
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_old_password(self):
        old_password = self.cleaned_data.get('old_password')
        if not self.user.check_password(old_password):
            raise forms.ValidationError('كلمة المرور الحالية غير صحيحة.')
        return old_password

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get('new_password1')
        p2 = cleaned_data.get('new_password2')
        if p1 and p2:
            if p1 != p2:
                self.add_error('new_password2', 'كلمتا المرور غير متطابقتين.')
            else:
                try:
                    validate_password(p1, self.user)
                except forms.ValidationError as error:
                    self.add_error('new_password1', error)
        return cleaned_data

    def save(self, commit=True):
        password = self.cleaned_data['new_password1']
        self.user.set_password(password)
        if commit:
            self.user.save()
        return self.user

