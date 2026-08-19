from django import forms
from .models import SMSGatewayConfig, SMSTemplate


class SMSGatewayConfigForm(forms.ModelForm):
    class Meta:
        model = SMSGatewayConfig
        fields = [
            'provider', 'is_active', 'sender_id',
            'account_sid', 'auth_token', 'api_key', 'api_secret', 'from_number',
            'custom_api_url', 'custom_http_method', 'custom_headers_json', 'custom_payload_template',
            'test_recipient'
        ]
        widgets = {
            'provider': forms.Select(attrs={'class': 'form-select rounded-3', 'id': 'id_provider'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'sender_id': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'AQAR CRM'}),
            'account_sid': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'ACxxxxxxxxxxxx'}),
            'auth_token': forms.PasswordInput(attrs={'class': 'form-control rounded-3', 'render_value': True}),
            'api_key': forms.TextInput(attrs={'class': 'form-control rounded-3'}),
            'api_secret': forms.PasswordInput(attrs={'class': 'form-control rounded-3', 'render_value': True}),
            'from_number': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': '+1234567890'}),
            'custom_api_url': forms.URLInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'https://api.gateway.com/send'}),
            'custom_http_method': forms.Select(attrs={'class': 'form-select rounded-3'}),
            'custom_headers_json': forms.Textarea(attrs={'class': 'form-control font-monospace rounded-3', 'rows': 3}),
            'custom_payload_template': forms.Textarea(attrs={'class': 'form-control font-monospace rounded-3', 'rows': 3}),
            'test_recipient': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': '01000000000'}),
        }


class SMSTemplateForm(forms.ModelForm):
    class Meta:
        model = SMSTemplate
        fields = ['title', 'category', 'message_body', 'is_active']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'مثال: تذكير بموعد استحقاق الشيك'}),
            'category': forms.Select(attrs={'class': 'form-select rounded-3'}),
            'message_body': forms.Textarea(attrs={
                'class': 'form-control rounded-3',
                'rows': 5,
                'id': 'template_message_body',
                'placeholder': 'اكتب نص الرسالة هنا مع استخدام المتغيرات مثل {full_name}...'
            }),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class BulkSMSSendForm(forms.Form):
    campaign_title = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'اسم الحملة (اختياري)'})
    )
    template = forms.ModelChoiceField(
        queryset=SMSTemplate.objects.filter(is_active=True),
        required=False,
        empty_label='-- اختر قالباً جاهزاً (أو اكتب نصاً مخصصاً) --',
        widget=forms.Select(attrs={'class': 'form-select rounded-3', 'id': 'bulk_template_select'})
    )
    message_body = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control rounded-3',
            'rows': 4,
            'id': 'bulk_message_body',
            'placeholder': 'اكتب نص الرسالة هنا...'
        })
    )
    custom_phones = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control rounded-3',
            'rows': 2,
            'placeholder': 'أرقام إضافية مفصولة بفواصل أو أسطر جديدة (اختياري)...'
        })
    )


class SMSAutomationRuleForm(forms.ModelForm):
    class Meta:
        from .models import SMSAutomationRule
        model = SMSAutomationRule
        fields = ['title', 'is_active', 'days_offset', 'message_template', 'sender_id', 'description']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control rounded-3'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'days_offset': forms.NumberInput(attrs={'class': 'form-control rounded-3'}),
            'message_template': forms.Textarea(attrs={'class': 'form-control rounded-3 font-monospace', 'rows': 4}),
            'sender_id': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'افتراضي البوابة'}),
            'description': forms.Textarea(attrs={'class': 'form-control rounded-3', 'rows': 2}),
        }

