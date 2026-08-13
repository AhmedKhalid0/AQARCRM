from django import forms
from apps.pipeline.models import Stage
from apps.projects.models import UnitType, UnitStatus
from apps.leads.models import LeadSource
from apps.payments.models import PaymentPlanTemplate, PaymentStatus, PaymentType
from apps.client_requests.models import RequestStatus
from .models import SystemSettings

FC = {'class': 'form-control'}
FCS = {'class': 'form-control form-control-sm'}
CHK = {'class': 'form-check-input'}


class SystemSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = [
            'company_name', 'company_logo', 'company_phone', 'company_whatsapp',
            'company_email', 'company_address', 'company_website',
            'currency_code', 'currency_symbol', 'default_language',
            'items_per_page', 'notification_enabled', 'auto_distribute_leads',
        ]
        widgets = {
            'company_name': forms.TextInput(attrs=FC),
            'company_phone': forms.TextInput(attrs=FC),
            'company_whatsapp': forms.TextInput(attrs=FC),
            'company_email': forms.EmailInput(attrs=FC),
            'company_address': forms.Textarea(attrs={**FC, 'rows': 2}),
            'company_website': forms.URLInput(attrs=FC),
            'currency_code': forms.TextInput(attrs=FCS),
            'currency_symbol': forms.TextInput(attrs=FCS),
            'default_language': forms.Select(attrs=FCS),
            'items_per_page': forms.NumberInput(attrs=FCS),
            'notification_enabled': forms.CheckboxInput(attrs=CHK),
            'auto_distribute_leads': forms.CheckboxInput(attrs=CHK),
        }


class StageForm(forms.ModelForm):
    class Meta:
        model = Stage
        fields = ['name_ar', 'name', 'color', 'order', 'is_default', 'is_won', 'is_lost', 'is_active']
        widgets = {
            'name_ar': forms.TextInput(attrs=FC),
            'name': forms.TextInput(attrs=FC),
            'color': forms.TextInput(attrs={'class': 'form-control', 'type': 'color'}),
            'order': forms.NumberInput(attrs=FCS),
            'is_default': forms.CheckboxInput(attrs=CHK),
            'is_won': forms.CheckboxInput(attrs=CHK),
            'is_lost': forms.CheckboxInput(attrs=CHK),
            'is_active': forms.CheckboxInput(attrs=CHK),
        }


class UnitTypeForm(forms.ModelForm):
    class Meta:
        model = UnitType
        fields = ['name_ar', 'name', 'is_active']
        widgets = {
            'name_ar': forms.TextInput(attrs=FC),
            'name': forms.TextInput(attrs=FC),
            'is_active': forms.CheckboxInput(attrs=CHK),
        }


class UnitStatusForm(forms.ModelForm):
    class Meta:
        model = UnitStatus
        fields = ['name_ar', 'name', 'color', 'order', 'is_active']
        widgets = {
            'name_ar': forms.TextInput(attrs=FC),
            'name': forms.TextInput(attrs=FC),
            'color': forms.TextInput(attrs={'class': 'form-control', 'type': 'color'}),
            'order': forms.NumberInput(attrs=FCS),
            'is_active': forms.CheckboxInput(attrs=CHK),
        }


class LeadSourceForm(forms.ModelForm):
    class Meta:
        model = LeadSource
        fields = ['name_ar', 'name', 'is_active']
        widgets = {
            'name_ar': forms.TextInput(attrs=FC),
            'name': forms.TextInput(attrs=FC),
            'is_active': forms.CheckboxInput(attrs=CHK),
        }


class PaymentPlanTemplateForm(forms.ModelForm):
    class Meta:
        model = PaymentPlanTemplate
        fields = ['project', 'name_ar', 'name', 'down_payment_type', 'down_payment_value',
                  'num_installments', 'installment_interval_months', 'is_active']
        widgets = {
            'project': forms.Select(attrs={**FC, 'class': 'form-control searchable-select'}),
            'name_ar': forms.TextInput(attrs=FC),
            'name': forms.TextInput(attrs=FC),
            'down_payment_type': forms.Select(attrs=FCS),
            'down_payment_value': forms.NumberInput(attrs=FC),
            'num_installments': forms.NumberInput(attrs=FCS),
            'installment_interval_months': forms.NumberInput(attrs=FCS),
            'is_active': forms.CheckboxInput(attrs=CHK),
        }


class RequestStatusForm(forms.ModelForm):
    class Meta:
        model = RequestStatus
        fields = ['name_ar', 'name', 'color', 'order', 'is_active']
        widgets = {
            'name_ar': forms.TextInput(attrs=FC),
            'name': forms.TextInput(attrs=FC),
            'color': forms.TextInput(attrs={'class': 'form-control', 'type': 'color'}),
            'order': forms.NumberInput(attrs=FCS),
            'is_active': forms.CheckboxInput(attrs=CHK),
        }
