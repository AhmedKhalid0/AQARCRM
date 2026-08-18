from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


PERIOD_CHOICES = [
    ('monthly', 'شهري'),
    ('quarterly', 'ربع سنوي'),
    ('yearly', 'سنوي'),
]

CALCULATION_TYPE_CHOICES = [
    ('percentage', 'نسبة مئوية من قيمة العقد %'),
    ('fixed', 'مبلغ ثابت لكل وحدة'),
    ('tiered', 'شرائح تصاعدية حسب تحقيق التارجت'),
]

COMMISSION_STATUS_CHOICES = [
    ('pending', 'قيد المراجعة والاعتماد'),
    ('approved', 'معتمدة وجاهزة للصرف'),
    ('paid', 'تم الصرف'),
    ('rejected', 'ملغاة / مرفوضة'),
]


class CommissionPlan(models.Model):
    """خطة وسياسة احتساب العمولات"""
    name = models.CharField(max_length=150, verbose_name='اسم الخطة')
    calculation_type = models.CharField(
        max_length=20,
        choices=CALCULATION_TYPE_CHOICES,
        default='percentage',
        verbose_name='طريقة الاحتساب'
    )
    default_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('1.50'),
        verbose_name='نسبة عمولة البائع %',
        help_text='مثال: 1.5 تعني 1.5% من إجمالي قيمة العقد'
    )
    fixed_amount = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        default=Decimal('0'),
        verbose_name='المبلغ الثابت (ج.م)',
        help_text='في حال اختيار طريقة المبلغ الثابت'
    )
    manager_override_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.25'),
        verbose_name='نسبة إشراف مدير الفريق %',
        help_text='عمولة إشراف لمدير المبيعات / Team Leader'
    )
    is_default = models.BooleanField(default=False, verbose_name='الخطة الافتراضية للنظام')
    is_active = models.BooleanField(default=True, verbose_name='نشطة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات وشروط الخطة')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'خطة عمولات'
        verbose_name_plural = 'خطط وقواعد العمولات'
        ordering = ['-is_default', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.is_default:
            CommissionPlan.objects.filter(is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)

    @classmethod
    def get_default_plan(cls):
        plan = cls.objects.filter(is_default=True, is_active=True).first()
        if not plan:
            plan = cls.objects.filter(is_active=True).first()
        if not plan:
            plan = cls.objects.create(
                name='الخطة القياسية لمستشاري المبيعات (1.5%)',
                calculation_type='percentage',
                default_rate=Decimal('1.50'),
                manager_override_rate=Decimal('0.25'),
                is_default=True,
                is_active=True
            )
        return plan


class CommissionTier(models.Model):
    """شرائح العمولات التصاعدية وفق نسبة إنجاز التارجت"""
    plan = models.ForeignKey(CommissionPlan, on_delete=models.CASCADE, related_name='tiers', verbose_name='خطة العمولة')
    min_achievement_percent = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal('0.0'), verbose_name='من نسبة تحقيق %')
    max_achievement_percent = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal('100.0'), verbose_name='إلى نسبة تحقيق %')
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, verbose_name='نسبة العمولة المطبقة %')

    class Meta:
        verbose_name = 'شريحة عمولة'
        verbose_name_plural = 'شرائح العمولات التصاعدية'
        ordering = ['min_achievement_percent']

    def __str__(self):
        return f'{self.plan.name}: {self.min_achievement_percent}% - {self.max_achievement_percent}% ➔ {self.commission_rate}%'


class SalesTarget(models.Model):
    """المستهدف البيعي لمسؤول المبيعات أو مدير الفريق"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sales_targets', verbose_name='الموظف / مسؤول المبيعات')
    period_type = models.CharField(max_length=20, choices=PERIOD_CHOICES, default='monthly', verbose_name='نوع الفترة')
    start_date = models.DateField(verbose_name='تاريخ بداية الفترة')
    end_date = models.DateField(verbose_name='تاريخ نهاية الفترة')
    target_amount = models.DecimalField(max_digits=14, decimal_places=0, default=0, verbose_name='المستهدف المالي (ج.م)')
    target_units_count = models.PositiveIntegerField(default=1, verbose_name='عدد الوحدات المستهدفة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات وتوجيهات')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_targets', verbose_name='تم التعيين بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'مستهدف بيعي (Target)'
        verbose_name_plural = 'المستهدفات البيعية (Sales Targets)'
        ordering = ['-start_date', 'user__first_name']

    def __str__(self):
        return f'{self.user.get_full_name() or self.user.username} - {self.get_period_type_display()} ({self.start_date} إلى {self.end_date})'

    @property
    def achieved_amount(self):
        """إجمالي قيمة الصفقات والعقود المحققة خلال فترة التارجت"""
        from apps.payments.models import Invoice
        from django.db.models import Sum
        qs = Invoice.objects.filter(
            lead__assigned_to=self.user,
            status__in=['active', 'completed'],
            created_at__date__gte=self.start_date,
            created_at__date__lte=self.end_date
        )
        total = qs.aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0')
        return total

    @property
    def achieved_units_count(self):
        """عدد الوحدات المباعة والمغلقة خلال فترة التارجت"""
        from apps.payments.models import Invoice
        return Invoice.objects.filter(
            lead__assigned_to=self.user,
            status__in=['active', 'completed'],
            created_at__date__gte=self.start_date,
            created_at__date__lte=self.end_date
        ).count()

    @property
    def achievement_percentage(self):
        """نسبة تحقيق التارجت المالي %"""
        if not self.target_amount or self.target_amount <= 0:
            return Decimal('0')
        pct = (Decimal(str(self.achieved_amount)) / Decimal(str(self.target_amount))) * Decimal('100')
        return round(pct, 1)

    @property
    def avg_target_unit_price(self):
        """متوسط سعر الوحدة المستهدف"""
        if self.target_units_count and self.target_units_count > 0 and self.target_amount > 0:
            return round(Decimal(str(self.target_amount)) / Decimal(str(self.target_units_count)))
        return Decimal('0')

    @property
    def units_achievement_percentage(self):
        """نسبة تحقيق تارجت عدد الوحدات / البيعات %"""
        if not self.target_units_count or self.target_units_count <= 0:
            return Decimal('0')
        pct = (Decimal(str(self.achieved_units_count)) / Decimal(str(self.target_units_count))) * Decimal('100')
        return round(pct, 1)

    @property
    def is_target_met(self):
        return self.achievement_percentage >= Decimal('100.0')


class DealCommission(models.Model):
    """سجل استحقاق العمولة لصفقة بيع / عقد محدد"""
    invoice = models.ForeignKey('payments.Invoice', on_delete=models.CASCADE, related_name='deal_commissions', verbose_name='العقد / الفاتورة')
    agent = models.ForeignKey(User, on_delete=models.PROTECT, related_name='agent_deal_commissions', verbose_name='مسؤول المبيعات (البائع)')
    manager = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='manager_deal_commissions', verbose_name='مدير الفريق / المشرف')
    plan = models.ForeignKey(CommissionPlan, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='خطة العمولة المطبقة')
    
    deal_amount = models.DecimalField(max_digits=14, decimal_places=0, verbose_name='قيمة العقد / الصفقة')
    
    agent_commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'), verbose_name='نسبة عمولة البائع %')
    agent_commission_amount = models.DecimalField(max_digits=14, decimal_places=0, default=Decimal('0'), verbose_name='مبلغ عمولة البائع (ج.م)')
    
    manager_commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'), verbose_name='نسبة عمولة المدير %')
    manager_commission_amount = models.DecimalField(max_digits=14, decimal_places=0, default=Decimal('0'), verbose_name='مبلغ عمولة المدير (ج.م)')
    
    total_commission = models.DecimalField(max_digits=14, decimal_places=0, default=Decimal('0'), verbose_name='إجمالي العمولة المستحقة')
    
    status = models.CharField(max_length=20, choices=COMMISSION_STATUS_CHOICES, default='pending', verbose_name='حالة الصرف والاعتماد')
    
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_commissions', verbose_name='تم الاعتماد بواسطة')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الاعتماد')
    
    paid_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='paid_commissions', verbose_name='تم الصرف بواسطة')
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الصرف')
    payment_reference = models.CharField(max_length=100, blank=True, verbose_name='رقم إيصال / شيك / سند الصرف')
    
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'عمولة صفقة'
        verbose_name_plural = 'عمولات الصفقات والعقود'
        ordering = ['-created_at']

    def __str__(self):
        return f'عمولة عقد #{self.invoice.invoice_number} - {self.agent.get_full_name() or self.agent.username} ({self.get_status_display()})'
