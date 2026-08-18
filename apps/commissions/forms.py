from decimal import Decimal
from django import forms
from django.contrib.auth.models import User
from django.db.models import Q
from .models import SalesTarget, CommissionPlan, DealCommission, PERIOD_CHOICES

FC = {'class': 'form-control rounded-3'}
FCS = {'class': 'form-select rounded-3'}
CHK = {'class': 'form-check-input'}


class SalesTargetForm(forms.ModelForm):
    avg_unit_price = forms.DecimalField(
        required=False,
        label='متوسط سعر البيعة / الوحدة (ج.م)',
        widget=forms.NumberInput(attrs={**FC, 'placeholder': 'مثال: 4,000,000', 'id': 'id_avg_unit_price'})
    )

    class Meta:
        model = SalesTarget
        fields = [
            'user', 'period_type', 'start_date', 'end_date',
            'target_units_count', 'target_amount', 'notes'
        ]
        widgets = {
            'user': forms.Select(attrs={**FCS, 'id': 'id_user'}),
            'period_type': forms.Select(attrs={**FCS, 'id': 'id_period_type'}),
            'start_date': forms.DateInput(attrs={**FC, 'type': 'date', 'id': 'id_start_date'}),
            'end_date': forms.DateInput(attrs={**FC, 'type': 'date', 'id': 'id_end_date'}),
            'target_units_count': forms.NumberInput(attrs={**FC, 'min': 1, 'id': 'id_target_units_count', 'placeholder': 'مثال: 3'}),
            'target_amount': forms.NumberInput(attrs={**FC, 'placeholder': 'مثال: 12,000,000', 'id': 'id_target_amount'}),
            'notes': forms.Textarea(attrs={**FC, 'rows': 2, 'placeholder': 'ملاحظات أو توجيهات إضافية...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['user'].queryset = User.objects.filter(is_active=True).order_by('first_name', 'username')
        self.fields['user'].label_from_instance = lambda u: f"{u.get_full_name() or u.username} ({u.username})"
        
        # Calculate initial avg_unit_price if editing
        if self.instance and self.instance.pk and self.instance.target_units_count:
            if self.instance.target_amount > 0:
                self.fields['avg_unit_price'].initial = round(Decimal(str(self.instance.target_amount)) / Decimal(str(self.instance.target_units_count)))

    def clean(self):
        cleaned_data = super().clean()
        units = cleaned_data.get('target_units_count') or 1
        amount = cleaned_data.get('target_amount')
        avg_price = cleaned_data.get('avg_unit_price')

        # Auto-compute target_amount if omitted or 0 but avg_unit_price and units provided
        if (not amount or amount <= 0) and avg_price and avg_price > 0:
            cleaned_data['target_amount'] = Decimal(str(units)) * Decimal(str(avg_price))
        return cleaned_data


class BulkSalesTargetForm(forms.Form):
    """استمارة تعيين تارجت جماعي لكافة مسؤولي المبيعات دفعة واحدة"""
    period_type = forms.ChoiceField(
        choices=PERIOD_CHOICES,
        initial='monthly',
        label='نوع الفترة',
        widget=forms.Select(attrs={**FCS, 'id': 'bulk_period_type'})
    )
    start_date = forms.DateField(
        label='تاريخ بداية الفترة',
        widget=forms.DateInput(attrs={**FC, 'type': 'date', 'id': 'bulk_start_date'})
    )
    end_date = forms.DateField(
        label='تاريخ نهاية الفترة',
        widget=forms.DateInput(attrs={**FC, 'type': 'date', 'id': 'bulk_end_date'})
    )
    target_units_count = forms.IntegerField(
        min_value=1,
        initial=2,
        label='عدد البيعات المستهدفة لكل مسؤول',
        widget=forms.NumberInput(attrs={**FC, 'min': 1, 'id': 'bulk_target_units'})
    )
    avg_unit_price = forms.DecimalField(
        required=False,
        initial=Decimal('4000000'),
        label='متوسط سعر البيعة المتوقع (ج.م)',
        widget=forms.NumberInput(attrs={**FC, 'id': 'bulk_avg_price', 'placeholder': 'مثال: 4,000,000'})
    )
    target_amount = forms.DecimalField(
        required=True,
        initial=Decimal('8000000'),
        label='المستهدف المالي الإجمالي لكل مسؤول (ج.م)',
        widget=forms.NumberInput(attrs={**FC, 'id': 'bulk_target_amount', 'placeholder': 'مثال: 8,000,000'})
    )
    selected_users = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(is_active=True).order_by('first_name', 'username'),
        required=True,
        label='مسؤولو المبيعات المشمولين',
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input agent-select-chk'})
    )
    overwrite_existing = forms.BooleanField(
        required=False,
        initial=True,
        label='تحديث المستهدف إذا كان مسجلاً مسبقاً لنفس الموظف ونفس الفترة',
        widget=forms.CheckboxInput(attrs={**CHK, 'id': 'bulk_overwrite'})
    )
    notes = forms.CharField(
        required=False,
        label='ملاحظات وتوجيهات الخطة',
        widget=forms.Textarea(attrs={**FC, 'rows': 2, 'placeholder': 'توجيهات الإدارة لفريق المبيعات...'})
    )

    def clean(self):
        cleaned_data = super().clean()
        units = cleaned_data.get('target_units_count') or 1
        amount = cleaned_data.get('target_amount')
        avg_price = cleaned_data.get('avg_unit_price')

        if (not amount or amount <= 0) and avg_price and avg_price > 0:
            cleaned_data['target_amount'] = Decimal(str(units)) * Decimal(str(avg_price))
        return cleaned_data


class CommissionPlanForm(forms.ModelForm):
    class Meta:
        model = CommissionPlan
        fields = [
            'name', 'calculation_type', 'default_rate', 'fixed_amount',
            'manager_override_rate', 'is_default', 'is_active', 'notes'
        ]
        widgets = {
            'name': forms.TextInput(attrs={**FC, 'placeholder': 'اسم الخطة (مثال: الخطة القياسية)'}),
            'calculation_type': forms.Select(attrs=FCS),
            'default_rate': forms.NumberInput(attrs={**FC, 'step': '0.01', 'placeholder': '1.50'}),
            'fixed_amount': forms.NumberInput(attrs={**FC, 'placeholder': 'المبلغ الثابت إن وجد'}),
            'manager_override_rate': forms.NumberInput(attrs={**FC, 'step': '0.01', 'placeholder': '0.25'}),
            'is_default': forms.CheckboxInput(attrs=CHK),
            'is_active': forms.CheckboxInput(attrs=CHK),
            'notes': forms.Textarea(attrs={**FC, 'rows': 2}),
        }


class DealCommissionPayForm(forms.Form):
    payment_reference = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={**FC, 'placeholder': 'رقم الشيك أو الحوالة أو سند الصرف'})
    )
    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={**FC, 'rows': 2, 'placeholder': 'ملاحظات الصرف...'})
    )
