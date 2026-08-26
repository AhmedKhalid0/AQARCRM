from django import forms
from django.contrib.auth import get_user_model
from .models import AutomationRule

User = get_user_model()


class UserMultipleChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        full_name = obj.get_full_name().strip()
        profile = getattr(obj, 'profile', None)
        role = getattr(profile, 'role', None) if profile else None
        role_title = getattr(role, 'name_ar', '') if role else ''
        
        if full_name and role_title:
            return f"{full_name} — ({role_title}) [{obj.username}]"
        elif full_name:
            return f"{full_name} [{obj.username}]"
        elif role_title:
            return f"{role_title} [{obj.username}]"
        return f"{obj.username}"


class AutomationRuleForm(forms.ModelForm):
    specific_users = UserMultipleChoiceField(
        queryset=User.objects.filter(is_active=True).select_related('profile__role').exclude(username__in=['adm_dbg', 'tst_u']).order_by('first_name', 'username'),
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'form-select rounded-3', 'size': '6'}),
        label="مستخدمين محددين بالاسم"
    )

    class Meta:
        model = AutomationRule
        fields = [
            'name',
            'description',
            'module',
            'trigger_type',
            'relative_days',
            'periodic_interval',
            'threshold_amount',
            'channel_email',
            'channel_whatsapp',
            'channel_in_app',
            'channel_sms',
            'notify_client',
            'notify_agent',
            'notify_manager',
            'notify_accountant',
            'notify_admins',
            'specific_users',
            'custom_emails',
            'custom_phones',
            'email_subject',
            'message_template',
            'is_active',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'مثال: تنبيه بائع عند تسجيل عميل جديد'}),
            'description': forms.Textarea(attrs={'class': 'form-control rounded-3', 'rows': 2, 'placeholder': 'وصف اختياري للقاعدة'}),
            'module': forms.Select(attrs={'class': 'form-select rounded-3', 'id': 'ruleModuleSelect'}),
            'trigger_type': forms.Select(attrs={'class': 'form-select rounded-3', 'id': 'ruleTriggerSelect'}),
            'relative_days': forms.NumberInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'عدد الأيام (مثلاً 10)'}),
            'periodic_interval': forms.Select(attrs={'class': 'form-select rounded-3'}),
            'threshold_amount': forms.NumberInput(attrs={'class': 'form-control rounded-3', 'placeholder': '10000000'}),
            'custom_emails': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'manager@company.com, ceo@company.com'}),
            'custom_phones': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': '01012345678, 01123456789'}),
            'email_subject': forms.TextInput(attrs={'class': 'form-control rounded-3', 'placeholder': 'عنوان البريد الإلكتروني'}),
            'message_template': forms.Textarea(attrs={
                'class': 'form-control rounded-3',
                'rows': 5,
                'placeholder': 'مرحباً {{ agent_name }}، تم تسجيل عميل جديد باسم {{ client_name }} برقم {{ client_phone }} من مصدر {{ lead_source }}. يرجى المتابعة الفورية.'
            }),
            'channel_email': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'channel_whatsapp': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'channel_in_app': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'channel_sms': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notify_client': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notify_agent': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notify_manager': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notify_accountant': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notify_admins': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
