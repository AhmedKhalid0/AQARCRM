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
            'scheduled_at', 'assigned_to', 'reminder_before',
            'is_completed', 'outcome',
        ]
        widgets = {
            'lead': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'activity_type': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان النشاط'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'scheduled_at': forms.DateTimeInput(attrs={
                'class': 'form-control', 'type': 'datetime-local', 'dir': 'ltr',
            }),
            'assigned_to': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'reminder_before': forms.NumberInput(attrs={
                'class': 'form-control', 'dir': 'ltr', 'placeholder': 'دقائق',
            }),
            'is_completed': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'outcome': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'نتيجة النشاط...'}),
        }

    def __init__(self, *args, **kwargs):
        lead_id = kwargs.pop('lead_id', None)
        super().__init__(*args, **kwargs)
        self.fields['activity_type'].queryset = ActivityType.objects.filter(is_active=True)
        self.fields['assigned_to'].queryset = User.objects.filter(
            is_active=True, profile__isnull=False
        ).select_related('profile')

        if lead_id:
            self.fields['lead'].initial = lead_id
            self.fields['lead'].widget = forms.HiddenInput()


class ActivityQuickForm(forms.ModelForm):
    """نموذج سريع لإضافة نشاط من صفحة العميل"""

    class Meta:
        model = Activity
        fields = ['activity_type', 'title', 'scheduled_at', 'description']
        widgets = {
            'activity_type': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان النشاط'}),
            'scheduled_at': forms.DateTimeInput(attrs={
                'class': 'form-control', 'type': 'datetime-local', 'dir': 'ltr',
            }),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['activity_type'].queryset = ActivityType.objects.filter(is_active=True)
