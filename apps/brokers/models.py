import uuid
from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.db.models import Sum
from django.utils import timezone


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

BROKER_EMPLOYEE_ROLE_CHOICES = [
    ('broker_admin', 'مدير شركة البروكر (Broker Manager)'),
    ('broker_agent', 'مسؤول مبيعات البروكر (Broker Sales Agent)'),
]

BROKER_UNIT_HOLD_STATUS_CHOICES = [
    ('active', 'حجز مؤقت نشط (Active Hold)'),
    ('expired', 'منتهي الصلاحية (Expired)'),
    ('converted_to_contract', 'تم التعاقد والبيع (Converted to Deal)'),
    ('cancelled_by_broker', 'ملغي من البروكر (Cancelled by Broker)'),
    ('rejected_by_crm', 'مرفوض من إدارة المبيعات (Rejected by CRM)'),
]


class BrokerCompany(models.Model):
    """شركة بروكر أو مسوق عقاري خارجي شريك"""
    name = models.CharField(max_length=200, verbose_name='اسم شركة البروكر / المسوق')
    contact_person = models.CharField(max_length=150, verbose_name='اسم مسؤول التواصل')
    phone = models.CharField(max_length=20, verbose_name='رقم الهاتف')
    whatsapp = models.CharField(max_length=20, blank=True, verbose_name='رقم الواتساب')
    email = models.EmailField(blank=True, verbose_name='البريد الإلكتروني')
    commercial_registration = models.CharField(max_length=100, blank=True, verbose_name='السجل التجاري / البطاقة الضريبية')

    # Commission Splits Defaults
    default_commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('2.50'),
        verbose_name='إجمالي نسبة العمولة الافتراضية %',
        help_text='إجمالي نسبة عمولة الصفقة للبروكر وموظفيه'
    )
    default_company_commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('2.00'),
        verbose_name='نسبة عمولة الشركة الافتراضية %',
        help_text='حصة شركة البروكر من الصفقة'
    )
    default_employee_commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.50'),
        verbose_name='نسبة عمولة الموظف الافتراضية %',
        help_text='حصة موظف البروكر المنفذ للصفقة'
    )

    commission_policy = models.CharField(
        max_length=30,
        choices=BROKER_COMPANY_POLICY_CHOICES,
        default='system_default',
        blank=True,
        verbose_name='سياسة استحقاق العمولة',
        help_text='تحديد ما إذا كانت العمولة تُحتسب على أول بيعة فقط للعميل أم على كافة البيعات اللاحقة'
    )

    # Allowed Projects Scope
    allowed_projects = models.ManyToManyField(
        'projects.Project',
        blank=True,
        related_name='permitted_broker_companies',
        verbose_name='المشاريع المصرح ببيعها',
        help_text='المشاريع التي يحق للشركة وموظفيها تسويقها وحجز وحداتها (إذا تركت فارغة تتاح كافة المشاريع النشطة)'
    )

    # Unit Hold & Reservation Controls
    can_hold_units = models.BooleanField(
        default=True,
        verbose_name='السماح بتجميد/حجز الوحدات مؤقتاً',
        help_text='تفعيل إمكانية تجميد الوحدات للعملاء من البوابة'
    )
    default_hold_duration_hours = models.PositiveIntegerField(
        default=48,
        verbose_name='مدة صلاحية الحجز المؤقت (ساعات)',
        help_text='المدة الديناميكية لتجميد الوحدة قبل تحريرها تلقائياً (مثلاً 24 أو 48 أو 72 ساعة)'
    )
    max_active_holds_per_agent = models.PositiveIntegerField(
        default=3,
        verbose_name='الحد الأقصى للحجوزات النشطة لكل موظف',
        help_text='أقصى عدد وحدات يمكن للموظف تجميدها في نفس الوقت'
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
            company_status__in=['approved', 'paid']
        ).aggregate(Sum('company_commission_amount'))['company_commission_amount__sum'] or Decimal('0')
        return total

    @property
    def total_leads_count(self):
        """إجمالي عدد العملاء المحالين من هذه الشركة"""
        return self.leads.count()

    @property
    def active_employees_count(self):
        """عدد الموظفين النشطين بالشركة"""
        return self.employees.filter(is_active=True).count()

    @property
    def active_holds_count(self):
        """عدد الوحدات المجمدة حالياً بواسطة موظفي الشركة"""
        return self.unit_holds.filter(status='active', hold_expires_at__gt=timezone.now()).count()


class BrokerEmployee(models.Model):
    """موظف أو مسؤول مبيعات تابع لشركة البروكر"""
    broker = models.ForeignKey(
        BrokerCompany, on_delete=models.CASCADE,
        related_name='employees', verbose_name='شركة البروكر'
    )
    user = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='broker_employee_profile', verbose_name='حساب الدخول المربوط'
    )
    full_name = models.CharField(max_length=150, verbose_name='الاسم الكامل للموظف')
    phone = models.CharField(max_length=20, verbose_name='رقم الهاتف')
    email = models.EmailField(blank=True, verbose_name='البريد الإلكتروني')
    national_id = models.CharField(max_length=50, blank=True, verbose_name='الرقم القومي / الهوية')
    role = models.CharField(
        max_length=30,
        choices=BROKER_EMPLOYEE_ROLE_CHOICES,
        default='broker_agent',
        verbose_name='نوع الحساب / الصلاحية'
    )
    custom_agent_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='نسبة عمولة مخصصة للموظف % (اختياري)',
        help_text='تجاوز نسبة عمولة الموظف الافتراضية المحددة في الشركة'
    )
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'موظف شركة بروكر'
        verbose_name_plural = 'موظفو شركات البروكرز'
        ordering = ['broker', 'full_name']

    def __str__(self):
        return f'{self.full_name} ({self.broker.name})'

    @property
    def is_broker_admin(self):
        return self.role == 'broker_admin'

    @property
    def effective_agent_rate(self):
        """النسبة الفعلية المطبقة على مبيعات هذا الموظف"""
        if self.custom_agent_rate is not None and self.custom_agent_rate > 0:
            return self.custom_agent_rate
        return self.broker.default_employee_commission_rate

    @property
    def total_leads_count(self):
        """إجمالي عدد العملاء المحالين بواسطة هذا الموظف"""
        return self.referred_leads.count()

    @property
    def deals_count(self):
        """عدد الصفقات الناجحة للموظف"""
        from apps.payments.models import Invoice
        return Invoice.objects.filter(
            lead__broker_employee=self,
            status__in=['active', 'completed']
        ).count()

    @property
    def total_sales_volume(self):
        """إجمالي حجم المبيعات للموظف"""
        from apps.payments.models import Invoice
        total = Invoice.objects.filter(
            lead__broker_employee=self,
            status__in=['active', 'completed']
        ).aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0')
        return total

    @property
    def total_earned_commissions(self):
        """إجمالي عمولات الموظف المعتمدة والمصروفة"""
        total = self.commissions.filter(
            employee_status__in=['approved', 'paid']
        ).aggregate(Sum('employee_commission_amount'))['employee_commission_amount__sum'] or Decimal('0')
        return total

    @property
    def active_holds_count(self):
        """عدد الحجوزات النشطة للموظف حالياً"""
        return self.unit_holds.filter(status='active', hold_expires_at__gt=timezone.now()).count()


class BrokerCommission(models.Model):
    """سجل استحقاق عمولة شركة البروكر وموظفها عن صفقة بيع (Split Commission)"""
    broker = models.ForeignKey(
        BrokerCompany, on_delete=models.CASCADE,
        related_name='commissions', verbose_name='شركة البروكر'
    )
    broker_employee = models.ForeignKey(
        BrokerEmployee, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='commissions', verbose_name='موظف البروكر المنفذ'
    )
    invoice = models.ForeignKey(
        'payments.Invoice', on_delete=models.CASCADE,
        related_name='broker_commissions', verbose_name='العقد / الفاتورة'
    )
    deal_amount = models.DecimalField(max_digits=14, decimal_places=0, verbose_name='قيمة العقد / الصفقة')

    # ─── 1. حصة شركة البروكر (Company Share) ───
    company_commission_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('2.00'),
        verbose_name='نسبة عمولة شركة البروكر %'
    )
    company_commission_amount = models.DecimalField(
        max_digits=14, decimal_places=0, default=Decimal('0'),
        verbose_name='مبلغ عمولة شركة البروكر (ج.م)'
    )
    company_status = models.CharField(
        max_length=20,
        choices=BROKER_COMMISSION_STATUS_CHOICES,
        default='pending',
        verbose_name='حالة عمولة الشركة'
    )
    company_approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_broker_company_commissions', verbose_name='اعتمدت الشركة بواسطة'
    )
    company_approved_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ اعتماد عمولة الشركة')
    company_paid_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='paid_broker_company_commissions', verbose_name='صرفت الشركة بواسطة'
    )
    company_paid_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ صرف عمولة الشركة')
    company_payment_reference = models.CharField(max_length=100, blank=True, verbose_name='رقم سند / إيصال صرف الشركة')

    # ─── 2. حصة موظف البروكر (Employee Share) ───
    employee_commission_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('0.50'),
        verbose_name='نسبة عمولة موظف البروكر %'
    )
    employee_commission_amount = models.DecimalField(
        max_digits=14, decimal_places=0, default=Decimal('0'),
        verbose_name='مبلغ عمولة موظف البروكر (ج.م)'
    )
    employee_status = models.CharField(
        max_length=20,
        choices=BROKER_COMMISSION_STATUS_CHOICES,
        default='pending',
        verbose_name='حالة عمولة الموظف'
    )
    employee_approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_broker_employee_commissions', verbose_name='اعتمد الموظف بواسطة'
    )
    employee_approved_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ اعتماد عمولة الموظف')
    employee_paid_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='paid_broker_employee_commissions', verbose_name='صرف الموظف بواسطة'
    )
    employee_paid_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ صرف عمولة الموظف')
    employee_payment_reference = models.CharField(max_length=100, blank=True, verbose_name='رقم سند / إيصال صرف الموظف')

    # ─── 3. الإجمالي والملاحظات ───
    total_commission_amount = models.DecimalField(
        max_digits=14, decimal_places=0, default=Decimal('0'),
        verbose_name='إجمالي عمولة الصفقة للبروكر وموظفه (ج.م)'
    )
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'عمولة بروكر'
        verbose_name_plural = 'عمولات شركات البروكرز'
        ordering = ['-created_at']

    def __str__(self):
        emp_name = f" | موظف: {self.broker_employee.full_name}" if self.broker_employee else ""
        return f'عمولة {self.broker.name}{emp_name} - عقد #{self.invoice.invoice_number}'

    # Backward compatibility properties
    @property
    def commission_rate(self):
        return self.company_commission_rate + self.employee_commission_rate

    @property
    def commission_amount(self):
        return self.total_commission_amount or (self.company_commission_amount + self.employee_commission_amount)

    @property
    def status(self):
        return self.company_status

    @property
    def payment_reference(self):
        return self.company_payment_reference

    @property
    def paid_at(self):
        return self.company_paid_at

    def recalculate(self):
        """إعادة احتساب وتحديث المبالغ الإجمالية بناءً على النسب والقيمة"""
        deal = Decimal(str(self.deal_amount or 0))
        self.company_commission_amount = round((deal * self.company_commission_rate) / Decimal('100'), 0)
        self.employee_commission_amount = round((deal * self.employee_commission_rate) / Decimal('100'), 0)
        self.total_commission_amount = self.company_commission_amount + self.employee_commission_amount
        return self


class BrokerUnitHold(models.Model):
    """سجل تجميد وحجز وحدة مؤقتاً لعميل عبر وسيط عقاري (Dynamic Unit Hold)"""
    unit = models.ForeignKey(
        'projects.Unit', on_delete=models.CASCADE,
        related_name='broker_holds', verbose_name='الوحدة العقارية'
    )
    broker = models.ForeignKey(
        BrokerCompany, on_delete=models.CASCADE,
        related_name='unit_holds', verbose_name='شركة البروكر'
    )
    broker_employee = models.ForeignKey(
        BrokerEmployee, on_delete=models.CASCADE,
        related_name='unit_holds', verbose_name='موظف البروكر'
    )
    lead = models.ForeignKey(
        'leads.Lead', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='unit_holds', verbose_name='العميل المسجل'
    )
    client_name = models.CharField(max_length=200, verbose_name='اسم العميل')
    client_phone = models.CharField(max_length=20, verbose_name='رقم هاتف العميل')
    client_national_id = models.CharField(max_length=50, blank=True, verbose_name='الرقم القومي للعميل')

    hold_duration_hours = models.PositiveIntegerField(default=48, verbose_name='مدة الحجز (ساعات)')
    hold_start = models.DateTimeField(auto_now_add=True, verbose_name='بداية الحجز')
    hold_expires_at = models.DateTimeField(verbose_name='انتهاء صلاحية الحجز')
    status = models.CharField(
        max_length=30,
        choices=BROKER_UNIT_HOLD_STATUS_CHOICES,
        default='active',
        verbose_name='حالة الحجز'
    )
    notes = models.TextField(blank=True, verbose_name='ملاحظات وشروط الحجز')
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_broker_holds', verbose_name='مراجعة بواسطة (CRM)'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'حجز وحدة مؤقت (بروكر)'
        verbose_name_plural = 'حجوزات وتجميد الوحدات (البروكرز)'
        ordering = ['-hold_start']
        indexes = [
            models.Index(fields=['unit', 'status'], name='idx_hold_unit_status'),
            models.Index(fields=['broker', 'status'], name='idx_hold_broker_status'),
            models.Index(fields=['hold_expires_at', 'status'], name='idx_hold_exp_status'),
        ]

    def __str__(self):
        return f"حجز وحدة {self.unit.unit_number} - {self.client_name} ({self.get_status_display()})"

    @property
    def is_active(self):
        return self.status == 'active' and self.hold_expires_at > timezone.now()

    @property
    def is_active_hold(self):
        """توافق مع التسمية المستخدمة في القوالب والخدمات"""
        return self.is_active

    @property
    def hours_remaining(self):
        """الساعات المتبقية لانتهاء الحجز"""
        return max(0, self.remaining_seconds // 3600)

    @property
    def remaining_seconds(self):
        if not self.is_active:
            return 0
        diff = (self.hold_expires_at - timezone.now()).total_seconds()
        return max(0, int(diff))

    @property
    def remaining_time_display(self):
        rem = self.remaining_seconds
        if rem <= 0:
            return "منتهي الصلاحية"
        hours = rem // 3600
        mins = (rem % 3600) // 60
        return f"{hours} ساعة و {mins} دقيقة"

    def release_hold(self, reason='cancelled_by_broker'):
        """إلغاء أو إنهاء الحجز وتحرير الوحدة لتصبح متاحة مجدداً"""
        self.status = reason
        self.save(update_fields=['status', 'updated_at'])

        # Reset Unit Status if no other active hold exists
        from apps.projects.models import UnitStatus
        avail_status = UnitStatus.objects.filter(name='Available').first()
        if avail_status and self.unit.status.name == 'Reserved':
            self.unit.status = avail_status
            self.unit.client = None
            self.unit.reservation_expires_at = None
            self.unit.reserved_by = None
            self.unit.save(update_fields=['status', 'client', 'reservation_expires_at', 'reserved_by'])
