import secrets
from decimal import Decimal
from django import forms
from django.contrib.auth.models import User
from .models import (
    BrokerCompany, BrokerEmployee, BrokerCommission, BrokerUnitHold,
    BROKER_COMPANY_POLICY_CHOICES, BROKER_EMPLOYEE_ROLE_CHOICES
)
from apps.projects.models import Project, UnitType

FC = {'class': 'form-control rounded-3'}
FCS = {'class': 'form-select rounded-3'}
CHK = {'class': 'form-check-input'}


class BrokerCompanyForm(forms.ModelForm):
    portal_username = forms.CharField(
        max_length=150,
        required=False,
        label='اسم المستخدم لدخول البوابة (Username)',
        widget=forms.TextInput(attrs={**FC, 'placeholder': 'مثال: smart_broker_admin', 'autocomplete': 'off'})
    )
    portal_password = forms.CharField(
        max_length=128,
        required=False,
        label='كلمة المرور للدخول للبوابة (Password)',
        widget=forms.PasswordInput(attrs={**FC, 'placeholder': 'اتركه فارغاً للإبقاء على كلمة المرور الحالية', 'autocomplete': 'new-password'})
    )
    commission_policy = forms.ChoiceField(
        choices=BROKER_COMPANY_POLICY_CHOICES,
        initial='system_default',
        required=False,
        widget=forms.Select(attrs=FCS),
        label='سياسة استحقاق العمولة'
    )
    allowed_projects = forms.ModelMultipleChoiceField(
        queryset=Project.objects.filter(is_active=True).order_by('name'),
        required=False,
        widget=forms.SelectMultiple(attrs={**FC, 'size': '4'}),
        label='المشاريع المصرح بها (اترك فارغاً لإتاحة كافة المشاريع)'
    )

    class Meta:
        model = BrokerCompany
        fields = [
            'name', 'contact_person', 'phone', 'whatsapp', 'email',
            'commercial_registration', 'default_commission_rate',
            'default_company_commission_rate', 'default_employee_commission_rate',
            'commission_policy', 'allowed_projects', 'can_hold_units',
            'default_hold_duration_hours', 'max_active_holds_per_agent',
            'is_active', 'notes'
        ]
        widgets = {
            'name': forms.TextInput(attrs={**FC, 'placeholder': 'اسم شركة البروكر أو المسوق'}),
            'contact_person': forms.TextInput(attrs={**FC, 'placeholder': 'اسم مسؤول التواصل'}),
            'phone': forms.TextInput(attrs={**FC, 'placeholder': 'رقم الهاتف'}),
            'whatsapp': forms.TextInput(attrs={**FC, 'placeholder': 'رقم الواتساب'}),
            'email': forms.EmailInput(attrs={**FC, 'placeholder': 'name@company.com'}),
            'commercial_registration': forms.TextInput(attrs={**FC, 'placeholder': 'رقم السجل التجاري أو البطاقة الضريبية'}),
            'default_commission_rate': forms.NumberInput(attrs={**FC, 'step': '0.01', 'placeholder': '2.50'}),
            'default_company_commission_rate': forms.NumberInput(attrs={**FC, 'step': '0.01', 'placeholder': '2.00'}),
            'default_employee_commission_rate': forms.NumberInput(attrs={**FC, 'step': '0.01', 'placeholder': '0.50'}),
            'default_hold_duration_hours': forms.NumberInput(attrs={**FC, 'placeholder': '48'}),
            'max_active_holds_per_agent': forms.NumberInput(attrs={**FC, 'placeholder': '3'}),
            'can_hold_units': forms.CheckboxInput(attrs=CHK),
            'is_active': forms.CheckboxInput(attrs={**CHK, 'checked': 'checked'}),
            'notes': forms.Textarea(attrs={**FC, 'rows': 3, 'placeholder': 'ملاحظات وشروط الاتفاق...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in [
            'default_commission_rate', 'default_company_commission_rate',
            'default_employee_commission_rate', 'default_hold_duration_hours',
            'max_active_holds_per_agent', 'whatsapp', 'email', 'commercial_registration', 'notes'
        ]:
            if field_name in self.fields:
                self.fields[field_name].required = False

        if self.instance and self.instance.pk:
            admin_emp = self.instance.employees.filter(role='broker_admin', user__isnull=False).first()
            if admin_emp and admin_emp.user:
                self.fields['portal_username'].initial = admin_emp.user.username

    def clean(self):
        cleaned_data = super().clean()
        portal_username = cleaned_data.get('portal_username', '').strip()

        if portal_username:
            admin_emp = (
                self.instance.employees.filter(role='broker_admin', user__isnull=False).first()
                if self.instance and self.instance.pk else None
            )
            current_user_pk = admin_emp.user_id if admin_emp else None
            qs = User.objects.filter(username__iexact=portal_username)
            if current_user_pk:
                qs = qs.exclude(pk=current_user_pk)
            if qs.exists():
                self.add_error('portal_username', 'اسم المستخدم هذا مستخدم بالفعل في النظام، يرجى اختيار اسم مستخدم آخر.')

        return cleaned_data

    def save(self, commit=True):
        broker = super().save(commit=commit)
        portal_username = self.cleaned_data.get('portal_username', '').strip()
        portal_password = self.cleaned_data.get('portal_password', '').strip()

        if commit and portal_username:
            admin_emp = broker.employees.filter(role='broker_admin').first()
            if not admin_emp:
                admin_emp = broker.employees.create(
                    broker=broker,
                    full_name=broker.contact_person or broker.name,
                    phone=broker.phone,
                    email=broker.email,
                    role='broker_admin',
                    is_active=broker.is_active
                )

            if admin_emp.user:
                user = admin_emp.user
                if User.objects.filter(username__iexact=portal_username).exclude(pk=user.pk).exists():
                    raise forms.ValidationError('اسم المستخدم هذا مستخدم بالفعل في النظام.')
                user.username = portal_username
                if portal_password:
                    user.set_password(portal_password)
                user.is_active = broker.is_active
                user.save()
            else:
                if User.objects.filter(username__iexact=portal_username).exists():
                    raise forms.ValidationError('اسم المستخدم هذا مستخدم بالفعل في النظام.')
                user = User.objects.create_user(
                    username=portal_username,
                    password=portal_password or secrets.token_urlsafe(12),
                    email=broker.email or ''
                )
                admin_emp.user = user
                admin_emp.save()

        return broker


class BrokerEmployeeForm(forms.ModelForm):
    """استمارة إنشاء أو تعديل موظف بشركة البروكر مع إدارة حساب الدخول"""
    username = forms.CharField(
        max_length=150,
        required=False,
        label='اسم المستخدم للدخول للبوابة',
        widget=forms.TextInput(attrs={**FC, 'placeholder': 'اسم المستخدم (User Login)'})
    )
    password = forms.CharField(
        max_length=128,
        required=False,
        label='كلمة المرور',
        widget=forms.PasswordInput(attrs={**FC, 'placeholder': 'كلمة المرور (اتركه فارغاً لعدم التغيير)'})
    )

    class Meta:
        model = BrokerEmployee
        fields = [
            'full_name', 'phone', 'email', 'national_id',
            'role', 'custom_agent_rate', 'is_active', 'notes'
        ]
        widgets = {
            'full_name': forms.TextInput(attrs={**FC, 'placeholder': 'اسم الموظف الكامل'}),
            'phone': forms.TextInput(attrs={**FC, 'placeholder': 'رقم الهاتف'}),
            'email': forms.EmailInput(attrs={**FC, 'placeholder': 'agent@broker.com'}),
            'national_id': forms.TextInput(attrs={**FC, 'placeholder': 'الرقم القومي (للصرف المالي)'}),
            'role': forms.Select(attrs=FCS),
            'custom_agent_rate': forms.NumberInput(attrs={**FC, 'step': '0.01', 'placeholder': 'اتركه فارغاً لاعتماد نسبة الشركة'}),
            'is_active': forms.CheckboxInput(attrs=CHK),
            'notes': forms.Textarea(attrs={**FC, 'rows': 2, 'placeholder': 'ملاحظات عن الموظف...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.user:
            self.fields['username'].initial = self.instance.user.username

    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()
        if not username:
            return ''
        current_user_pk = (
            self.instance.user_id
            if self.instance and self.instance.pk and self.instance.user_id
            else None
        )
        qs = User.objects.filter(username__iexact=username)
        if current_user_pk:
            qs = qs.exclude(pk=current_user_pk)
        if qs.exists():
            raise forms.ValidationError(
                'اسم المستخدم هذا مستخدم بالفعل في النظام، يرجى اختيار اسم مستخدم آخر.'
            )
        return username

    def save(self, broker, commit=True):
        employee = super().save(commit=False)
        employee.broker = broker

        username = (self.cleaned_data.get('username') or '').strip()
        password = (self.cleaned_data.get('password') or '').strip()
        email = (self.cleaned_data.get('email') or '').strip()

        if username:
            if employee.user:
                user = employee.user
                if User.objects.filter(username__iexact=username).exclude(pk=user.pk).exists():
                    raise forms.ValidationError(
                        'اسم المستخدم هذا مستخدم بالفعل في النظام، يرجى اختيار اسم مستخدم آخر.'
                    )
                user.username = username
                if email:
                    user.email = email
                if password:
                    user.set_password(password)
                user.save()
            else:
                if User.objects.filter(username__iexact=username).exists():
                    raise forms.ValidationError(
                        'اسم المستخدم هذا مستخدم بالفعل في النظام، يرجى اختيار اسم مستخدم آخر.'
                    )
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password or secrets.token_urlsafe(12),
                    first_name=employee.full_name
                )
                employee.user = user

        if commit:
            employee.save()
        return employee


class BrokerUnitHoldForm(forms.ModelForm):
    """استمارة تجميد وحجز وحدة مؤقتاً لعميل"""
    class Meta:
        model = BrokerUnitHold
        fields = ['client_name', 'client_phone', 'client_national_id', 'notes']
        widgets = {
            'client_name': forms.TextInput(attrs={**FC, 'placeholder': 'اسم العميل بالكامل'}),
            'client_phone': forms.TextInput(attrs={**FC, 'placeholder': '01xxxxxxxxx'}),
            'client_national_id': forms.TextInput(attrs={**FC, 'placeholder': 'الرقم القومي (اختياري)'}),
            'notes': forms.Textarea(attrs={**FC, 'rows': 3, 'placeholder': 'تفاصيل وملاحظات الحجز...'}),
        }


class BrokerReferralLeadForm(forms.Form):
    """نموذج تسجيل عميل مهتم بالوحدة من البوابة العامة للبروكر"""
    full_name = forms.CharField(
        max_length=200,
        required=True,
        label='اسم العميل بالكامل',
        widget=forms.TextInput(attrs={**FC, 'placeholder': 'الاسم ثلاثي'})
    )
    phone = forms.CharField(
        max_length=20,
        required=True,
        label='رقم هاتف العميل',
        widget=forms.TextInput(attrs={**FC, 'placeholder': '01xxxxxxxxx'})
    )
    email = forms.EmailField(
        required=False,
        label='البريد الإلكتروني للعميل',
        widget=forms.EmailInput(attrs={**FC, 'placeholder': 'اختياري'})
    )
    project_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput()
    )
    unit_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput()
    )
    notes = forms.CharField(
        required=False,
        label='ملاحظات وتفاصيل إضافية',
        widget=forms.Textarea(attrs={**FC, 'rows': 2, 'placeholder': 'أي تفاصيل عن اهتمام وميزانية العميل...'})
    )


class BrokerCommissionPayForm(forms.Form):
    """استمارة صرف العمولات المنفصلة (شركة / موظف)"""
    PAY_TARGET_CHOICES = [
        ('company', 'صرف عمولة شركة البروكر فقط'),
        ('employee', 'صرف عمولة موظف البروكر فقط'),
        ('both', 'صرف كلاً من عمولة الشركة والموظف معاً'),
    ]
    pay_target = forms.ChoiceField(
        choices=PAY_TARGET_CHOICES,
        initial='company',
        required=False,
        widget=forms.Select(attrs=FCS),
        label='الجهة المراد صرف عمولتها'
    )
    payment_reference = forms.CharField(
        max_length=100,
        required=True,
        label='رقم السند / الشيك / إيصال الصرف',
        widget=forms.TextInput(attrs={**FC, 'placeholder': 'رقم الشيك أو الحوالة أو سند الصرف'})
    )
    notes = forms.CharField(
        required=False,
        label='ملاحظات إضافية',
        widget=forms.Textarea(attrs={**FC, 'rows': 2, 'placeholder': 'ملاحظات الصرف...'})
    )
