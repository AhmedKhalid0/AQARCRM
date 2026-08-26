"""
Projects Forms
"""
from django import forms
from .models import (
    Project, Unit, UnitType, UnitStatus,
    ProjectLaunch, ProjectMilestone, MilestoneProgressUpdate
)


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'location', 'description', 'developer',
                  'is_own_project', 'logo']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'location': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'developer': forms.TextInput(attrs={'class': 'form-control'}),
            'is_own_project': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'logo': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'name': 'اسم المشروع',
            'location': 'الموقع',
            'description': 'الوصف',
            'developer': 'المطور العقاري',
            'is_own_project': 'مشروع الشركة',
            'logo': 'شعار المشروع',
        }


class CommaDecimalField(forms.DecimalField):
    """Decimal field that automatically strips thousand-separator commas."""
    def to_python(self, value):
        if value is not None and isinstance(value, str):
            value = value.replace(',', '').strip()
            if not value:
                return None
        return super().to_python(value)


class UnitForm(forms.ModelForm):
    price = CommaDecimalField(
        required=True,
        label='السعر الإجمالي (ج.م)',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': 'مثال: 5,000,000'})
    )

    def __init__(self, *args, **kwargs):
        project = kwargs.pop('project', None)
        super().__init__(*args, **kwargs)
        if project:
            self.fields['launch'].queryset = ProjectLaunch.objects.filter(project=project)
        elif self.instance and self.instance.pk and self.instance.project:
            self.fields['launch'].queryset = ProjectLaunch.objects.filter(project=self.instance.project)

    class Meta:
        model = Unit
        fields = ['unit_number', 'building', 'unit_type', 'status', 'launch', 'area', 'price',
                  'bedrooms', 'bathrooms', 'floor', 'view', 'description']
        widgets = {
            'unit_number': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'مثال: A-102'}),
            'building': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: عمارة A1 / بلوك 4'}),
            'unit_type': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'status': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'launch': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'area': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'step': '0.01', 'placeholder': 'المساحة بالمتر المربع'}),
            'bedrooms': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'عدد الغرف'}),
            'bathrooms': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'عدد الحمامات'}),
            'floor': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'مثال: الأول / 3'}),
            'view': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: إطلالة على الحديقة'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'تفاصيل وملاحظات إضافية...'}),
        }
        labels = {
            'unit_number': 'رقم الوحدة *',
            'building': 'العمارة / البلوك',
            'unit_type': 'نوع الوحدة *',
            'status': 'الحالة *',
            'launch': 'الطرح / مرحلة البيع',
            'area': 'المساحة (م²) *',
            'price': 'السعر *',
            'bedrooms': 'غرف النوم',
            'bathrooms': 'الحمامات',
            'floor': 'الطابق',
            'view': 'الإطلالة',
            'description': 'الوصف',
        }


class UnitGeneralForm(forms.ModelForm):
    price = CommaDecimalField(
        required=True,
        label='السعر الإجمالي (ج.م)',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': 'مثال: 5,000,000'})
    )

    class Meta:
        model = Unit
        fields = ['project', 'unit_number', 'building', 'unit_type', 'status', 'launch', 'area', 'price',
                  'bedrooms', 'bathrooms', 'floor', 'view', 'description']
        widgets = {
            'project': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'unit_number': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'مثال: A-102'}),
            'building': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: عمارة A1 / بلوك 4'}),
            'unit_type': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'status': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'launch': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'area': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'step': '0.01', 'placeholder': 'المساحة بالمتر المربع'}),
            'bedrooms': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'عدد الغرف'}),
            'bathrooms': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'عدد الحمامات'}),
            'floor': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'مثال: الأول / 3'}),
            'view': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: إطلالة على الحديقة'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'تفاصيل وملاحظات إضافية...'}),
        }
        labels = {
            'project': 'المشروع العقاري *',
            'unit_number': 'رقم الوحدة *',
            'building': 'العمارة / البلوك',
            'unit_type': 'نوع الوحدة *',
            'status': 'الحالة *',
            'launch': 'الطرح / مرحلة البيع',
            'area': 'المساحة (م²) *',
            'price': 'السعر *',
            'bedrooms': 'غرف النوم',
            'bathrooms': 'الحمامات',
            'floor': 'الطابق',
            'view': 'الإطلالة',
            'description': 'الوصف',
        }


class UnitResaleForm(forms.ModelForm):
    """استمارة طرح أو تعديل بيانات إعادة البيع للوحدة (Resale)"""
    original_contract_price = CommaDecimalField(
        required=False,
        label='سعر الشراء الأصلي في العقد',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': 'سعر الشراء الأصلي'})
    )
    paid_amount_to_developer = CommaDecimalField(
        required=True,
        label='المبلغ المدفوع للمطور حتى الآن',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': 'المبلغ المدفوع للمطور'})
    )
    over_price = CommaDecimalField(
        required=True,
        label='قيمة الأوفر المطلوب (المكسب)',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': 'المكسب أو الأوفر المطلوب'})
    )
    remaining_installments_amount = CommaDecimalField(
        required=False,
        label='المتبقي من أقساط للشركة المطورة',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': 'إجمالي الأقساط المتبقية'})
    )
    commission_amount = CommaDecimalField(
        required=False,
        label='عمولة الشركة المقررة',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': 'قيمة العمولة'})
    )

    class Meta:
        model = Unit
        fields = [
            'resale_owner_name',
            'resale_owner_phone',
            'resale_owner_client',
            'original_contract_price',
            'paid_amount_to_developer',
            'over_price',
            'remaining_installments_amount',
            'maintenance_deposit_status',
            'commission_amount',
        ]
        widgets = {
            'resale_owner_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم مالك الوحدة'}),
            'resale_owner_phone': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': '01xxxxxxxxx'}),
            'resale_owner_client': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'maintenance_deposit_status': forms.Select(attrs={'class': 'form-select'}),
        }
        labels = {
            'resale_owner_name': 'اسم المالك الحالي',
            'resale_owner_phone': 'رقم هاتف المالك',
            'resale_owner_client': 'العميل المالك المسجل بالنظام (اختياري)',
            'maintenance_deposit_status': 'موقف وديعة الصيانة',
        }


class QuickReservationForm(forms.Form):
    """استمارة الحجز الفوري للوحدة"""
    from apps.leads.models import Lead
    client = forms.ModelChoiceField(
        queryset=Lead.objects.filter(is_active=True).order_by('full_name'),
        required=True,
        label='العميل المراد الحجز له',
        widget=forms.Select(attrs={'class': 'form-select searchable-select'})
    )
    reservation_deposit = forms.DecimalField(
        required=False,
        label='مبلغ جدية الحجز (ج.م)',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'placeholder': 'مثال: 50000'})
    )
    reservation_days = forms.IntegerField(
        initial=7,
        label='مدة سريان الحجز (بالأيام)',
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '7'})
    )
    notes = forms.CharField(
        required=False,
        label='ملاحظات الحجز',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'أي تفاصيل أو شروط خاصة بالحجز'})
    )


class ProjectLaunchForm(forms.ModelForm):
    target_sales_revenue = CommaDecimalField(
        required=False,
        label='المبيعات المستهدفة للطرح (ج.م)',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': 'مثال: 50,000,000'})
    )

    class Meta:
        model = ProjectLaunch
        fields = [
            'name', 'code', 'launch_date', 'end_date', 'status',
            'target_sales_revenue', 'pricing_terms', 'notes'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: الطرح الأول - المرحلة الافتتاحية'}),
            'code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: PH-01'}),
            'launch_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'pricing_terms': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'شروط ونظم السداد الخاصة بهذا الطرح...'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'أي تفاصيل تسويقية أو ملاحظات...'}),
        }
        labels = {
            'name': 'اسم الطرح / المرحلة *',
            'code': 'كود الطرح',
            'launch_date': 'تاريخ فتح البيع *',
            'end_date': 'تاريخ انتهاء الطرح',
            'status': 'حالة الطرح *',
            'pricing_terms': 'شروط وتسهيلات السداد',
            'notes': 'ملاحظات',
        }


class ProjectMilestoneForm(forms.ModelForm):
    class Meta:
        model = ProjectMilestone
        fields = [
            'title', 'description', 'order', 'target_start_date',
            'target_completion_date', 'actual_completion_date',
            'progress_percentage', 'weight_percentage', 'status',
            'contractor_name', 'featured_image'
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: أعمال الحفر والأساسات الخرسانية'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'وصف الأعمال والمواصفات المشمولة...'}),
            'order': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'target_start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'target_completion_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'actual_completion_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'progress_percentage': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100, 'placeholder': '0 - 100'}),
            'weight_percentage': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100, 'placeholder': 'وزن المرحلة من الإجمالي %'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'contractor_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'اسم المقاول / الشركة المنفذة'}),
            'featured_image': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'title': 'اسم مرحلة التنفيذ *',
            'description': 'الوصف والملاحظات الفنية',
            'order': 'ترتيب المرحلة',
            'target_start_date': 'تاريخ البدء المستهدف',
            'target_completion_date': 'تاريخ الانتهاء المخطط',
            'actual_completion_date': 'تاريخ الانتهاء الفعلي',
            'progress_percentage': 'نسبة الإنجاز (%)',
            'weight_percentage': 'الوزن النسبي (%)',
            'status': 'الحالة *',
            'contractor_name': 'المقاول المنفذ',
            'featured_image': 'صورة توثيق الإنجاز',
        }


class MilestoneProgressUpdateForm(forms.ModelForm):
    class Meta:
        model = MilestoneProgressUpdate
        fields = ['progress_percentage', 'notes', 'photo']
        widgets = {
            'progress_percentage': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100, 'placeholder': 'نسبة الإنجاز الحالية 0 - 100%'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'تقرير الأعمال المنفذة وملاحظات الموقع...'}),
            'photo': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'progress_percentage': 'نسبة الإنجاز بعد هذا التحديث (%) *',
            'notes': 'تقرير المتابعة الميداني *',
            'photo': 'صورة حية من الموقع للتوثيق',
        }


class ProjectPaymentPlanForm(forms.ModelForm):
    down_payment_value = CommaDecimalField(
        required=True,
        label='قيمة أو نسبة المقدم *',
        widget=forms.TextInput(attrs={'class': 'form-control numeric-format', 'dir': 'ltr', 'placeholder': 'مثال: 10 أو 500,000'})
    )

    class Meta:
        from apps.payments.models import PaymentPlanTemplate
        model = PaymentPlanTemplate
        fields = [
            'name_ar', 'name', 'down_payment_type', 'down_payment_value',
            'num_installments', 'installment_interval_months',
            'interest_type', 'interest_rate',
            'late_penalty_type', 'late_penalty_value', 'late_penalty_grace_days',
            'is_active'
        ]
        widgets = {
            'name_ar': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: تقسيط 5 سنوات — 10% مقدم', 'required': True}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional English name (e.g. 5-Year Plan)'}),
            'down_payment_type': forms.Select(attrs={'class': 'form-select'}),
            'num_installments': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'placeholder': 'عدد الأقساط (مثلاً: 20)'}),
            'installment_interval_months': forms.Select(
                choices=[
                    (1, 'شهري (كل شهر)'),
                    (3, 'ربع سنوي (كل 3 أشهر)'),
                    (6, 'نصف سنوي (كل 6 أشهر)'),
                    (12, 'سنوي (كل سنة)'),
                ],
                attrs={'class': 'form-select'}
            ),
            'interest_type': forms.Select(attrs={'class': 'form-select'}),
            'interest_rate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'min': '0', 'placeholder': '0'}),
            'late_penalty_type': forms.Select(attrs={'class': 'form-select'}),
            'late_penalty_value': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1', 'min': '0', 'placeholder': '0'}),
            'late_penalty_grace_days': forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'placeholder': '7'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'name_ar': 'اسم خطة السداد (بالعربية) *',
            'name': 'الاسم بالإنجليزية (اختياري)',
            'down_payment_type': 'نوع المقدم *',
            'down_payment_value': 'قيمة أو نسبة المقدم *',
            'num_installments': 'عدد الأقساط *',
            'installment_interval_months': 'دورية الأقساط *',
            'interest_type': 'نوع الفائدة / الزيادة',
            'interest_rate': 'نسبة الفائدة %',
            'late_penalty_type': 'نوع غرامة التأخير',
            'late_penalty_value': 'قيمة غرامة التأخير',
            'late_penalty_grace_days': 'فترة السماح (بالأيام)',
            'is_active': 'خطة نشطة ومتاحة للاستخدام',
        }


