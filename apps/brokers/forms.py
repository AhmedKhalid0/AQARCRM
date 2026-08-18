from django import forms
from .models import BrokerCompany, BrokerCommission, BROKER_COMPANY_POLICY_CHOICES
from apps.projects.models import Project, UnitType

FC = {'class': 'form-control rounded-3'}
FCS = {'class': 'form-select rounded-3'}
CHK = {'class': 'form-check-input'}


class BrokerCompanyForm(forms.ModelForm):
    commission_policy = forms.ChoiceField(
        choices=BROKER_COMPANY_POLICY_CHOICES,
        initial='system_default',
        required=False,
        widget=forms.Select(attrs=FCS),
        label='سياسة استحقاق العمولة'
    )

    class Meta:
        model = BrokerCompany
        fields = [
            'name', 'contact_person', 'phone', 'whatsapp', 'email',
            'commercial_registration', 'default_commission_rate',
            'commission_policy', 'is_active', 'notes'
        ]
        widgets = {
            'name': forms.TextInput(attrs={**FC, 'placeholder': 'اسم شركة البروكر أو المسوق'}),
            'contact_person': forms.TextInput(attrs={**FC, 'placeholder': 'اسم مسؤول التواصل'}),
            'phone': forms.TextInput(attrs={**FC, 'placeholder': 'رقم الهاتف'}),
            'whatsapp': forms.TextInput(attrs={**FC, 'placeholder': 'رقم الواتساب'}),
            'email': forms.EmailInput(attrs={**FC, 'placeholder': 'name@company.com'}),
            'commercial_registration': forms.TextInput(attrs={**FC, 'placeholder': 'رقم السجل التجاري أو البطاقة الضريبية'}),
            'default_commission_rate': forms.NumberInput(attrs={**FC, 'step': '0.01', 'placeholder': '2.50'}),
            'is_active': forms.CheckboxInput(attrs=CHK),
            'notes': forms.Textarea(attrs={**FC, 'rows': 3, 'placeholder': 'ملاحظات وشروط الاتفاق...'}),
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
    payment_reference = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={**FC, 'placeholder': 'رقم الشيك أو الحوالة أو سند الصرف'})
    )
    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={**FC, 'rows': 2, 'placeholder': 'ملاحظات الصرف...'})
    )
