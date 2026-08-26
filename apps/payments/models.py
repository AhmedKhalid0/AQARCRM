"""Payments Models — Professional invoicing and installment system."""
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from decimal import Decimal


# ─── Legacy models (kept for backward compatibility) ──────────────────────────

class PaymentStatus(models.Model):
    """حالة الدفعة — ديناميكية (Legacy)"""
    name = models.CharField(max_length=100, unique=True, verbose_name='Name')
    name_ar = models.CharField(max_length=100, verbose_name='الاسم بالعربية')
    color = models.CharField(max_length=7, default='#6c757d', verbose_name='اللون')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'حالة دفعة'
        verbose_name_plural = 'حالات الدفعات'
        ordering = ['order']

    def __str__(self):
        return self.name_ar


class PaymentType(models.Model):
    """نوع الدفعة — ديناميكي (Legacy)"""
    name = models.CharField(max_length=100, unique=True, verbose_name='Name')
    name_ar = models.CharField(max_length=100, verbose_name='الاسم بالعربية')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'نوع دفعة'
        verbose_name_plural = 'أنواع الدفعات'
        ordering = ['name_ar']

    def __str__(self):
        return self.name_ar


class Payment(models.Model):
    """دفعة/قسط (Legacy — kept for migration compatibility)"""
    title = models.CharField(max_length=200, blank=True, verbose_name='وصف الدفعة')
    lead = models.ForeignKey('leads.Lead', on_delete=models.CASCADE, related_name='payments')
    unit = models.ForeignKey('projects.Unit', on_delete=models.CASCADE,
                             related_name='payments', null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=0, verbose_name='المبلغ')
    payment_type = models.ForeignKey(PaymentType, on_delete=models.PROTECT,
                                     null=True, blank=True,
                                     verbose_name='نوع الدفعة')
    payment_method = models.CharField(max_length=100, blank=True, verbose_name='طريقة الدفع')
    due_date = models.DateField(verbose_name='تاريخ الاستحقاق')
    paid_date = models.DateField(null=True, blank=True, verbose_name='تاريخ الدفع')
    status = models.ForeignKey(PaymentStatus, on_delete=models.PROTECT,
                               verbose_name='الحالة')
    receipt_number = models.CharField(max_length=100, blank=True, verbose_name='رقم الإيصال')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'دفعة (قديم)'
        verbose_name_plural = 'المدفوعات (قديم)'
        ordering = ['due_date']
        indexes = [
            models.Index(fields=['lead', 'status'], name='idx_payment_lead_status'),
            models.Index(fields=['due_date'], name='idx_payment_due_date'),
        ]

    def __str__(self):
        return f'{self.lead} - {self.amount} ({self.status.name_ar})'


# ─── New Professional Invoicing System ────────────────────────────────────────

class PaymentPlanTemplate(models.Model):
    """قالب خطة سداد — مرتبط بمشروع إجباري"""
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE,
                                related_name='payment_plans', verbose_name='المشروع')
    name = models.CharField(max_length=200, verbose_name='اسم الخطة')
    name_ar = models.CharField(max_length=200, verbose_name='الاسم بالعربية')
    down_payment_type = models.CharField(
        max_length=20,
        choices=[('percentage', 'نسبة مئوية'), ('fixed', 'مبلغ ثابت')],
        default='percentage',
        verbose_name='نوع المقدم'
    )
    down_payment_value = models.DecimalField(
        max_digits=14, decimal_places=0,
        verbose_name='قيمة المقدم',
        help_text='نسبة مئوية (مثل 20) أو مبلغ ثابت (مثل 500000)'
    )
    num_installments = models.PositiveIntegerField(verbose_name='عدد الأقساط')
    installment_interval_months = models.PositiveIntegerField(
        default=3, verbose_name='الفترة بين الأقساط (بالأشهر)')

    # ── Interest / Markup ──
    INTEREST_TYPE_CHOICES = [
        ('simple', 'فائدة بسيطة سنوية (على المتبقي)'),
        ('flat', 'زيادة مقطوعة (على إجمالي السعر)'),
        ('declining', 'فائدة بنكية متناقصة (على الرصيد المتبقي)'),
    ]
    interest_type = models.CharField(
        max_length=20,
        choices=INTEREST_TYPE_CHOICES,
        default='simple',
        verbose_name='نوع الفائدة / الزيادة'
    )
    interest_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        verbose_name='نسبة الزيادة / الفائدة %',
        help_text='0 = بدون فائدة. مثال: 8 = 8% حسب النوع المختار')

    # ── Late Penalty ──
    late_penalty_type = models.CharField(
        max_length=20,
        choices=[('percentage', 'نسبة مئوية من القسط'), ('fixed', 'مبلغ ثابت')],
        default='percentage',
        verbose_name='نوع غرامة التأخير'
    )
    late_penalty_value = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        verbose_name='قيمة غرامة التأخير',
        help_text='نسبة (مثل 2 = 2% من القسط) أو مبلغ ثابت')
    late_penalty_grace_days = models.PositiveIntegerField(
        default=7, verbose_name='فترة السماح (أيام)',
        help_text='عدد الأيام بعد الاستحقاق قبل تطبيق الغرامة')
    late_penalty_interval = models.CharField(
        max_length=20,
        choices=[('once', 'مرة واحدة'), ('monthly', 'شهرياً')],
        default='once',
        verbose_name='تكرار الغرامة'
    )

    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'قالب خطة سداد'
        verbose_name_plural = 'قوالب خطط السداد'
        ordering = ['project', 'name']

    def __str__(self):
        return f'{self.project.name} - {self.name_ar}'

    @property
    def duration_years(self):
        """حساب عدد السنوات لخطة السداد."""
        if not self.num_installments or not self.installment_interval_months:
            return 1
        total_months = self.num_installments * self.installment_interval_months
        years = round(total_months / 12, 1)
        return int(years) if years == int(years) else years

    def calculate_down_payment(self, total_amount):
        """حساب مبلغ المقدم بناءً على النوع."""
        from decimal import Decimal
        if self.down_payment_type == 'percentage':
            return int(Decimal(str(total_amount)) * self.down_payment_value / Decimal('100'))
        return int(self.down_payment_value)

    def calculate_installment_amount(self, total_amount):
        """حساب قيمة القسط الواحد (بدون فائدة)."""
        down = self.calculate_down_payment(total_amount)
        remaining = total_amount - down
        if self.num_installments > 0:
            return int(remaining / self.num_installments)
        return int(remaining)

    def calculate_with_interest(self, total_amount):
        """حساب تفاصيل الخطة كاملة مع الفائدة حسب النوع المختار."""
        from decimal import Decimal
        total_amount = Decimal(str(total_amount))
        down = Decimal(str(self.calculate_down_payment(total_amount)))
        remaining = total_amount - down
        
        total_months = self.num_installments * self.installment_interval_months
        rate = Decimal(str(self.interest_rate)) / Decimal('100')
        
        if self.interest_type == 'flat':
            # زيادة مقطوعة على إجمالي السعر
            interest = total_amount * rate
            total_with_interest = remaining + interest
            installment_amount = int(total_with_interest / self.num_installments) if self.num_installments > 0 else int(total_with_interest)
            
        elif self.interest_type == 'declining':
            # فائدة بنكية متناقصة
            if rate > 0 and self.num_installments > 0:
                periods_per_year = Decimal('12') / Decimal(str(self.installment_interval_months))
                rate_per_period = rate / periods_per_year
                n = Decimal(str(self.num_installments))
                
                # Formula: A = P * (r * (1 + r)^n) / ((1 + r)^n - 1)
                factor = (Decimal('1') + rate_per_period) ** n
                installment_amount_exact = remaining * (rate_per_period * factor) / (factor - Decimal('1'))
                installment_amount = int(installment_amount_exact)
                total_with_interest = int(installment_amount * self.num_installments)
                interest = total_with_interest - remaining
            else:
                interest = Decimal('0')
                total_with_interest = remaining
                installment_amount = int(remaining / self.num_installments) if self.num_installments > 0 else int(remaining)
                
        else:
            # simple (فائدة بسيطة سنوية على المتبقي)
            interest = remaining * rate * (Decimal(str(total_months)) / Decimal('12'))
            total_with_interest = remaining + interest
            installment_amount = int(total_with_interest / self.num_installments) if self.num_installments > 0 else int(total_with_interest)

        return {
            'down_payment': int(down),
            'remaining': int(remaining),
            'interest_amount': int(interest),
            'total_with_interest': int(total_with_interest),
            'installment_amount': int(installment_amount),
            'total_months': total_months,
        }


INVOICE_STATUS_CHOICES = [
    ('draft', 'مسودة'),
    ('active', 'جاري'),
    ('completed', 'مدفوع'),
    ('cancelled', 'ملغي'),
    ('transferred', 'تم التنازل'),
]


class Invoice(models.Model):
    """فاتورة بيع وحدة لعميل"""
    invoice_number = models.CharField(max_length=50, unique=True, verbose_name='رقم الفاتورة')
    contract_date = models.DateField(default=timezone.now, verbose_name='تاريخ التعاقد')
    lead = models.ForeignKey('leads.Lead', on_delete=models.PROTECT,
                             related_name='invoices', verbose_name='العميل')
    original_lead = models.ForeignKey('leads.Lead', on_delete=models.SET_NULL,
                                      null=True, blank=True,
                                      related_name='original_invoices',
                                      verbose_name='العميل الأصلي (قبل التنازل)')
    unit = models.ForeignKey('projects.Unit', on_delete=models.PROTECT,
                             related_name='invoices', verbose_name='الوحدة')
    unit_price = models.DecimalField(max_digits=14, decimal_places=0,
                                     verbose_name='سعر الوحدة الأصلي')
    discount_type = models.CharField(
        max_length=20,
        choices=[('percentage', 'نسبة مئوية'), ('fixed', 'مبلغ ثابت')],
        default='fixed',
        verbose_name='نوع الخصم'
    )
    discount_value = models.DecimalField(max_digits=14, decimal_places=0, default=0,
                                         verbose_name='قيمة الخصم')
    settlement_discount = models.DecimalField(max_digits=14, decimal_places=0, default=0,
                                              verbose_name='خصم تسوية مبكرة')
    total_amount = models.DecimalField(max_digits=14, decimal_places=0,
                                       verbose_name='المبلغ الإجمالي بعد الخصم')
    paid_amount = models.DecimalField(max_digits=14, decimal_places=0, default=0,
                                      verbose_name='المبلغ المحصّل')
    payment_plan = models.ForeignKey(PaymentPlanTemplate, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     verbose_name='قالب خطة السداد')
    status = models.CharField(max_length=20, choices=INVOICE_STATUS_CHOICES,
                               default='draft', verbose_name='الحالة')
    transferred_to = models.ForeignKey('self', null=True, blank=True,
                                        on_delete=models.SET_NULL,
                                        related_name='transferred_from_invoice',
                                        verbose_name='الفاتورة المنقول إليها')
    cancellation_reason = models.TextField(blank=True, verbose_name='سبب الإلغاء')
    # ── Markup & Interest ──
    markup_type = models.CharField(
        max_length=20,
        choices=[('percentage', 'نسبة مئوية'), ('fixed', 'مبلغ ثابت')],
        default='fixed', verbose_name='نوع الزيادة'
    )
    markup_value = models.DecimalField(max_digits=14, decimal_places=0, default=0,
                                       verbose_name='قيمة الزيادة')
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0,
                                        verbose_name='نسبة الفائدة السنوية %')
    interest_amount = models.DecimalField(max_digits=14, decimal_places=0, default=0,
                                          verbose_name='مبلغ الفائدة')
    penalty_total = models.DecimalField(max_digits=14, decimal_places=0, default=0,
                                        verbose_name='إجمالي الغرامات')
    # ─── بيانات أطراف التعاقد القانونية الرسمية (Legal Parties Info) ───
    buyer_legal_name = models.CharField(max_length=255, blank=True, verbose_name='الاسم الرسمي للمشتري (كما بالبطاقة/الجواز)')
    buyer_national_id = models.CharField(max_length=50, blank=True, verbose_name='رقم الهوية / الرقم القومي / جواز السفر للمشتري')
    buyer_nationality = models.CharField(max_length=100, blank=True, default='مصري', verbose_name='جنسية المشتري')
    buyer_address = models.CharField(max_length=300, blank=True, verbose_name='محل إقامة المشتري المختار بالعقد')
    buyer_phone = models.CharField(max_length=50, blank=True, verbose_name='هاتف المشتري المعتمد بالعقد')

    seller_legal_name = models.CharField(max_length=255, blank=True, verbose_name='اسم الطرف الأول (البائع)')
    seller_representative = models.CharField(max_length=200, blank=True, verbose_name='الممثل القانوني للطرف الأول')
    seller_representative_title = models.CharField(max_length=100, blank=True, verbose_name='صفة الممثل القانوني')

    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                    related_name='created_invoices',
                                    verbose_name='أنشئت بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'عقد'
        verbose_name_plural = 'العقود'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['lead', 'status'], name='idx_invoice_lead_status'),
            models.Index(fields=['unit', 'status'], name='idx_invoice_unit_status'),
            models.Index(fields=['status'], name='idx_invoice_status'),
        ]

    def __str__(self):
        return f'{self.invoice_number} - {self.lead.full_name}'

    @property
    def remaining_amount(self):
        return self.total_amount - self.paid_amount

    @property
    def discount_amount(self):
        if self.discount_type == 'percentage':
            return int(self.unit_price * self.discount_value / Decimal('100'))
        return int(self.discount_value)

    @property
    def is_fully_paid(self):
        return self.paid_amount >= self.total_amount

    def recalculate_paid(self):
        """إعادة حساب المبلغ المحصّل من الأقساط."""
        total_paid = self.installments.aggregate(
            total=models.Sum('paid_amount')
        )['total'] or Decimal('0')
        self.paid_amount = int(total_paid)
        # Tolerance: if remaining <= 1 EGP, consider fully paid
        if (self.total_amount - self.paid_amount) <= 1 and self.status == 'active':
            self.paid_amount = self.total_amount
            self.status = 'completed'
        self.save(update_fields=['paid_amount', 'status', 'updated_at'])

    @staticmethod
    def generate_invoice_number():
        """توليد رقم عقد تلقائي (يبدأ بـ CON- بدلاً من INV-)."""
        last = Invoice.objects.order_by('-id').first()
        if last:
            try:
                # Handle old 'INV-' and new 'CON-' prefixes
                num_str = last.invoice_number.replace('INV-', '').replace('CON-', '')
                num = int(num_str)
                return f'CON-{num + 1:05d}'
            except (ValueError, AttributeError):
                pass
        return 'CON-00001'


INSTALLMENT_STATUS_CHOICES = [
    ('pending', 'قيد الانتظار'),
    ('partial', 'مدفوع جزئياً'),
    ('paid', 'مدفوع'),
    ('overdue', 'متأخر'),
    ('cancelled', 'ملغية'),
]


class Installment(models.Model):
    """قسط واحد ضمن فاتورة"""
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE,
                                related_name='installments', verbose_name='الفاتورة')
    installment_number = models.PositiveIntegerField(verbose_name='رقم القسط')
    label = models.CharField(max_length=200, verbose_name='وصف القسط',
                              help_text='مثال: مقدم حجز، قسط 1، قسط 2...')
    amount = models.DecimalField(max_digits=14, decimal_places=0,
                                  verbose_name='مبلغ القسط')
    paid_amount = models.DecimalField(max_digits=14, decimal_places=0, default=0,
                                       verbose_name='المبلغ المدفوع')
    penalty_amount = models.DecimalField(max_digits=14, decimal_places=0, default=0,
                                          verbose_name='إجمالي الغرامات')
    due_date = models.DateField(verbose_name='تاريخ الاستحقاق')
    status = models.CharField(max_length=20, choices=INSTALLMENT_STATUS_CHOICES,
                               default='pending', verbose_name='الحالة')
    paid_date = models.DateField(null=True, blank=True, verbose_name='تاريخ الدفع')
    payment_method = models.CharField(max_length=100, blank=True,
                                       verbose_name='طريقة الدفع')
    receipt_number = models.CharField(max_length=100, blank=True,
                                       verbose_name='رقم الإيصال')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    whatsapp_reminders_sent = models.PositiveIntegerField(default=0, verbose_name='عدد تذكيرات الواتساب')
    last_reminder_date = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ آخر تذكير')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'قسط'
        verbose_name_plural = 'الأقساط'
        ordering = ['invoice', 'installment_number']
        indexes = [
            models.Index(fields=['invoice', 'status'], name='idx_inst_invoice_status'),
            models.Index(fields=['due_date', 'status'], name='idx_inst_due_status'),
        ]

    def __str__(self):
        return f'{self.invoice.invoice_number} - {self.label}'

    @property
    def remaining(self):
        return self.amount - self.paid_amount

    @property
    def get_whatsapp_reminder_url(self):
        from urllib.parse import quote
        from apps.settings_app.models import SystemSettings
        settings = SystemSettings.objects.first()
        message = settings.whatsapp_reminder_message if settings and settings.whatsapp_reminder_message else "برجاء سداد القسط المستحق."
        message = message.replace('{installment_title}', self.label)
        message = message.replace('{invoice_number}', self.invoice.invoice_number)
        message = message.replace('{due_date}', str(self.due_date))
        message = message.replace('{remaining_amount}', str(self.total_remaining))
        
        phone = self.invoice.lead.phone or ''
        if phone.startswith('0'):
            phone = '+2' + phone
        return f"https://api.whatsapp.com/send/?phone={phone}&text={quote(message)}&type=phone_number&app_absent=0"

    @property
    def total_due(self):
        """إجمالي المستحق = القسط + الغرامات."""
        return self.amount + self.penalty_amount

    @property
    def total_remaining(self):
        """المتبقي مع الغرامات."""
        return self.total_due - self.paid_amount

    @property
    def is_overdue(self):
        from django.utils import timezone
        return (
            self.status in ('pending', 'partial')
            and self.due_date < timezone.now().date()
        )

    def update_status(self):
        """تحديث حالة القسط بناءً على المبلغ المدفوع."""
        # Tolerance: if remaining <= 1 EGP, consider fully paid
        if (self.amount - self.paid_amount) <= 1:
            self.paid_amount = self.amount
            self.status = 'paid'
        elif self.paid_amount > 0:
            self.status = 'partial'
        elif self.is_overdue:
            self.status = 'overdue'
        else:
            self.status = 'pending'
        self.save(update_fields=['paid_amount', 'status', 'updated_at'])


class InstallmentPayment(models.Model):
    """سجل دفعة على قسط (جزئية أو كاملة)"""
    installment = models.ForeignKey(Installment, on_delete=models.CASCADE,
                                     related_name='payment_records',
                                     verbose_name='القسط')
    amount = models.DecimalField(max_digits=14, decimal_places=0,
                                  verbose_name='المبلغ المدفوع')
    payment_method = models.CharField(max_length=100, verbose_name='طريقة الدفع',
                                       help_text='كاش، تحويل بنكي، شيك، كريدت كارد')
    payment_date = models.DateField(verbose_name='تاريخ الدفع')
    receipt_number = models.CharField(max_length=100, blank=True,
                                       verbose_name='رقم الإيصال')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                    verbose_name='سُجّلت بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'دفعة قسط'
        verbose_name_plural = 'دفعات الأقساط'
        ordering = ['-payment_date', '-created_at']

    def __str__(self):
        return f'{self.installment} - {self.amount}'


class LatePenalty(models.Model):
    """غرامة تأخير على قسط"""
    installment = models.ForeignKey(Installment, on_delete=models.CASCADE,
                                     related_name='penalties',
                                     verbose_name='القسط')
    amount = models.DecimalField(max_digits=14, decimal_places=0,
                                  verbose_name='مبلغ الغرامة')
    reason = models.CharField(max_length=300, verbose_name='السبب',
                               help_text='مثال: تأخير 30 يوم عن القسط 3')
    applied_date = models.DateField(verbose_name='تاريخ تطبيق الغرامة')
    is_paid = models.BooleanField(default=False, verbose_name='تم الدفع')
    paid_date = models.DateField(null=True, blank=True, verbose_name='تاريخ الدفع')
    is_waived = models.BooleanField(default=False, verbose_name='تم الإعفاء',
                                     help_text='تم إلغاء/إعفاء هذه الغرامة')
    waived_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='waived_penalties',
                                   verbose_name='ألغاها')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'غرامة تأخير'
        verbose_name_plural = 'غرامات التأخير'
        ordering = ['-applied_date']

    def __str__(self):
        return f'{self.installment} - غرامة {self.amount}'


class ContractAttachment(models.Model):
    """مرفقات العقد (مثال: صورة العقد الموقع، إيصالات، بطاقات)"""
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE,
                                related_name='attachments', verbose_name='العقد')
    file = models.FileField(upload_to='contracts/attachments/%Y/%m/', verbose_name='الملف المرفق')
    title = models.CharField(max_length=200, verbose_name='اسم/وصف المرفق')
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                     verbose_name='تم الرفع بواسطة')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مرفق العقد'
        verbose_name_plural = 'مرفقات العقود'
        ordering = ['-uploaded_at']

    def __str__(self):
        return f'{self.title} - {self.invoice.invoice_number}'


class InvoiceLog(models.Model):
    """سجل حركات وتغييرات العقد (Audit Log)"""
    ACTION_CHOICES = [
        ('creation', 'إنشاء العقد'),
        ('payment', 'تحصيل دفعة'),
        ('installment_edit', 'تعديل جدول الأقساط'),
        ('cash_settlement', 'تسوية نقدية مبكرة'),
        ('other', 'أخرى'),
    ]

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE,
                                related_name='logs', verbose_name='العقد')
    action = models.CharField(max_length=50, choices=ACTION_CHOICES, verbose_name='نوع الحركة')
    description = models.TextField(verbose_name='التفاصيل')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                   verbose_name='بواسطة')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='التاريخ والوقت')

    class Meta:
        verbose_name = 'سجل العقد'
        verbose_name_plural = 'سجلات العقود'
        ordering = ['-created_at']

    def __str__(self):
        return f'[{self.get_action_display()}] {self.invoice.invoice_number}'


# ─── Official Legal Contracts & Custom Templates Engine (PAY-01) ─────────────

class ContractTemplate(models.Model):
    """قوالب عقود البيع والمستندات القانونية القابلة للتخصيص الكامل"""
    TEMPLATE_TYPES = [
        ('sales_preliminary', 'عقد بيع ابتدائي (سكني / فيلات)'),
        ('sales_commercial', 'عقد بيع تجاري وإداري'),
        ('sales_final', 'عقد بيع نهائي وخالص الثمن'),
        ('booking_form', 'استمارة حجز وتخصيص وحدة'),
        ('lease', 'عقد إيجار وحدة عقارية'),
        ('custom', 'قالب مخصص'),
    ]

    PAGE_SIZES = [
        ('A4', 'A4 (210 × 297 mm)'),
        ('Letter', 'Letter (216 × 279 mm)'),
    ]

    PAGE_ORIENTATIONS = [
        ('portrait', 'عمودي (Portrait)'),
        ('landscape', 'أفقي (Landscape)'),
    ]

    FONT_CHOICES = [
        ('Cairo', 'Cairo (كايرو - عصري ومعتمد)'),
        ('Amiri', 'Amiri (أميري - كلاسيكي رسمي)'),
        ('Tahoma', 'Tahoma (تاهوما)'),
        ('Traditional Arabic', 'Traditional Arabic (الخط العربي التقليدي)'),
    ]

    FONT_SIZES = [
        ('12px', 'صغير (12px)'),
        ('13px', 'متوسط قياسي (13px)'),
        ('14px', 'كبير (14px)'),
        ('15px', 'كبير جداً (15px)'),
    ]

    BORDER_STYLES = [
        ('classic_double', 'إطار رسمي مزدوج (Classic Double Frame)'),
        ('modern_single', 'إطار حديث رفيع (Modern Minimalist Frame)'),
        ('islamic_ornament', 'إطار رسمي مزخرف (Ornate Frame)'),
        ('none', 'بدون إطار (No Border)'),
    ]

    SIGNATURE_TYPES = [
        ('standard_two_party', 'طرف أول (البائع) + طرف ثانٍ (المشتري)'),
        ('with_witnesses', 'الأطراف + شاهد أول وشاهد ثانٍ'),
        ('with_stamp_box', 'الأطراف + مربع مخصص لختم الشركة الرسمي'),
    ]

    name = models.CharField(max_length=200, verbose_name='اسم القالب')
    template_type = models.CharField(max_length=50, choices=TEMPLATE_TYPES, default='sales_preliminary', verbose_name='نوع القالب')
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='contract_templates', verbose_name='المشروع المخصص (اتركه فارغاً لكل المشاريع)')
    is_default = models.BooleanField(default=False, verbose_name='القالب الافتراضي للنظام')
    is_active = models.BooleanField(default=True, verbose_name='نشط')

    # ─── نصوص وهيكل الوثيقة ───
    title = models.CharField(max_length=255, default='عقد بيع وحدة عقارية بالتقسيط', verbose_name='عنوان وثيقة العقد')
    preamble = models.TextField(
        blank=True,
        default=(
            "إنه في يوم {contract_date_day} الموافق {contract_date} م، تحرر هذا العقد بين كل من:\n\n"
            "أولاً: {company_name}، سجل تجاري رقم ({company_cr})، بطاقة ضريبية رقم ({company_tax_card})، "
            "ومقرها الرئيسي: {company_address}، ويمثلها قانوناً في التوقيع على هذا العقد السيد/ {company_representative} بصفته {company_representative_title}.\n"
            "(ويُشار إليها في هذا العقد بـ 'الطرف الأول' أو 'البائع')\n\n"
            "ثانياً: السيد / السيدة: {lead_name}، الجنسية: {lead_nationality}، بطاقة رقم قومي / جواز سفر رقم: ({lead_national_id})، "
            "المقيم في: {lead_address}، هاتف: ({lead_phone}).\n"
            "(ويُشار إليه في هذا العقد بـ 'الطرف الثاني' أو 'المشتري')\n\n"
            "تمهيد:\n"
            "لما كان الطرف الأول يمتلك ويطور المشروع العقاري المسمى ({project_name}) الكائن في ({project_location})، "
            "ورغب الطرف الثاني في شراء الوحدة رقم ({unit_number})، وبعد أن أقر الطرفان بأهليتهما القانونية الكاملة للتعاقد والتصرف وخلوهما من كافة الموانع الشرعية والقانونية، فقد اتفقا على ما يلي:"
        ),
        verbose_name='تمهيد ومقدمة العقد وأطراف التعاقد'
    )
    closing_statement = models.TextField(
        blank=True,
        default='حرر هذا العقد من نسختين أصليتين، استلم كل طرف نسخة للعمل بموجبها والالتزام بما ورد فيها قانوناً، وتعتبر التوقيعات أدناه إقراراً بالرضا والموافقة النافذة.',
        verbose_name='خاتمة العقد'
    )
    signature_section_type = models.CharField(max_length=50, choices=SIGNATURE_TYPES, default='standard_two_party', verbose_name='شكل قسم التوقيعات')

    # ─── خصائص تصميم الورقة (Paper Layout & Visual Styling) ───
    page_size = models.CharField(max_length=20, choices=PAGE_SIZES, default='A4', verbose_name='حجم الورق')
    page_orientation = models.CharField(max_length=20, choices=PAGE_ORIENTATIONS, default='portrait', verbose_name='اتجاه الصفحة')
    font_family = models.CharField(max_length=50, choices=FONT_CHOICES, default='Cairo', verbose_name='نوع الخط العربي')
    font_size = models.CharField(max_length=10, choices=FONT_SIZES, default='13px', verbose_name='حجم الخط الأساسي')
    primary_color = models.CharField(max_length=20, default='#1e3a8a', verbose_name='اللون الأساسي للإطار والعناوين')
    secondary_color = models.CharField(max_length=20, default='#2563eb', verbose_name='اللون الثانوي')
    border_style = models.CharField(max_length=50, choices=BORDER_STYLES, default='classic_double', verbose_name='نمط إطار الصفحة')
    margin_top_mm = models.PositiveIntegerField(default=12, verbose_name='الهامش العلوي (مم)')
    margin_bottom_mm = models.PositiveIntegerField(default=12, verbose_name='الهامش السفلي (مم)')
    margin_left_mm = models.PositiveIntegerField(default=12, verbose_name='الهامش الأيسر (مم)')
    margin_right_mm = models.PositiveIntegerField(default=12, verbose_name='الهامش الأيمن (مم)')

    # ─── الترويسة والتذييل والعلامة المائية ───
    show_header = models.BooleanField(default=True, verbose_name='إظهار رأس الصفحة (Header)')
    header_logo = models.ImageField(upload_to='contracts/logos/', null=True, blank=True, verbose_name='شعار مخصص للترويسة')
    header_text_right = models.CharField(max_length=200, blank=True, verbose_name='نص رأس الصفحة (يمين)')
    header_text_left = models.CharField(max_length=200, blank=True, verbose_name='نص رأس الصفحة (يسار)')
    show_footer = models.BooleanField(default=True, verbose_name='إظهار تذييل الصفحة (Footer)')
    footer_text = models.TextField(blank=True, verbose_name='نص تذييل الصفحة')
    show_page_number = models.BooleanField(default=True, verbose_name='إظهار ترقيم الصفحات')
    watermark_text = models.CharField(max_length=100, blank=True, default='', verbose_name='نص العلامة المائية الشفافة')
    watermark_opacity = models.PositiveIntegerField(default=15, verbose_name='شفافية العلامة المائية (%)')

    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='تم الإنشاء بواسطة')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='تاريخ التحديث')

    class Meta:
        verbose_name = 'قالب عقد قانوني'
        verbose_name_plural = 'قوالب العقود القانونية'
        ordering = ['-is_default', 'name']

    def __str__(self):
        return f'{self.name} ({self.get_template_type_display()})'

    def save(self, *args, **kwargs):
        if self.is_default:
            ContractTemplate.objects.filter(is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)


class ContractClause(models.Model):
    """بنود العقد الديناميكية المرتبطة بالقالب"""
    template = models.ForeignKey(ContractTemplate, on_delete=models.CASCADE,
                                 related_name='clauses', verbose_name='القالب')
    clause_number_label = models.CharField(max_length=100, default='البند الأول', verbose_name='رقم / عنوان البند')
    title = models.CharField(max_length=255, verbose_name='مسمى البند')
    body = models.TextField(verbose_name='نص البند مع التاجات')
    order = models.PositiveIntegerField(default=1, verbose_name='الترتيب')
    is_mandatory = models.BooleanField(default=True, verbose_name='بند إلزامي')

    class Meta:
        verbose_name = 'بند العقد'
        verbose_name_plural = 'بنود العقود'
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.clause_number_label}: {self.title}'


class GeneratedContract(models.Model):
    """نسخة العقد المولد لكل عملية بيع / فاتورة"""
    STATUS_CHOICES = [
        ('draft', 'مسودة'),
        ('ready', 'جاهز للتوقيع والطباعة'),
        ('signed', 'موقع ومعتمد'),
        ('archived', 'مؤرشف'),
    ]

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE,
                                related_name='generated_contracts', verbose_name='العقد / الفاتورة')
    template = models.ForeignKey(ContractTemplate, on_delete=models.SET_NULL, null=True,
                                 related_name='generated_instances', verbose_name='القالب المستخدم')
    contract_title = models.CharField(max_length=255, verbose_name='عنوان وثيقة العقد')
    custom_clauses_snapshot = models.JSONField(default=dict, blank=True, verbose_name='النصوص والبنود في لحظة التوليد')
    rendered_html = models.TextField(blank=True, verbose_name='محتوى العقد النهائي HTML')
    version = models.PositiveIntegerField(default=1, verbose_name='رقم الإصدار')
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='ready', verbose_name='حالة العقد')
    pdf_file = models.FileField(upload_to='contracts/generated_pdfs/%Y/%m/', null=True, blank=True, verbose_name='ملف PDF')
    generated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='تم التوليد بواسطة')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ التوليد')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='تاريخ التحديث')

    class Meta:
        verbose_name = 'عقد بيع مولد'
        verbose_name_plural = 'العقود المولدة والأرشيف'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.contract_title} - {self.invoice.invoice_number} (v{self.version})'

