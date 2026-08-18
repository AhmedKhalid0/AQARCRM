from django import forms
from .models import ClientRequest, RequestUnitProposal, RequestStatus
from apps.projects.models import Project, UnitType


class CommaDecimalField(forms.DecimalField):
    """Decimal field that automatically strips thousand-separator commas."""
    def to_python(self, value):
        if value is not None and isinstance(value, str):
            value = value.replace(',', '').strip()
            if not value:
                return None
        return super().to_python(value)


class ClientRequestForm(forms.ModelForm):
    budget_min = CommaDecimalField(
        required=False,
        label='الحد الأدنى للميزانية (ج.م)',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': '3,000,000'})
    )
    budget_max = CommaDecimalField(
        required=False,
        label='الحد الأقصى للميزانية (ج.م)',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': '6,500,000'})
    )

    class Meta:
        model = ClientRequest
        fields = [
            'lead', 'preferred_project', 'preferred_unit_type', 'description',
            'budget_min', 'budget_max', 'preferred_area_min', 'preferred_area_max',
            'preferred_location', 'preferred_bedrooms', 'delivery_type',
            'payment_method_preference', 'status', 'notes'
        ]
        widgets = {
            'lead': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'preferred_project': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'preferred_unit_type': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'اكتب تفاصيل ومواصفات الطلب، الغرض (سكني/استثماري)، أو أي شروط خاصة...'}),
            'preferred_area_min': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'step': '0.01', 'placeholder': 'من (م²)'}),
            'preferred_area_max': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'step': '0.01', 'placeholder': 'إلى (م²)'}),
            'preferred_location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: التجمع الخامس، زايد، العاصمة الإدارية...'}),
            'preferred_bedrooms': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'عدد الغرف المطلوبة'}),
            'delivery_type': forms.Select(attrs={'class': 'form-select'}),
            'payment_method_preference': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'ملاحظات داخلية لفريق المبيعات للمتابعة...'}),
        }
        labels = {
            'lead': 'العميل *',
            'status': 'حالة الطلب *',
            'description': 'وصف ومواصفات الطلب بالتفصيل *',
            'preferred_project': 'مشروع محدد (إن وجد)',
            'preferred_unit_type': 'نوع الوحدة المفضل',
            'preferred_location': 'المنطقة / الموقع المفضل',
            'preferred_bedrooms': 'عدد الغرف المطلوب',
            'preferred_area_min': 'أقل مساحة مطلوبة (م²)',
            'preferred_area_max': 'أقصى مساحة مطلوبة (م²)',
            'delivery_type': 'موعد / حالة الاستلام المفضلة',
            'payment_method_preference': 'طريقة الدفع ونظام السداد المفضل',
            'notes': 'ملاحظات داخلية للمتابعة',
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user and not (getattr(user.profile, 'is_manager', False) or getattr(user.profile, 'is_admin', False)):
            # Sales agents can only select their own leads
            from apps.leads.models import Lead
            self.fields['lead'].queryset = Lead.objects.filter(assigned_to=user, is_active=True)


class ProposalFeedbackForm(forms.ModelForm):
    class Meta:
        model = RequestUnitProposal
        fields = ['status', 'client_feedback']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select form-select-sm'}),
            'client_feedback': forms.Textarea(attrs={'class': 'form-control form-control-sm', 'rows': 2, 'placeholder': 'ملاحظات العميل على هذه الوحدة...'}),
        }


class CloseRequestLostForm(forms.Form):
    REASON_CHOICES = [
        ('budget_mismatch', 'عدم توفر ميزانية مناسبة'),
        ('bought_elsewhere', 'العميل اشترى من مكان آخر'),
        ('changed_mind', 'تراجع العميل عن الشراء حالياً'),
        ('specs_unavailable', 'المواصفات المطلوبة غير متوفرة في السوق'),
        ('no_response', 'انقطاع التواصل مع العميل'),
        ('other', 'أسباب أخرى'),
    ]
    reason = forms.ChoiceField(choices=REASON_CHOICES, widget=forms.Select(attrs={'class': 'form-select'}), label='سبب الإلغاء')
    notes = forms.CharField(required=False, widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'تفاصيل إضافية عن سبب عدم إتمام الصفقة...'}), label='ملاحظات وتفاصيل')
