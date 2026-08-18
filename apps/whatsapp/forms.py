from django import forms
from .models import WhatsAppConfig

FC = {'class': 'form-control'}
FCH = {'class': 'form-check-input'}


class WhatsAppConfigForm(forms.ModelForm):
    class Meta:
        model = WhatsAppConfig
        fields = [
            'phone_number_id',
            'business_account_id',
            'access_token',
            'verify_token',
            'app_secret',
            'is_active',
            'auto_create_lead',
            'auto_reply_enabled',
            'auto_reply_text',
        ]
        widgets = {
            'phone_number_id': forms.TextInput(attrs={**FC, 'placeholder': 'e.g. 104829105829102'}),
            'business_account_id': forms.TextInput(attrs={**FC, 'placeholder': 'e.g. 293849104859102'}),
            'access_token': forms.Textarea(attrs={**FC, 'rows': 3, 'placeholder': 'EAAG...'}),
            'verify_token': forms.TextInput(attrs=FC),
            'app_secret': forms.TextInput(attrs=FC),
            'is_active': forms.CheckboxInput(attrs=FCH),
            'auto_create_lead': forms.CheckboxInput(attrs=FCH),
            'auto_reply_enabled': forms.CheckboxInput(attrs=FCH),
            'auto_reply_text': forms.Textarea(attrs={**FC, 'rows': 4}),
        }
