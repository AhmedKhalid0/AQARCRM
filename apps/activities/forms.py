"""Activities Forms"""
from django import forms
from django.contrib.auth.models import User
from .models import Activity, ActivityType


class ActivityForm(forms.ModelForm):
    """نموذج إضافة / تعديل نشاط"""

    class Meta:
        model = Activity
        fields = [
            'lead', 'activity_type', 'title', 'description',
            'scheduled_at', 'priority', 'assigned_to', 'reminder_before',
            'is_completed', 'outcome',
        ]
        labels = {
            'lead': 'العميل',
            'activity_type': 'نوع النشاط',
            'title': 'عنوان النشاط',
            'description': 'تفاصيل وملاحظات إضافية',
            'scheduled_at': 'الموعد المحدد',
            'priority': 'مستوى الأولوية',
            'assigned_to': 'الموظف المسؤول',
            'reminder_before': 'تذكير مسبق (بالدقائق)',
            'is_completed': 'تم إتمام النشاط',
            'outcome': 'نتيجة ومخرجات النشاط',
        }
        widgets = {
            'lead': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'activity_type': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: مكالمة لمتابعة عروض مشروع النرجس'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'اكتب أي ملاحظات أو تفاصيل للمكالمة أو المعاينة...'}),
            'scheduled_at': forms.DateTimeInput(attrs={
                'class': 'form-control', 'type': 'datetime-local', 'dir': 'ltr',
            }),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'assigned_to': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'reminder_before': forms.NumberInput(attrs={
                'class': 'form-control', 'dir': 'ltr', 'placeholder': 'مثال: 15 دقيقة',
            }),
            'is_completed': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'outcome': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'اكتب ما تم خلال التواصل ونتيجة النشاط...'}),
        }

    def __init__(self, *args, **kwargs):
        lead_id = kwargs.pop('lead_id', None)
        super().__init__(*args, **kwargs)
        self.fields['activity_type'].queryset = ActivityType.objects.filter(is_active=True)
        self.fields['assigned_to'].queryset = User.objects.filter(
            is_active=True, profile__isnull=False
        ).select_related('profile__role').order_by('first_name', 'last_name', 'username')
        self.fields['assigned_to'].label_from_instance = lambda u: (
            f"{u.get_full_name().strip()} ({u.profile.role.name_ar})" if (u.get_full_name().strip() and hasattr(u, 'profile') and u.profile.role)
            else (u.get_full_name().strip() or (f"{u.username} ({u.profile.role.name_ar})" if hasattr(u, 'profile') and u.profile.role else u.username))
        )

        if lead_id:
            self.fields['lead'].initial = lead_id
            self.fields['lead'].widget = forms.HiddenInput()


class ActivityQuickForm(forms.ModelForm):
    """نموذج سريع لإضافة نشاط"""

    class Meta:
        model = Activity
        fields = ['activity_type', 'title', 'scheduled_at', 'priority', 'description']
        labels = {
            'activity_type': 'نوع النشاط',
            'title': 'العنوان',
            'scheduled_at': 'الموعد',
            'priority': 'الأولوية',
            'description': 'ملاحظات',
        }
        widgets = {
            'activity_type': forms.Select(attrs={'class': 'form-select form-select-sm'}),
            'title': forms.TextInput(attrs={'class': 'form-control form-control-sm', 'placeholder': 'عنوان النشاط'}),
            'scheduled_at': forms.DateTimeInput(attrs={
                'class': 'form-control form-control-sm', 'type': 'datetime-local', 'dir': 'ltr',
            }),
            'priority': forms.Select(attrs={'class': 'form-select form-select-sm'}),
            'description': forms.Textarea(attrs={'class': 'form-control form-control-sm', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['activity_type'].queryset = ActivityType.objects.filter(is_active=True)


class WhatsAppTemplateForm(forms.ModelForm):
    """استمارة إنشاء وتعديل قوالب رسائل الواتساب"""
    from .models import WhatsAppTemplate

    class Meta:
        from .models import WhatsAppTemplate
        model = WhatsAppTemplate
        fields = ['title', 'category', 'template_text', 'order', 'is_active']
        labels = {
            'title': 'اسم القالب',
            'category': 'تصنيف القالب',
            'template_text': 'نص الرسالة (يمكن استخدام المتغيرات)',
            'order': 'ترتيب الظهور',
            'is_active': 'مفعل',
        }
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: ترحيب بعميل جديد'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'template_text': forms.Textarea(attrs={
                'class': 'form-control', 'rows': 6,
                'placeholder': 'اكتب نص القالب هنا... يمكنك استخدام المتغيرات مثل: {{client_name}}, {{project_name}}, {{unit_number}}, {{unit_price}}, {{agent_name}}, {{agent_phone}}, {{meeting_date}}, {{meeting_time}}'
            }),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': '0'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
