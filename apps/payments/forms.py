"""Payments Forms — Invoice creation, installment management."""
from django import forms
from django.utils import timezone
from decimal import Decimal
from .models import (
    Invoice, Installment, InstallmentPayment, PaymentPlanTemplate,
    Payment, PaymentType, PaymentStatus,
)
from apps.leads.models import Lead
from apps.projects.models import Unit


class InvoiceCreateForm(forms.ModelForm):
    """نموذج إنشاء فاتورة جديدة"""

    payment_method_choice = forms.ChoiceField(
        choices=[
            ('cash', 'كاش (دفعة واحدة)'),
            ('template', 'قالب سداد جاهز'),
            ('manual', 'إدخال يدوي'),
        ],
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
        label='طريقة السداد',
        initial='template',
    )

    class Meta:
        model = Invoice
        fields = ['lead', 'unit', 'contract_date', 'unit_price', 'discount_type', 'discount_value', 'total_amount', 'payment_plan', 'status', 'notes']
        widgets = {
            'lead': forms.Select(attrs={'class': 'form-select searchable-select', 'id': 'id_lead'}),
            'unit': forms.Select(attrs={'class': 'form-select searchable-select', 'id': 'id_unit'}),
            'contract_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date', 'id': 'id_contract_date'}),
            'unit_price': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '1', 'dir': 'ltr', 'id': 'id_unit_price'
            }),
            'discount_type': forms.Select(attrs={'class': 'form-select', 'id': 'id_discount_type'}),
            'discount_value': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '1', 'dir': 'ltr', 'id': 'id_discount_value'
            }),
            'total_amount': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '1', 'dir': 'ltr', 'id': 'id_total_amount', 'readonly': 'readonly'
            }),
            'payment_plan': forms.Select(attrs={'class': 'form-select searchable-select', 'id': 'id_payment_plan'}),
            'status': forms.Select(attrs={'class': 'form-select', 'id': 'id_status'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if not self.is_bound and not self.initial.get('contract_date'):
            self.fields['contract_date'].initial = timezone.now().date()

        # Only show active leads with broker select_related
        if user and not getattr(user.profile, 'is_manager', False) and not getattr(user.profile, 'is_admin', False):
            self.fields['lead'].queryset = Lead.objects.filter(assigned_to=user, is_active=True).select_related('broker')
        else:
            self.fields['lead'].queryset = Lead.objects.filter(is_active=True).select_related('broker')

        self.fields['lead'].label_from_instance = lambda obj: f"{obj.full_name}" + (f" ({obj.phone})" if obj.phone else "") + (f" [وسيط: {obj.broker.name}]" if obj.broker else "")

        # Only show available units (plus the currently selected unit if provided via initial or POST)
        from django.db.models import Q
        unit_id = self.data.get('unit') if self.is_bound else self.initial.get('unit')
        
        unit_query = Q(is_active=True, status__name='Available')
        if unit_id:
            unit_query = unit_query | Q(pk=unit_id)
            
        self.fields['unit'].queryset = Unit.objects.filter(
            unit_query
        ).select_related('project', 'unit_type')

        # Payment plan templates — initially show all, filtered by JS when unit is selected
        self.fields['payment_plan'].queryset = PaymentPlanTemplate.objects.filter(is_active=True)
        self.fields['payment_plan'].required = False
        self.fields['discount_value'].initial = 0

    def clean(self):
        cleaned = super().clean()
        unit_price = cleaned.get('unit_price', Decimal('0'))
        discount_type = cleaned.get('discount_type', 'fixed')
        discount_value = cleaned.get('discount_value', Decimal('0'))

        if discount_type == 'percentage' and discount_value > 100:
            self.add_error('discount_value', 'نسبة الخصم لا يمكن أن تتجاوز 100%')

        # Calculate total
        if discount_type == 'percentage':
            discount_amount = unit_price * discount_value / Decimal('100')
        else:
            discount_amount = discount_value

        total = unit_price - discount_amount
        if total <= 0:
            self.add_error('discount_value', 'الخصم أكبر من سعر الوحدة')

        cleaned['total_amount'] = total
        return cleaned


class RecordPaymentForm(forms.ModelForm):
    """نموذج تسجيل دفعة على قسط"""

    class Meta:
        model = InstallmentPayment
        fields = ['amount', 'payment_method', 'payment_date', 'receipt_number', 'notes']
        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'form-control', 'step': '0.01', 'dir': 'ltr', 'id': 'id_pay_amount'
            }),
            'payment_method': forms.Select(
                choices=[
                    ('كاش', 'كاش'), ('تحويل بنكي', 'تحويل بنكي'),
                    ('شيك', 'شيك'), ('كريدت كارد', 'كريدت كارد'),
                ],
                attrs={'class': 'form-select'}
            ),
            'payment_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'receipt_number': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        self.installment = kwargs.pop('installment', None)
        super().__init__(*args, **kwargs)
        # Default payment date to today
        if not self.initial.get('payment_date'):
            from django.utils import timezone
            self.initial['payment_date'] = timezone.now().date()
        if self.installment:
            self.fields['amount'].widget.attrs['max'] = str(self.installment.total_remaining)
            self.fields['amount'].widget.attrs['placeholder'] = f'الحد الأقصى: {self.installment.total_remaining}'

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount <= 0:
            raise forms.ValidationError('المبلغ يجب أن يكون أكبر من صفر')
        if self.installment and amount > self.installment.total_remaining:
            raise forms.ValidationError(f'المبلغ أكبر من المتبقي ({self.installment.total_remaining})')
        return amount


class CashSettlementForm(forms.Form):
    """نموذج تسوية كاش — دفع كل الأقساط المتبقية بخصم"""
    discount_type = forms.ChoiceField(
        choices=[('percentage', 'نسبة مئوية'), ('fixed', 'مبلغ ثابت')],
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='نوع الخصم',
        initial='percentage',
    )
    discount_value = forms.DecimalField(
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'dir': 'ltr'}),
        label='قيمة الخصم',
        initial=0,
    )
    payment_method = forms.ChoiceField(
        choices=[
            ('كاش', 'كاش'), ('تحويل بنكي', 'تحويل بنكي'),
            ('شيك', 'شيك'), ('كريدت كارد', 'كريدت كارد'),
        ],
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='طريقة الدفع',
    )
    payment_date = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        label='تاريخ الدفع',
    )
    receipt_number = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
        label='رقم الإيصال',
        required=False,
    )
    notes = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        label='ملاحظات',
        required=False,
    )


class TransferInvoiceForm(forms.Form):
    """نموذج التنازل عن فاتورة لعميل آخر"""
    new_lead = forms.ModelChoiceField(
        queryset=Lead.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': 'form-select searchable-select'}),
        label='العميل الجديد',
    )
    notes = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        label='ملاحظات التنازل',
        required=False,
    )


class ManualInstallmentForm(forms.Form):
    """نموذج إضافة قسط يدوي"""
    label = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: قسط 1'}),
        label='وصف القسط',
    )
    amount = forms.DecimalField(
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'dir': 'ltr'}),
        label='المبلغ',
    )
    due_date = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        label='تاريخ الاستحقاق',
    )


# Legacy form — kept for backward compat
class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = [
            'title', 'lead', 'unit', 'amount', 'payment_type', 'payment_method',
            'due_date', 'paid_date', 'status', 'receipt_number', 'notes'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'lead': forms.Select(attrs={'class': 'form-select'}),
            'unit': forms.Select(attrs={'class': 'form-select'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'dir': 'ltr'}),
            'payment_type': forms.Select(attrs={'class': 'form-select'}),
            'payment_method': forms.TextInput(attrs={'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'paid_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'receipt_number': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        self.fields['payment_type'].queryset = PaymentType.objects.filter(is_active=True)
        self.fields['status'].queryset = PaymentStatus.objects.filter(is_active=True)
        if user and not getattr(user.profile, 'is_manager', False) and not getattr(user.profile, 'is_admin', False):
            self.fields['lead'].queryset = Lead.objects.filter(assigned_to=user, is_active=True)


from .models import ContractAttachment

class ContractAttachmentForm(forms.ModelForm):
    class Meta:
        model = ContractAttachment
        fields = ['title', 'file']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'وصف المرفق (مثال: إيصال تحويل)'}),
            'file': forms.FileInput(attrs={'class': 'form-control'}),
        }


class InvoiceEditStatusForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


from django.forms import modelformset_factory

class InstallmentEditForm(forms.ModelForm):
    class Meta:
        model = Installment
        fields = ['label', 'amount', 'due_date', 'status']
        widgets = {
            'label': forms.TextInput(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '1', 'dir': 'ltr'}),
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

InstallmentFormSet = modelformset_factory(
    Installment,
    form=InstallmentEditForm,
    extra=0,
    can_delete=True
)
