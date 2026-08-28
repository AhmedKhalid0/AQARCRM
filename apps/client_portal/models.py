"""
AQAR CRM - Client Portal & Post-Sales Models
Enterprise multi-tenant client experience: buyer self-service, financial ledger,
construction progress milestones, digital snagging & handover, and post-sales ticketing.
"""
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.crypto import get_random_string
import uuid
import datetime


class ClientAccount(models.Model):
    """
    حساب المشتري في البوابة الذاتية.
    يرتبط تلقائياً ببيانات العميل (Lead) وفواتيره وعقوده.
    """
    lead = models.OneToOneField(
        'leads.Lead',
        on_delete=models.CASCADE,
        related_name='client_account',
        verbose_name="سجل العميل"
    )
    phone = models.CharField(max_length=50, db_index=True, verbose_name="رقم الهاتف المسجل")
    email = models.EmailField(blank=True, verbose_name="البريد الإلكتروني")
    pin_code = models.CharField(max_length=128, blank=True, verbose_name="رمز المرور السريع (PIN)")
    is_active = models.BooleanField(default=True, verbose_name="نشط")
    is_verified = models.BooleanField(default=True, verbose_name="موثق")
    last_login = models.DateTimeField(null=True, blank=True, verbose_name="آخر تسجيل دخول")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإنشاء")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="تاريخ التحديث")

    class Meta:
        verbose_name = "حساب مشتري"
        verbose_name_plural = "حسابات المشترين"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.lead.full_name} ({self.phone})"

    @property
    def full_name(self):
        return self.lead.full_name

    def get_invoices(self):
        """إرجاع فواتير وعقود هذا المشتري"""
        from apps.payments.models import Invoice
        return Invoice.objects.filter(lead=self.lead).select_related('unit', 'unit__project').order_by('-contract_date')


class ClientOTP(models.Model):
    """
    رموز التحقق المؤقتة لتسجيل دخول المشتري بالهاتف.
    """
    phone = models.CharField(max_length=50, db_index=True, verbose_name="رقم الهاتف")
    code = models.CharField(max_length=6, verbose_name="رمز التحقق (OTP)")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="وقت الإرسال")
    expires_at = models.DateTimeField(verbose_name="وقت انتهاء الصلاحية")
    is_used = models.BooleanField(default=False, verbose_name="تم الاستخدام")
    attempts = models.PositiveSmallIntegerField(default=0, verbose_name="عدد المحاولات")

    class Meta:
        verbose_name = "رمز تحقق OTP"
        verbose_name_plural = "رموز التحقق OTP"
        ordering = ['-created_at']

    def __str__(self):
        return f"OTP {self.phone} - {self.code}"

    @property
    def is_valid(self):
        return not self.is_used and timezone.now() <= self.expires_at and self.attempts < 5

    @classmethod
    def generate_otp(cls, phone, validity_minutes=5):
        """توليد رمز OTP عشوائي من 6 أرقام مع صلاحية محددة"""
        # Invalidate previous unused codes for this phone
        cls.objects.filter(phone=phone, is_used=False).update(is_used=True)
        
        code = get_random_string(length=6, allowed_chars='0123456789')
        expires_at = timezone.now() + datetime.timedelta(minutes=validity_minutes)
        return cls.objects.create(
            phone=phone,
            code=code,
            expires_at=expires_at
        )


class ConstructionMilestone(models.Model):
    """
    مراحل وتحديثات البناء الميدانية للمشروع.
    تظهر للمشترين لمتابعة تقدم أعمال الإنشاءات مدعومة بالصور المرفوعة على R2.
    """
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='construction_milestones',
        verbose_name="المشروع"
    )
    title = models.CharField(max_length=200, verbose_name="عنوان المرحلة / التحديث")
    description = models.TextField(verbose_name="تفاصيل الأعمال المنجزة")
    completion_percentage = models.PositiveIntegerField(
        default=0,
        verbose_name="نسبة الإنجاز الإجمالية %",
        help_text="من 0 إلى 100%"
    )
    milestone_date = models.DateField(default=timezone.now, verbose_name="تاريخ التحديث")
    cover_image = models.ImageField(
        upload_to='construction/covers/',
        null=True, blank=True,
        verbose_name="صورة الغلاف الرئيسية"
    )
    media_gallery = models.JSONField(
        default=list,
        blank=True,
        verbose_name="معرض الصور ومقاطع الدرون (روابط Cloudflare R2)"
    )
    is_published = models.BooleanField(default=True, verbose_name="منشور في بوابة المشترين")
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        verbose_name="أضيف بواسطة"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإضافة")

    class Meta:
        verbose_name = "مرحلة وتحديث إنشائي"
        verbose_name_plural = "المراحل والتحديثات الإنشائية"
        ordering = ['-milestone_date', '-created_at']

    def __str__(self):
        return f"{self.project.name} - {self.title} ({self.completion_percentage}%)"


class HandoverSession(models.Model):
    """
    جلسة فحص واستلام الوحدة المتعاقد عليها (Handover & Inspection Protocol).
    """
    STATUS_CHOICES = (
        ('scheduled', 'موعد محدد للمعاينـة'),
        ('in_inspection', 'جاري الفحص والمعاينـة الميدانية'),
        ('snagging_pending', 'توجد ملاحظات قيد المعالجة والإصلاح'),
        ('accepted', 'تم الاستلام بنجاح واعتماد المحضر'),
        ('rejected', 'مرفوض - إعادة المعاينة لاحقاً'),
    )

    invoice = models.OneToOneField(
        'payments.Invoice',
        on_delete=models.CASCADE,
        related_name='handover_session',
        verbose_name="عقد / فاتورة الوحدة"
    )
    scheduled_date = models.DateTimeField(null=True, blank=True, verbose_name="موعد المعاينة والاستلام")
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default='scheduled',
        verbose_name="حالة جلسة الاستلام"
    )
    engineer_name = models.CharField(max_length=150, blank=True, verbose_name="مهندس الاستلام المشرف")
    engineer_notes = models.TextField(blank=True, verbose_name="ملاحظات المهندس الإنشائي")
    client_notes = models.TextField(blank=True, verbose_name="ملاحظات المشتري")
    client_signature = models.ImageField(
        upload_to='handovers/signatures/',
        null=True, blank=True,
        verbose_name="توقيع العميل الإلكتروني"
    )
    signed_handover_doc = models.FileField(
        upload_to='handovers/docs/',
        null=True, blank=True,
        verbose_name="محضر الاستلام الموقع (PDF)"
    )
    handover_date = models.DateField(null=True, blank=True, verbose_name="تاريخ التسليم الفعلي")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "جلسة استلام ومعاينة"
        verbose_name_plural = "جلسات الاستلام والمعاينة"
        ordering = ['-scheduled_date', '-created_at']

    def __str__(self):
        return f"استلام وحدة: {self.invoice.unit.unit_number} - {self.invoice.lead.full_name}"

    @property
    def open_snags_count(self):
        return self.snag_items.filter(status__in=['open', 'in_progress']).count()

    @property
    def total_snags_count(self):
        return self.snag_items.count()


class SnagItem(models.Model):
    """
    بند ملاحظة فنية وتشطيبات أثناء معاينة الاستلام (Digital Snag / Punch Item).
    """
    CATEGORY_CHOICES = (
        ('paint', 'دهانات وتشطيب جدران'),
        ('plumbing', 'سباكة وأدوات صحية'),
        ('electrical', 'كهرباء وإنارة ومفاتيح'),
        ('carpentry', 'نجارة وأبواب وخزائن'),
        ('aluminum', 'ألوميتال وواجهات وزجاج'),
        ('tiles', 'أرضيات وسيراميك ورخام'),
        ('hvac', 'تكييف وتهوية وصرف تكييفات'),
        ('other', 'ملاحظات فنية أخرى'),
    )

    STATUS_CHOICES = (
        ('open', 'مفتوحة (قيد المراجعة)'),
        ('in_progress', 'قيد الإصلاح والمعالجة'),
        ('resolved', 'تم الإصلاح بنجاح'),
        ('rejected', 'مرفوضة (خارج نطاق الضمان)'),
    )

    session = models.ForeignKey(
        HandoverSession,
        on_delete=models.CASCADE,
        related_name='snag_items',
        verbose_name="جلسة الاستلام"
    )
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, verbose_name="قسم الملاحظة")
    location = models.CharField(max_length=150, verbose_name="مكان الملاحظة داخل الوحدة (مثال: المطبخ / الحمام الرئيسي)")
    description = models.TextField(verbose_name="وصف العيب أو الملاحظة الفنية")
    photo = models.ImageField(
        upload_to='handovers/snags/',
        null=True, blank=True,
        verbose_name="صورة الملاحظة عند المعاينة"
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='open',
        verbose_name="حالة الملاحظة"
    )
    resolution_notes = models.TextField(blank=True, verbose_name="تفاصيل المعالجة والإصلاح")
    resolved_photo = models.ImageField(
        upload_to='handovers/resolved/',
        null=True, blank=True,
        verbose_name="صورة بعد الإصلاح"
    )
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name="تاريخ الإصلاح")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ التسجيل")

    class Meta:
        verbose_name = "بند ملاحظة فنية (Snag)"
        verbose_name_plural = "قائمة الملاحظات الفنية (Snagging List)"
        ordering = ['status', '-created_at']

    def __str__(self):
        return f"{self.get_category_display()} - {self.location} ({self.get_status_display()})"


class PostSaleTicket(models.Model):
    """
    تذاكر طلبات وخدمات ما بعد البيع (Customer Service & Warranty Claims).
    """
    TICKET_TYPE_CHOICES = (
        ('clearance', 'طلب مخالصة وشهادة سداد رسمي'),
        ('resale', 'طلب تنازل / إعادة بيع للوحدة'),
        ('modification', 'طلب تعديل معماري أو باقة تشطيب'),
        ('maintenance', 'بلاغ صيانة وضمان الوحدة'),
        ('inquiry', 'استفسار عام أو متابعة'),
        ('complaint', 'شكوى أو مقترح'),
    )

    PRIORITY_CHOICES = (
        ('low', 'منخفضة'),
        ('medium', 'متوسطة'),
        ('high', 'مرتفعة'),
        ('urgent', 'عاجلة جداً'),
    )

    STATUS_CHOICES = (
        ('open', 'جديدة (مفتوحة)'),
        ('in_progress', 'قيد المعالجة والتحقق'),
        ('waiting_client', 'بانتظار رد المشتري'),
        ('resolved', 'تم الحل والمعالجة'),
        ('closed', 'مغلقة'),
    )

    ticket_number = models.CharField(max_length=50, unique=True, verbose_name="رقم التذكرة")
    client_account = models.ForeignKey(
        ClientAccount,
        on_delete=models.CASCADE,
        related_name='tickets',
        verbose_name="حساب المشتري"
    )
    invoice = models.ForeignKey(
        'payments.Invoice',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='post_sale_tickets',
        verbose_name="الوحدة المتعلقة بالطلب"
    )
    ticket_type = models.CharField(max_length=30, choices=TICKET_TYPE_CHOICES, verbose_name="نوع الطلب")
    subject = models.CharField(max_length=200, verbose_name="موضوع التذكرة")
    description = models.TextField(verbose_name="تفاصيل الطلب")
    attachment = models.FileField(
        upload_to='tickets/attachments/',
        null=True, blank=True,
        verbose_name="مرفقات الطلب"
    )
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium', verbose_name="الأولوية")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open', verbose_name="حالة التذكرة")
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='assigned_post_sale_tickets',
        verbose_name="الموظف المسؤول"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإنشاء")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="تاريخ آخر تحديث")

    class Meta:
        verbose_name = "تذكرة خدمة ما بعد البيع"
        verbose_name_plural = "تذاكر وطلبات ما بعد البيع"
        ordering = ['-created_at']

    def __str__(self):
        return f"#{self.ticket_number} - {self.subject} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        if not self.ticket_number:
            # Generate unique ticket reference: TKT-YYYYMM-XXXX
            prefix = timezone.now().strftime('TKT-%Y%m-')
            rand_suffix = get_random_string(length=4, allowed_chars='1234567890')
            self.ticket_number = f"{prefix}{rand_suffix}"
        super().save(*args, **kwargs)


class TicketComment(models.Model):
    """
    سجل المحادثات والردود والمرفقات على تذكرة ما بعد البيع.
    """
    ticket = models.ForeignKey(
        PostSaleTicket,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name="التذكرة"
    )
    author_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        verbose_name="كاتب الرد من فريق العمل"
    )
    author_client = models.ForeignKey(
        ClientAccount,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        verbose_name="كاتب الرد من المشترين"
    )
    message = models.TextField(verbose_name="نص الرسالة / الرد")
    attachment = models.FileField(
        upload_to='tickets/comments/',
        null=True, blank=True,
        verbose_name="مرفق إضافي"
    )
    is_internal_note = models.BooleanField(
        default=False,
        verbose_name="ملاحظة داخلية (مرئية لفريق العمل فقط)"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الرد")

    class Meta:
        verbose_name = "رد على تذكرة"
        verbose_name_plural = "ردود التذاكر"
        ordering = ['created_at']

    def __str__(self):
        author = self.author_user.get_full_name() if self.author_user else (self.author_client.full_name if self.author_client else "نظام")
        return f"رد من {author} على {self.ticket.ticket_number}"
