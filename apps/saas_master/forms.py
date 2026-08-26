"""
AQAR CRM - SaaS Master Forms
"""
from django import forms
from .models import Tenant
from apps.settings_app.models import SubscriptionPlan


class TenantCreationForm(forms.ModelForm):
    """Form to provision a new company (tenant) with isolated DB and domain."""
    admin_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'اتركه فارغاً لتوليد كلمة مرور قوية تلقائياً'}),
        label="كلمة مرور المدير"
    )
    admin_name = forms.CharField(
        initial="مدير النظام",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم المدير'}),
        label="اسم المسؤول الأساسي"
    )
    issue_ssl = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        label="تفعيل شهادة SSL عبر Certbot فوراً"
    )

    class Meta:
        model = Tenant
        fields = [
            'name_ar', 'name_en', 'slug', 'primary_domain', 'custom_domain',
            'plan', 'plan_code', 'admin_email', 'contact_person', 'contact_phone',
            'ai_monthly_token_quota', 'notes'
        ]
        widgets = {
            'name_ar': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: شركة النور للاستثمار العقاري'}),
            'name_en': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Example: Al-Noor Real Estate'}),
            'slug': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'alnoor'}),
            'primary_domain': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'alnoor.aqarcrm.com'}),
            'custom_domain': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اختياري: crm.alnoor-group.com'}),
            'plan': forms.Select(attrs={'class': 'form-select'}),
            'plan_code': forms.Select(choices=[('starter', 'Starter'), ('pro', 'Professional'), ('enterprise', 'Enterprise'), ('custom', 'Custom')], attrs={'class': 'form-select'}),
            'admin_email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'admin@alnoor.com'}),
            'contact_person': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'أحمد محمد'}),
            'contact_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '01000000000'}),
            'ai_monthly_token_quota': forms.NumberInput(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class TenantUpdateForm(forms.ModelForm):
    """Form to update existing tenant details, plan, and quota."""
    class Meta:
        model = Tenant
        fields = [
            'name_ar', 'name_en', 'primary_domain', 'custom_domain',
            'plan', 'plan_code', 'status', 'admin_email', 'contact_person',
            'contact_phone', 'ai_monthly_token_quota', 'ai_extra_tokens_balance',
            'custom_gemini_api_key', 'start_date', 'end_date', 'notes'
        ]
        widgets = {
            'name_ar': forms.TextInput(attrs={'class': 'form-control'}),
            'name_en': forms.TextInput(attrs={'class': 'form-control'}),
            'primary_domain': forms.TextInput(attrs={'class': 'form-control'}),
            'custom_domain': forms.TextInput(attrs={'class': 'form-control'}),
            'plan': forms.Select(attrs={'class': 'form-select'}),
            'plan_code': forms.Select(choices=[('starter', 'Starter'), ('pro', 'Professional'), ('enterprise', 'Enterprise'), ('custom', 'Custom')], attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'admin_email': forms.EmailInput(attrs={'class': 'form-control'}),
            'contact_person': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'ai_monthly_token_quota': forms.NumberInput(attrs={'class': 'form-control'}),
            'ai_extra_tokens_balance': forms.NumberInput(attrs={'class': 'form-control'}),
            'custom_gemini_api_key': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'AIzaSy...'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }
