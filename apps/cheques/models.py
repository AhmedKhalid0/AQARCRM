from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from decimal import Decimal


class ChequePortfolio(models.Model):
    """حافظة إيداع الشيكات بالبنك"""
    PORTFOLIO_STATUS_CHOICES = [
        ('draft', 'مسودة'),
        ('sent_to_bank', 'أرسلت للبنك برسم التحصيل'),
        ('partially_collected', 'تم تحصيل جزء'),
        ('fully_collected', 'تم تحصيل الحافظة بالكامل'),
        ('closed', 'مغلقة'),
    ]

    portfolio_number = models.CharField(max_length=50, unique=True, verbose_name='رقم الحافظة')
    depositing_bank = models.CharField(max_length=150, verbose_name='البنك المودع به الحافظة')
    bank_account_number = models.CharField(max_length=100, blank=True, verbose_name='رقم حساب الشركة المودع به')
    submission_date = models.DateField(default=timezone.now, verbose_name='تاريخ تسليم الحافظة للبنك')
    status = models.CharField(
        max_length=25,
        choices=PORTFOLIO_STATUS_CHOICES,
        default='draft',
        verbose_name='حالة الحافظة'
    )
    total_amount = models.DecimalField(max_digits=14, decimal_places=0, default=0, verbose_name='إجمالي مبالغ الشيكات')
    cheques_count = models.PositiveIntegerField(default=0, verbose_name='عدد الشيكات')
    
    delivered_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='delivered_portfolios',
        verbose_name='المندوب المسلّم للبنك'
    )
    bank_receiver_name = models.CharField(max_length=150, blank=True, verbose_name='اسم مستلم البنك')
    bank_slip_attachment = models.FileField(
        upload_to='cheques/portfolios/',
        null=True,
        blank=True,
        verbose_name='صورة إيصال استلام البنك للحافظة'
    )
    notes = models.TextField(blank=True, verbose_name='ملاحظات الحافظة')
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_portfolios',
        verbose_name='أنشئت بواسطة'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'حافظة شيكات'
        verbose_name_plural = 'حوافظ الشيكات'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.portfolio_number} - {self.depositing_bank} ({self.get_status_display()})"

    @staticmethod
    def generate_portfolio_number():
        year = timezone.now().year
        last = ChequePortfolio.objects.filter(portfolio_number__startswith=f"PORT-{year}-").order_by('-id').first()
        if last:
            try:
                last_seq = int(last.portfolio_number.split('-')[-1])
                return f"PORT-{year}-{last_seq + 1:04d}"
            except Exception:
                pass
        return f"PORT-{year}-0001"

    def recalculate_totals(self):
        """إعادة احتساب إجمالي مبالغ وعدد الشيكات وحالة الحافظة"""
        cheques_qs = self.cheques.exclude(status='cancelled')
        self.cheques_count = cheques_qs.count()
        total = cheques_qs.aggregate(s=models.Sum('amount'))['s'] or Decimal('0')
        self.total_amount = total

        # Update status if all or some are collected
        if self.cheques_count > 0 and self.status != 'draft':
            collected_count = cheques_qs.filter(status='collected').count()
            if collected_count == self.cheques_count:
                self.status = 'fully_collected'
            elif collected_count > 0:
                self.status = 'partially_collected'
            else:
                self.status = 'sent_to_bank'

        self.save(update_fields=['cheques_count', 'total_amount', 'status', 'updated_at'])

    @property
    def collected_amount(self):
        return self.cheques.filter(status='collected').aggregate(s=models.Sum('amount'))['s'] or Decimal('0')

    @property
    def collected_count(self):
        return self.cheques.filter(status='collected').count()

    @property
    def progress_percentage(self):
        if self.total_amount > 0:
            return min(100, int((self.collected_amount / self.total_amount) * 100))
        return 0


class Cheque(models.Model):
    """الشيك العقاري"""
    CHEQUE_STATUS_CHOICES = [
        ('in_safe', 'بالخزينة / بالصندوق'),
        ('in_portfolio', 'بحافظة إيداع / برسم التحصيل'),
        ('collected', 'تم التحصيل / مصروف'),
        ('bounced', 'مرتد / مرفوض'),
        ('replaced', 'تم استبداله'),
        ('returned', 'مرتجع للعميل'),
        ('cancelled', 'ملغي'),
    ]

    cheque_number = models.CharField(max_length=100, db_index=True, verbose_name='رقم الشيك')
    invoice = models.ForeignKey(
        'payments.Invoice',
        on_delete=models.CASCADE,
        related_name='cheques',
        verbose_name='العقد المرتبط'
    )
    installment = models.ForeignKey(
        'payments.Installment',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cheques',
        verbose_name='القسط المرتبط بالعقد'
    )
    lead = models.ForeignKey(
        'leads.Lead',
        on_delete=models.CASCADE,
        related_name='cheques',
        verbose_name='العميل'
    )
    portfolio = models.ForeignKey(
        ChequePortfolio,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cheques',
        verbose_name='حافظة الإيداع البنكية'
    )
    
    bank_name = models.CharField(max_length=150, verbose_name='البنك المسحوب عليه (اسم البنك)')
    branch = models.CharField(max_length=100, blank=True, verbose_name='الفرع')
    drawer_name = models.CharField(max_length=200, verbose_name='اسم الساحب (صاحب الحساب)')
    drawer_account_no = models.CharField(max_length=100, blank=True, verbose_name='رقم حساب الساحب')
    amount = models.DecimalField(max_digits=14, decimal_places=0, verbose_name='مبلغ الشيك')
    due_date = models.DateField(db_index=True, verbose_name='تاريخ الاستحقاق')
    
    status = models.CharField(
        max_length=25,
        choices=CHEQUE_STATUS_CHOICES,
        default='in_safe',
        db_index=True,
        verbose_name='حالة الشيك'
    )
    collection_date = models.DateField(null=True, blank=True, verbose_name='تاريخ التحصيل والصرف الفعلي')
    bounce_date = models.DateField(null=True, blank=True, verbose_name='تاريخ الارتداد')
    bounce_reason = models.CharField(max_length=255, blank=True, verbose_name='سبب الارتداد / الرفض')
    
    replacement_cheque = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='replaced_cheques',
        verbose_name='الشيك البديل الجديد'
    )
    cheque_image = models.ImageField(
        upload_to='cheques/images/',
        null=True,
        blank=True,
        verbose_name='صورة الشيك'
    )
    notes = models.TextField(blank=True, verbose_name='ملاحظات الشيك')
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_cheques',
        verbose_name='أضيف بواسطة'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'شيك'
        verbose_name_plural = 'الشيكات'
        ordering = ['due_date', 'id']
        indexes = [
            models.Index(fields=['status', 'due_date'], name='idx_cheque_status_due'),
            models.Index(fields=['lead', 'status'], name='idx_cheque_lead_status'),
            models.Index(fields=['invoice', 'status'], name='idx_cheque_invoice_status'),
        ]

    def __str__(self):
        return f"شيك رقم {self.cheque_number} - {self.lead.full_name} ({self.amount:,.0f} ج.م)"

    @property
    def is_due_soon(self):
        """فحص ما إذا كان الشيك يستحق خلال 7 أيام ولم يتم تحصيله"""
        if self.status in ['in_safe', 'in_portfolio']:
            diff = (self.due_date - timezone.now().date()).days
            return 0 <= diff <= 7
        return False

    @property
    def is_overdue_uncollected(self):
        """شيك تجاوز تاريخ استحقاقه ولم يتم تحصيله"""
        if self.status in ['in_safe', 'in_portfolio']:
            return self.due_date < timezone.now().date()
        return False


class ChequeActionLog(models.Model):
    """سجل تاريخ وحركات الشيك (Audit Trail)"""
    ACTION_CHOICES = [
        ('created', 'إنشاء الشيك'),
        ('added_to_portfolio', 'إضافة لحافظة بنكية'),
        ('removed_from_portfolio', 'إزالة من الحافظة'),
        ('sent_to_bank', 'إرسال للبنك برسم التحصيل'),
        ('collected', 'تحصيل وصرف الشيك'),
        ('bounced', 'ارتداد ورفض الشيك'),
        ('replaced', 'استبدال الشيك'),
        ('returned', 'إرجاع الشيك للعميل'),
        ('cancelled', 'إلغاء الشيك'),
        ('edited', 'تعديل بيانات الشيك'),
    ]

    cheque = models.ForeignKey(
        Cheque,
        on_delete=models.CASCADE,
        related_name='action_logs',
        verbose_name='الشيك'
    )
    action = models.CharField(max_length=35, choices=ACTION_CHOICES, verbose_name='نوع الحركة')
    performed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='الموظف المسؤول'
    )
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name='وقت الحركة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات الحركة')

    class Meta:
        verbose_name = 'سجل حركة شيك'
        verbose_name_plural = 'سجل حركات الشيكات'
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.cheque.cheque_number} - {self.get_action_display()} ({self.timestamp:%Y-%m-%d %H:%M})"
