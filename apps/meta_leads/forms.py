from django import forms
from .models import MetaLeadGenConfig, MetaLeadFormMapping
from apps.projects.models import Project, UnitType
from apps.leads.models import LeadSource


class MetaLeadGenConfigForm(forms.ModelForm):
    class Meta:
        model = MetaLeadGenConfig
        fields = [
            'page_id',
            'page_name',
            'page_access_token',
            'verify_token',
            'app_id',
            'app_secret',
            'is_active',
            'auto_distribute',
            'default_lead_source',
        ]
        widgets = {
            'page_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: 102938475610293'}),
            'page_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: AQAR Real Estate'}),
            'page_access_token': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'EAAG...'}),
            'verify_token': forms.TextInput(attrs={'class': 'form-control'}),
            'app_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اختياري'}),
            'app_secret': forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '••••••••', 'render_value': True}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'auto_distribute': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'default_lead_source': forms.Select(attrs={'class': 'form-select'}),
        }


class MetaLeadFormMappingForm(forms.ModelForm):
    class Meta:
        model = MetaLeadFormMapping
        fields = [
            'form_id',
            'form_name',
            'project',
            'default_unit_type',
            'is_active',
            'notes',
        ]
        widgets = {
            'form_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'معرف الاستمارة في فيسبوك'}),
            'form_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: استمارة كمبوند اللوتس - المرحلة الأولى'}),
            'project': forms.Select(attrs={'class': 'form-select'}),
            'default_unit_type': forms.Select(attrs={'class': 'form-select'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notes': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'ملاحظات توضيحية'}),
        }
