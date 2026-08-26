from django import forms
from apps.pipeline.models import Stage
from apps.projects.models import UnitType, UnitStatus
from apps.leads.models import LeadSource
from apps.payments.models import PaymentPlanTemplate, PaymentStatus, PaymentType
from apps.client_requests.models import RequestStatus
from .models import SystemSettings, SubscriptionPlan

FC = {'class': 'form-control'}
FCS = {'class': 'form-control form-control-sm'}
CHK = {'class': 'form-check-input'}


class SystemSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = [
            'company_name', 'company_logo', 'company_phone', 'company_whatsapp',
            'company_email', 'company_address', 'company_website',
            'company_commercial_register', 'company_tax_card',
            'company_representative', 'company_representative_title',
            'currency_code', 'currency_symbol', 'default_language',
            'items_per_page', 'notification_enabled', 'broker_commission_policy',
            'auto_distribute_leads',
        ]
        widgets = {
            'company_name': forms.TextInput(attrs=FC),
            'company_logo': forms.FileInput(attrs={'class': 'form-control form-control-sm', 'accept': 'image/*'}),
            'company_phone': forms.TextInput(attrs=FC),
            'company_whatsapp': forms.TextInput(attrs=FC),
            'company_email': forms.EmailInput(attrs=FC),
            'company_address': forms.Textarea(attrs={**FC, 'rows': 2}),
            'company_website': forms.URLInput(attrs=FC),
            'company_commercial_register': forms.TextInput(attrs={**FC, 'placeholder': 'مثال: 1010987654'}),
            'company_tax_card': forms.TextInput(attrs={**FC, 'placeholder': 'مثال: 400-500-600'}),
            'company_representative': forms.TextInput(attrs={**FC, 'placeholder': 'اسم المفوض بالتوقيع على العقود'}),
            'company_representative_title': forms.TextInput(attrs={**FC, 'placeholder': 'مثال: رئيس مجلس الإدارة'}),
            'currency_code': forms.TextInput(attrs=FCS),
            'currency_symbol': forms.TextInput(attrs=FCS),
            'default_language': forms.Select(attrs=FCS),
            'items_per_page': forms.NumberInput(attrs=FCS),
            'notification_enabled': forms.CheckboxInput(attrs=CHK),
            'broker_commission_policy': forms.Select(attrs={'class': 'form-select'}),
            'auto_distribute_leads': forms.CheckboxInput(attrs=CHK),
        }

    def clean_company_website(self):
        url = self.cleaned_data.get('company_website', '')
        if url:
            url = url.strip()
            if url and not (url.startswith('http://') or url.startswith('https://')):
                url = 'https://' + url
        return url



class LeadDistributionSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = [
            'auto_distribute_leads',
            'distribution_strategy',
            'max_daily_leads_per_agent',
            'auto_distribute_on_import',
            'stale_lead_days',
            'stale_lead_alert_enabled',
        ]
        widgets = {
            'auto_distribute_leads': forms.CheckboxInput(attrs=CHK),
            'distribution_strategy': forms.Select(attrs={**FC, 'class': 'form-select form-select-lg'}),
            'max_daily_leads_per_agent': forms.NumberInput(attrs={**FC, 'placeholder': '0 تعني غير محدود'}),
            'auto_distribute_on_import': forms.CheckboxInput(attrs=CHK),
            'stale_lead_days': forms.NumberInput(attrs={**FC, 'placeholder': '5'}),
            'stale_lead_alert_enabled': forms.CheckboxInput(attrs=CHK),
        }

    def clean_stale_lead_days(self):
        days = self.cleaned_data.get('stale_lead_days')
        return days if days is not None else 5


class WhatsAppSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = [
            'whatsapp_contract_message',
            'whatsapp_reminder_message',
            'whatsapp_partial_payment_message',
            'whatsapp_installment_paid_message',
        ]
        widgets = {
            'whatsapp_contract_message': forms.Textarea(attrs={**FC, 'rows': 4}),
            'whatsapp_reminder_message': forms.Textarea(attrs={**FC, 'rows': 4}),
            'whatsapp_partial_payment_message': forms.Textarea(attrs={**FC, 'rows': 4}),
            'whatsapp_installment_paid_message': forms.Textarea(attrs={**FC, 'rows': 4}),
        }


class SMSContractSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = [
            'sms_contract_message',
            'sms_reminder_message',
            'sms_partial_payment_message',
            'sms_installment_paid_message',
        ]
        widgets = {
            'sms_contract_message': forms.Textarea(attrs={**FC, 'rows': 4}),
            'sms_reminder_message': forms.Textarea(attrs={**FC, 'rows': 4}),
            'sms_partial_payment_message': forms.Textarea(attrs={**FC, 'rows': 4}),
            'sms_installment_paid_message': forms.Textarea(attrs={**FC, 'rows': 4}),
        }


class AIAssistantSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = [
            'ai_assistant_enabled',
            'ai_monthly_token_quota',
            'ai_extra_tokens_balance',
            'custom_gemini_api_key',
            'ai_daily_limit_per_user',
            'ai_rate_limit_per_minute',
            'ai_allowed_roles',
        ]
        widgets = {
            'ai_assistant_enabled': forms.CheckboxInput(attrs=CHK),
            'ai_monthly_token_quota': forms.NumberInput(attrs={**FC, 'placeholder': '1000000'}),
            'ai_extra_tokens_balance': forms.NumberInput(attrs={**FC, 'placeholder': '0'}),
            'custom_gemini_api_key': forms.PasswordInput(attrs={**FC, 'placeholder': 'AIzaSy... (اختياري)'}, render_value=True),
            'ai_daily_limit_per_user': forms.NumberInput(attrs={**FC, 'placeholder': '50'}),
            'ai_rate_limit_per_minute': forms.NumberInput(attrs={**FC, 'placeholder': '5'}),
            'ai_allowed_roles': forms.TextInput(attrs={**FC, 'placeholder': 'admin,sales_manager,general_manager'}),
        }


class SubscriptionPlanForm(forms.ModelForm):
    class Meta:
        model = SubscriptionPlan
        fields = [
            'name_ar', 'name', 'code', 'price', 'ai_monthly_token_quota',
            'max_users', 'max_projects', 'max_leads_monthly',
            'has_whatsapp', 'has_sms', 'has_voip', 'has_meta_leads', 'has_ai_assistant',
            'has_automation', 'has_cheques', 'has_commissions', 'has_reports_advanced',
            'is_active', 'order', 'description'
        ]
        widgets = {
            'name_ar': forms.TextInput(attrs=FC),
            'name': forms.TextInput(attrs=FC),
            'code': forms.TextInput(attrs=FC),
            'price': forms.NumberInput(attrs=FC),
            'ai_monthly_token_quota': forms.NumberInput(attrs=FC),
            'max_users': forms.NumberInput(attrs=FC),
            'max_projects': forms.NumberInput(attrs=FC),
            'max_leads_monthly': forms.NumberInput(attrs=FC),
            'has_whatsapp': forms.CheckboxInput(attrs=CHK),
            'has_sms': forms.CheckboxInput(attrs=CHK),
            'has_voip': forms.CheckboxInput(attrs=CHK),
            'has_meta_leads': forms.CheckboxInput(attrs=CHK),
            'has_ai_assistant': forms.CheckboxInput(attrs=CHK),
            'has_automation': forms.CheckboxInput(attrs=CHK),
            'has_cheques': forms.CheckboxInput(attrs=CHK),
            'has_commissions': forms.CheckboxInput(attrs=CHK),
            'has_reports_advanced': forms.CheckboxInput(attrs=CHK),
            'is_active': forms.CheckboxInput(attrs=CHK),
            'order': forms.NumberInput(attrs=FCS),
            'description': forms.Textarea(attrs={**FC, 'rows': 2}),
        }


class SubscriptionAndQuotaForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = [
            'subscription_plan',
            'subscription_status',
            'subscription_start_date',
            'subscription_end_date',
            'ai_monthly_token_quota',
            'ai_extra_tokens_balance',
            'custom_gemini_api_key',
            'ai_assistant_enabled',
            'ai_daily_limit_per_user',
            'ai_rate_limit_per_minute',
            'ai_allowed_roles',
        ]
        widgets = {
            'subscription_plan': forms.Select(attrs={'class': 'form-select'}),
            'subscription_status': forms.Select(attrs={'class': 'form-select'}),
            'subscription_start_date': forms.DateInput(attrs={**FC, 'type': 'date'}),
            'subscription_end_date': forms.DateInput(attrs={**FC, 'type': 'date'}),
            'ai_monthly_token_quota': forms.NumberInput(attrs={**FC, 'placeholder': '1000000'}),
            'ai_extra_tokens_balance': forms.NumberInput(attrs={**FC, 'placeholder': '0'}),
            'custom_gemini_api_key': forms.PasswordInput(attrs={**FC, 'placeholder': 'AIzaSy... (اختياري)'}, render_value=True),
            'ai_assistant_enabled': forms.CheckboxInput(attrs=CHK),
            'ai_daily_limit_per_user': forms.NumberInput(attrs={**FC, 'placeholder': '50'}),
            'ai_rate_limit_per_minute': forms.NumberInput(attrs={**FC, 'placeholder': '5'}),
            'ai_allowed_roles': forms.TextInput(attrs={**FC, 'placeholder': 'admin,sales_manager,general_manager'}),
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
                  'num_installments', 'installment_interval_months', 'interest_type', 'interest_rate', 'is_active']
        widgets = {
            'project': forms.Select(attrs={**FC, 'class': 'form-control searchable-select'}),
            'name_ar': forms.TextInput(attrs=FC),
            'name': forms.TextInput(attrs=FC),
            'down_payment_type': forms.Select(attrs=FCS),
            'down_payment_value': forms.NumberInput(attrs=FC),
            'num_installments': forms.NumberInput(attrs=FCS),
            'installment_interval_months': forms.NumberInput(attrs=FCS),
            'interest_type': forms.Select(attrs=FCS),
            'interest_rate': forms.NumberInput(attrs=FCS),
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


class AutomationSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemSettings
        fields = [
            'auto_activity_reminder_client_enabled',
            'auto_activity_reminder_agent_enabled',
            'activity_reminder_minutes_before',
            'auto_installment_reminder_client_enabled',
            'installment_reminder_days_before',
            'auto_overdue_installment_enabled',
            'auto_cheque_maturity_alert_enabled',
            'cheque_alert_days_before',
            'auto_stale_lead_alert_enabled',
            'stale_lead_days',
            'auto_match_client_requests_enabled',
            'auto_notification_cleanup_enabled',
            'notification_cleanup_days',
        ]
        widgets = {
            'auto_activity_reminder_client_enabled': forms.CheckboxInput(attrs=CHK),
            'auto_activity_reminder_agent_enabled': forms.CheckboxInput(attrs=CHK),
            'activity_reminder_minutes_before': forms.NumberInput(attrs={**FCS, 'min': 5, 'max': 1440}),
            'auto_installment_reminder_client_enabled': forms.CheckboxInput(attrs=CHK),
            'installment_reminder_days_before': forms.NumberInput(attrs={**FCS, 'min': 1, 'max': 30}),
            'auto_overdue_installment_enabled': forms.CheckboxInput(attrs=CHK),
            'auto_cheque_maturity_alert_enabled': forms.CheckboxInput(attrs=CHK),
            'cheque_alert_days_before': forms.NumberInput(attrs={**FCS, 'min': 1, 'max': 30}),
            'auto_stale_lead_alert_enabled': forms.CheckboxInput(attrs=CHK),
            'stale_lead_days': forms.NumberInput(attrs={**FCS, 'min': 1, 'max': 90}),
            'auto_match_client_requests_enabled': forms.CheckboxInput(attrs=CHK),
            'auto_notification_cleanup_enabled': forms.CheckboxInput(attrs=CHK),
            'notification_cleanup_days': forms.NumberInput(attrs={**FCS, 'min': 7, 'max': 365}),
        }

