"""
AQAR CRM - SaaS Master Forms
"""
import re
from django import forms
from .models import Tenant
from apps.settings_app.models import SubscriptionPlan

SLUG_REGEX = re.compile(r"\A[a-z][a-z0-9_]{1,40}\Z")
DOMAIN_REGEX = re.compile(
    r"\A[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*\Z"
)
ALLOWED_PLAN_CODES = frozenset({"starter", "pro", "enterprise", "custom"})


def _validate_domain_field(value, field_label="الدومين"):
    cleaned = (value or '').strip()
    if not cleaned:
        return cleaned
    if len(cleaned) > 253 or not DOMAIN_REGEX.fullmatch(cleaned):
        raise forms.ValidationError(
            f"قيمة {field_label} غير صالحة. يجب أن تكون نطاقاً صحيحاً مثل company.example.com."
        )
    return cleaned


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
            'ai_monthly_token_quota', 'storage_quota_gb', 'notes'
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
            'storage_quota_gb': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '10'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def clean_slug(self):
        slug = (self.cleaned_data.get('slug') or '').strip()
        if not SLUG_REGEX.fullmatch(slug):
            raise forms.ValidationError(
                "كود الشركة (Slug) يجب أن يبدأ بحرف إنجليزي صغير ويحتوي فقط على أحرف إنجليزية صغيرة وأرقام وشرطة سفلية (2-41 حرفاً)."
            )
        return slug

    def clean_primary_domain(self):
        domain = _validate_domain_field(self.cleaned_data.get('primary_domain'), "الدومين الرئيسي")
        if not domain:
            raise forms.ValidationError("الدومين الرئيسي مطلوب.")
        return domain

    def clean_custom_domain(self):
        domain = _validate_domain_field(self.cleaned_data.get('custom_domain'), "الدومين المخصص")
        return domain or None

    def clean_plan_code(self):
        plan_code = (self.cleaned_data.get('plan_code') or '').strip()
        if plan_code not in ALLOWED_PLAN_CODES:
            raise forms.ValidationError("كود الباقة غير صالح.")
        return plan_code


class TenantUpdateForm(forms.ModelForm):
    """Form to update existing tenant details, plan, and quota."""
    class Meta:
        model = Tenant
        fields = [
            'name_ar', 'name_en', 'primary_domain', 'custom_domain',
            'plan', 'plan_code', 'status', 'admin_email', 'contact_person',
            'contact_phone', 'ai_monthly_token_quota', 'ai_extra_tokens_balance',
            'custom_gemini_api_key', 'storage_quota_gb', 'storage_type',
            'r2_account_id', 'r2_access_key_id', 'r2_secret_access_key',
            'r2_bucket_name', 'r2_custom_domain',
            'start_date', 'end_date', 'notes'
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
            'storage_quota_gb': forms.NumberInput(attrs={'class': 'form-control'}),
            'storage_type': forms.Select(attrs={'class': 'form-select'}),
            'r2_account_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Cloudflare Account ID'}),
            'r2_access_key_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'R2 Access Key ID'}),
            'r2_secret_access_key': forms.PasswordInput(render_value=True, attrs={'class': 'form-control', 'placeholder': 'R2 Secret Access Key'}),
            'r2_bucket_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'my-company-bucket'}),
            'r2_custom_domain': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'files.mycompany.com'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def clean_primary_domain(self):
        domain = _validate_domain_field(self.cleaned_data.get('primary_domain'), "الدومين الرئيسي")
        if not domain:
            raise forms.ValidationError("الدومين الرئيسي مطلوب.")
        return domain

    def clean_custom_domain(self):
        domain = _validate_domain_field(self.cleaned_data.get('custom_domain'), "الدومين المخصص")
        return domain or None

    def clean_plan_code(self):
        plan_code = (self.cleaned_data.get('plan_code') or '').strip()
        if plan_code not in ALLOWED_PLAN_CODES:
            raise forms.ValidationError("كود الباقة غير صالح.")
        return plan_code
