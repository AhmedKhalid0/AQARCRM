import uuid
from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.db.models import Sum


BROKER_COMMISSION_STATUS_CHOICES = [
    ('pending', 'قيد المراجعة والاعتماد'),
    ('approved', 'معتمدة وجاهزة للصرف'),
    ('paid', 'تم الصرف'),
    ('rejected', 'ملغاة / مرفوضة'),
]


BROKER_COMPANY_POLICY_CHOICES = [
    ('system_default', 'حسب الإعداد الافتراضي للنظام'),
    ('first_deal_only', 'البيعة الأولى فقط لكل عميل (First Deal Per Client Only)'),
    ('all_deals', 'كافة بيعات العميل مدى الحياة (All Deals For Client / Lifetime)'),
]


class BrokerCompany(models.Model):
    """شركة بروكر أو مسوق عقاري خارجي شريك"""
    name = models.CharField(max_length=200, verbose_name='اسم شركة البروكر / المسوق')
    contact_person = models.CharField(max_length=150, verbose_name='اسم مسؤول التواصل')
    phone = models.CharField(max_length=20, verbose_name='رقم الهاتف')
    whatsapp = models.CharField(max_length=20, blank=True, verbose_name='رقم الواتساب')
    email = models.EmailField(blank=True, verbose_name='البريد الإلكتروني')
    commercial_registration = models.CharField(max_length=100, blank=True, verbose_name='السجل التجاري / البطاقة الضريبية')
    default_commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('2.50'),
        verbose_name='نسبة العمولة الافتراضية %',
        help_text='مثال: 2.5 تعني 2.5% من إجمالي قيمة العقد'
    )
    commission_policy = models.CharField(
        max_length=30,
        choices=BROKER_COMPANY_POLICY_CHOICES,
        default='system_default',
        blank=True,
        verbose_name='سياسة استحقاق العمولة',
        help_text='تحديد ما إذا كانت العمولة تُحتسب على أول بيعة فقط للعميل أم على كافة البيعات اللاحقة'
    )
    access_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        verbose_name='رمز الوصول لبوابة الوحدات الحية'
    )
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    notes = models.TextField(blank=True, verbose_name='ملاحظات وشروط التعاقد')
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_brokers', verbose_name='أضيف بواسطة'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'شركة بروكر'
        verbose_name_plural = 'شركات البروكرز والمسوقين'
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.contact_person})'

    def get_effective_policy(self):
        """إرجاع السياسة الفعلية المطبقة على هذه الشركة (حسب تخصيص الشركة أو الإعداد العام للنظام)"""
        if self.commission_policy and self.commission_policy != 'system_default':
            return self.commission_policy
        from apps.settings_app.models import SystemSettings
        return SystemSettings.get_settings().broker_commission_policy

    @property
    def effective_policy_display_ar(self):
        """اسم السياسة المطبقة بالعربية"""
        policy = self.get_effective_policy()
        if policy == 'first_deal_only':
            return 'البيعة الأولى فقط لكل عميل'
        return 'كافة بيعات العميل (مدى الحياة)'


    @property
    def total_sales_volume(self):
        """إجمالي حجم المبيعات المحققة عبر هذه الشركة"""
        from apps.payments.models import Invoice
        total = Invoice.objects.filter(
            lead__broker=self,
            status__in=['active', 'completed']
        ).aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0')
        return total

    @property
    def deals_count(self):
        """عدد الصفقات والعقود المغلقة بنجاح"""
        from apps.payments.models import Invoice
        return Invoice.objects.filter(
            lead__broker=self,
            status__in=['active', 'completed']
        ).count()

    @property
    def total_earned_commissions(self):
        """إجمالي العمولات المستحقة لشركة البروكر"""
        total = self.commissions.filter(
            status__in=['approved', 'paid']
        ).aggregate(Sum('commission_amount'))['commission_amount__sum'] or Decimal('0')
        return total

    @property
    def total_leads_count(self):
        """إجمالي عدد العملاء المحالين من هذه الشركة"""
        return self.leads.count()


class BrokerCommission(models.Model):
    """سجل استحقاق عمولة شركة البروكر عن صفقة بيع"""
    broker = models.ForeignKey(
        BrokerCompany, on_delete=models.CASCADE,
        related_name='commissions', verbose_name='شركة البروكر'
    )
    invoice = models.ForeignKey(
        'payments.Invoice', on_delete=models.CASCADE,
        related_name='broker_commissions', verbose_name='العقد / الفاتورة'
    )
    deal_amount = models.DecimalField(max_digits=14, decimal_places=0, verbose_name='قيمة العقد / الصفقة')
    commission_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('2.50'),
        verbose_name='نسبة عمولة البروكر %'
    )
    commission_amount = models.DecimalField(
        max_digits=14, decimal_places=0, default=Decimal('0'),
        verbose_name='مبلغ العمولة المستحقة (ج.م)'
    )
    status = models.CharField(
        max_length=20,
        choices=BROKER_COMMISSION_STATUS_CHOICES,
        default='pending',
        verbose_name='حالة العمولة'
    )
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_broker_commissions', verbose_name='تم الاعتماد بواسطة'
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الاعتماد')
    paid_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='paid_broker_commissions', verbose_name='تم الصرف بواسطة'
    )
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الصرف')
    payment_reference = models.CharField(max_length=100, blank=True, verbose_name='رقم سند / إيصال / شيك الصرف')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'عمولة بروكر'
        verbose_name_plural = 'عمولات شركات البروكرز'
        ordering = ['-created_at']

    def __str__(self):
        return f'عمولة {self.broker.name} - عقد #{self.invoice.invoice_number} ({self.get_status_display()})'
