"""
AQAR CRM - Client Portal & Post-Sales Forms
"""
import re
from django import forms
from apps.client_portal.models import (
    ConstructionMilestone, HandoverSession, SnagItem, PostSaleTicket, TicketComment
)
from apps.payments.models import Invoice
from apps.projects.models import Project


class ClientLoginForm(forms.Form):
    """استمارة طلب رمز الدخول برقم الهاتف"""
    phone = forms.CharField(
        max_length=50,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg text-center',
            'placeholder': '010XXXXXXXX / +20XXXXXXXXXX',
            'dir': 'ltr',
            'autocomplete': 'tel',
            'autofocus': 'autofocus'
        }),
        label="رقم الهاتف المسجل بالعقد"
    )

    def clean_phone(self):
        phone = (self.cleaned_data.get('phone') or '').strip()
        digits = re.sub(r'\D', '', phone)
        if len(digits) < 9:
            raise forms.ValidationError("رقم الهاتف غير صحيح. يرجى إدخال رقم مكون من 9 أرقام على الأقل.")
        return phone


class ClientVerifyOTPForm(forms.Form):
    """استمارة إدخال رمز التحقق OTP"""
    phone = forms.CharField(widget=forms.HiddenInput())
    code = forms.CharField(
        max_length=6,
        min_length=4,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg text-center fw-bold fs-2 letter-spacing-lg',
            'placeholder': '• • • • • •',
            'dir': 'ltr',
            'maxlength': '6',
            'autocomplete': 'one-time-code',
            'autofocus': 'autofocus'
        }),
        label="رمز التحقق (OTP)"
    )


class SnagItemForm(forms.ModelForm):
    """استمارة تسجيل ملاحظة فنية أثناء المعاينة"""
    class Meta:
        model = SnagItem
        fields = ['category', 'location', 'description', 'photo']
        widgets = {
            'category': forms.Select(attrs={'class': 'form-select'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: المطبخ، الحمام الرئيسي، غرفة المعيشة'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'اكتب وصفاً دقيقاً للملاحظة أو العيب...'}),
            'photo': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        }


class PostSaleTicketForm(forms.ModelForm):
    """استمارة تقديم تذكرة / طلب خدمة ما بعد البيع من المشتري"""
    class Meta:
        model = PostSaleTicket
        fields = ['invoice', 'ticket_type', 'subject', 'description', 'attachment', 'priority']
        widgets = {
            'invoice': forms.Select(attrs={'class': 'form-select'}),
            'ticket_type': forms.Select(attrs={'class': 'form-select'}),
            'subject': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'عنوان مختصر للطلب...'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'تفاصيل الطلب أو المشكلة...'}),
            'attachment': forms.FileInput(attrs={'class': 'form-control'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, client_account=None, **kwargs):
        super().__init__(*args, **kwargs)
        if client_account:
            # Only list invoices belonging to this client
            self.fields['invoice'].queryset = Invoice.objects.filter(lead=client_account.lead).select_related('unit')
            self.fields['invoice'].empty_label = "عام (غير مرتبطة بوحدة محددة)"
            self.fields['invoice'].required = False


class TicketCommentForm(forms.ModelForm):
    """استمارة إضافة رد أو استفسار على التذكرة"""
    class Meta:
        model = TicketComment
        fields = ['message', 'attachment']
        widgets = {
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'اكتب ردك أو تعليقك هنا...'}),
            'attachment': forms.FileInput(attrs={'class': 'form-control'}),
        }


class ConstructionMilestoneForm(forms.ModelForm):
    """استمارة إضافة وتعديل مرحلة إنشائية بالـ CRM"""
    class Meta:
        model = ConstructionMilestone
        fields = ['project', 'title', 'description', 'completion_percentage', 'milestone_date', 'cover_image', 'is_published']
        widgets = {
            'project': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'مثال: الانتهاء من صب الأساسات والهيكل الخرساني'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'تفاصيل الأعمال المنجزة والجدول الزمني...'}),
            'completion_percentage': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'max': 100}),
            'milestone_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'cover_image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'is_published': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class CRMSnagResolutionForm(forms.ModelForm):
    """استمارة اعتماد وحل الملاحظة الفنية من مهندس الشركة"""
    class Meta:
        model = SnagItem
        fields = ['status', 'resolution_notes', 'resolved_photo']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'resolution_notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'تفاصيل الإصلاح والمعالجة الفنية...'}),
            'resolved_photo': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        }


class CRMTicketActionForm(forms.ModelForm):
    """استمارة تحديث حالة وإسناد التذكرة من موظف خدمة العملاء"""
    class Meta:
        model = PostSaleTicket
        fields = ['status', 'assigned_to', 'priority']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'assigned_to': forms.Select(attrs={'class': 'form-select'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
        }
