from django import forms
from django.utils import timezone
from .models import Cheque, ChequePortfolio
from apps.payments.models import Invoice, Installment


class ChequeBatchGenerateForm(forms.Form):
    """نموذج توليد دفتر شيكات متسلسل للأقساط"""
    starting_number = forms.CharField(
        max_length=50,
        label='رقم بداية الشيكات',
        widget=forms.TextInput(attrs={'class': 'form-control font-monospace', 'placeholder': 'مثال: 100501'})
    )
    bank_name = forms.CharField(
        max_length=150,
        label='البنك المسحوب عليه',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: البنك التجاري الدولي CIB'})
    )
    branch = forms.CharField(
        max_length=100,
        required=False,
        label='الفرع',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: فرع القاهرة الجديدة'})
    )
    drawer_name = forms.CharField(
        max_length=200,
        required=False,
        label='اسم الساحب (صاحب الشيك)',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'يترك فارغاً لاستخدام اسم العميل بالعقد'})
    )
    drawer_account_no = forms.CharField(
        max_length=100,
        required=False,
        label='رقم حساب الساحب (اختياري)',
        widget=forms.TextInput(attrs={'class': 'form-control font-monospace', 'placeholder': 'رقم الحساب البنكي'})
    )


class ChequeForm(forms.ModelForm):
    class Meta:
        model = Cheque
        fields = [
            'cheque_number',
            'invoice',
            'installment',
            'bank_name',
            'branch',
            'drawer_name',
            'drawer_account_no',
            'amount',
            'due_date',
            'status',
            'notes',
            'cheque_image'
        ]
        widgets = {
            'cheque_number': forms.TextInput(attrs={'class': 'form-control font-monospace'}),
            'invoice': forms.Select(attrs={'class': 'form-select'}),
            'installment': forms.Select(attrs={'class': 'form-select'}),
            'bank_name': forms.TextInput(attrs={'class': 'form-control'}),
            'branch': forms.TextInput(attrs={'class': 'form-control'}),
            'drawer_name': forms.TextInput(attrs={'class': 'form-control'}),
            'drawer_account_no': forms.TextInput(attrs={'class': 'form-control font-monospace'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'cheque_image': forms.FileInput(attrs={'class': 'form-control'}),
        }


from django.contrib.auth.models import User


class ChequePortfolioForm(forms.ModelForm):
    class Meta:
        model = ChequePortfolio
        fields = [
            'depositing_bank',
            'bank_account_number',
            'submission_date',
            'delivered_by',
            'bank_receiver_name',
            'bank_slip_attachment',
            'notes'
        ]
        widgets = {
            'depositing_bank': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: البنك الأهلي المصري'}),
            'bank_account_number': forms.TextInput(attrs={'class': 'form-control font-monospace', 'placeholder': 'رقم حساب الشركة المودع به'}),
            'submission_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'delivered_by': forms.Select(attrs={'class': 'form-select'}),
            'bank_receiver_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم موظف البنك المستلم'}),
            'bank_slip_attachment': forms.FileInput(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'أي ملاحظات إضافية'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'delivered_by' in self.fields:
            self.fields['delivered_by'].empty_label = '--- اختر المندوب / الموظف المسلّم ---'
            self.fields['delivered_by'].queryset = User.objects.filter(
                is_active=True
            ).select_related('profile__role').order_by('first_name', 'last_name', 'username')
            
            def format_delegate_label(u):
                full_name = u.get_full_name().strip()
                role = getattr(getattr(u, 'profile', None), 'role', None)
                role_label = f" ({role.name_ar})" if role else ""
                if full_name:
                    return f"{full_name}{role_label}"
                return f"{u.username}{role_label}"

            self.fields['delivered_by'].label_from_instance = format_delegate_label


class ChequeCollectForm(forms.Form):
    collection_date = forms.DateField(
        initial=timezone.now,
        label='تاريخ التحصيل الفعلي',
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    notes = forms.CharField(
        required=False,
        label='ملاحظات التحصيل',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'مثال: تم إيداع القيمة بحساب CIB'})
    )


class ChequeBounceForm(forms.Form):
    BOUNCE_REASON_CHOICES = [
        ('عدم كفاية الرصيد', 'عدم كفاية الرصيد (Insufficient Funds)'),
        ('عدم مطابقة التوقيع', 'عدم مطابقة التوقيع (Signature Mismatch)'),
        ('أمر إيقاف صرف', 'أمر إيقاف صرف من الساحب (Stop Payment)'),
        ('خطأ في كتابة المبلغ تفقيطاً', 'خطأ في كتابة المبلغ تفقيطاً'),
        ('تاريخ الشيك ملغي أو غير صالح', 'تاريخ الشيك ملغي أو غير صالح'),
        ('الحساب مغلق أو مجمد', 'الحساب مغلق أو مجمد'),
        ('أخرى', 'سبب آخر (اكتب في الملاحظات)'),
    ]
    bounce_reason = forms.ChoiceField(
        choices=BOUNCE_REASON_CHOICES,
        label='سبب ارتداد الشيك',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    bounce_date = forms.DateField(
        initial=timezone.now,
        label='تاريخ الارتداد / الرفض',
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    notes = forms.CharField(
        required=False,
        label='تفاصيل إضافية',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2})
    )


class ChequeReplaceForm(forms.Form):
    new_cheque_number = forms.CharField(
        max_length=50,
        label='رقم الشيك الجديد البديل',
        widget=forms.TextInput(attrs={'class': 'form-control font-monospace', 'placeholder': 'رقم الشيك الجديد'})
    )
    new_bank_name = forms.CharField(
        max_length=150,
        label='اسم البنك المسحوب عليه',
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    new_branch = forms.CharField(
        max_length=100,
        required=False,
        label='الفرع',
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    new_drawer_name = forms.CharField(
        max_length=200,
        required=False,
        label='اسم الساحب',
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    new_due_date = forms.DateField(
        label='تاريخ الاستحقاق الجديد',
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    notes = forms.CharField(
        required=False,
        label='سبب الاستبدال وملاحظات',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2})
    )
