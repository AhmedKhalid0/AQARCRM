"""Leads Forms"""
from django import forms
from django.contrib.auth.models import User
from .models import Lead, LeadSource, LeadDocument
from apps.pipeline.models import Stage
from apps.projects.models import Project, UnitType
from apps.brokers.models import BrokerCompany


class LeadForm(forms.ModelForm):
    """نموذج إضافة / تعديل عميل"""

    class Meta:
        model = Lead
        fields = [
            'full_name', 'phone', 'phone_alt', 'email', 'social_media_url', 'national_id',
            'assigned_to', 'current_stage', 'source', 'broker',
            'budget_min', 'budget_max', 'monthly_income',
            'preferred_project', 'preferred_unit_type',
            'preferred_area_min', 'preferred_area_max',
            'preferred_bedrooms', 'preferred_location',
            'notes', 'is_active',
        ]
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'الاسم الكامل'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': '+20xxxxxxxxxx'}),
            'phone_alt': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'social_media_url': forms.URLInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'https://facebook.com/...'}),
            'national_id': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'assigned_to': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'current_stage': forms.Select(attrs={'class': 'form-select'}),
            'source': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'broker': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'budget_min': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'budget_max': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'monthly_income': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'الدخل الشهري'}),
            'preferred_project': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'preferred_unit_type': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'preferred_area_min': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'preferred_area_max': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'preferred_bedrooms': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'preferred_location': forms.TextInput(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show active choices
        self.fields['source'].queryset = LeadSource.objects.filter(is_active=True)
        self.fields['current_stage'].queryset = Stage.objects.filter(is_active=True)
        self.fields['assigned_to'].queryset = User.objects.filter(
            is_active=True, profile__isnull=False
        ).select_related('profile')
        self.fields['assigned_to'].label_from_instance = lambda obj: obj.get_full_name() or obj.username
        
        self.fields['broker'].queryset = BrokerCompany.objects.filter(is_active=True).order_by('name')
        self.fields['broker'].empty_label = "-- عميل مباشر (بدون وسيط) --"
        self.fields['broker'].label_from_instance = lambda obj: f"{obj.name} (عمولة: {obj.default_commission_rate}%)"

        self.fields['preferred_project'].queryset = Project.objects.filter(is_active=True)
        self.fields['preferred_unit_type'].queryset = UnitType.objects.filter(is_active=True)

        # Set default stage
        if not self.instance.pk:
            default_stage = Stage.objects.filter(is_default=True).first()
            if default_stage:
                self.fields['current_stage'].initial = default_stage


class LeadQuickForm(forms.ModelForm):
    """نموذج سريع لإضافة عميل (الحد الأدنى من البيانات)"""

    class Meta:
        model = Lead
        fields = ['full_name', 'phone', 'source', 'broker', 'assigned_to', 'current_stage', 'notes']
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'الاسم الكامل'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': '+20xxxxxxxxxx'}),
            'source': forms.Select(attrs={'class': 'form-select'}),
            'broker': forms.Select(attrs={'class': 'form-select'}),
            'assigned_to': forms.Select(attrs={'class': 'form-select'}),
            'current_stage': forms.HiddenInput(),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'ملاحظات...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['source'].queryset = LeadSource.objects.filter(is_active=True)
        self.fields['broker'].queryset = BrokerCompany.objects.filter(is_active=True).order_by('name')
        self.fields['broker'].empty_label = "-- بدون وسيط (مباشر) --"
        self.fields['broker'].label_from_instance = lambda obj: f"{obj.name} ({obj.default_commission_rate}%)"

        self.fields['assigned_to'].queryset = User.objects.filter(
            is_active=True, profile__isnull=False
        ).select_related('profile')
        self.fields['assigned_to'].label_from_instance = lambda obj: obj.get_full_name() or obj.username
        
        default_stage = Stage.objects.filter(is_default=True).first()
        if default_stage:
            self.fields['current_stage'].initial = default_stage

class LeadDocumentForm(forms.ModelForm):
    class Meta:
        model = LeadDocument
        fields = ['title', 'file']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'وصف المستند'}),
            'file': forms.FileInput(attrs={'class': 'form-control'}),
        }
