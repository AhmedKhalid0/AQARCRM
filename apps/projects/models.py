"""
Projects App - Project and Unit management.
"""
from django.db import models
from django.contrib.auth.models import User


class UnitType(models.Model):
    """نوع الوحدة - ديناميكي"""
    name = models.CharField(max_length=100, unique=True, verbose_name='Name')
    name_ar = models.CharField(max_length=100, verbose_name='الاسم بالعربية')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'نوع وحدة'
        verbose_name_plural = 'أنواع الوحدات'
        ordering = ['name_ar']

    def __str__(self):
        return self.name_ar


class UnitStatus(models.Model):
    """حالة الوحدة - ديناميكية"""
    name = models.CharField(max_length=100, unique=True, verbose_name='Name')
    name_ar = models.CharField(max_length=100, verbose_name='الاسم بالعربية')
    color = models.CharField(max_length=7, default='#6c757d', verbose_name='اللون')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'حالة وحدة'
        verbose_name_plural = 'حالات الوحدات'
        ordering = ['order']

    def __str__(self):
        return self.name_ar


class Project(models.Model):
    """مشروع عقاري"""
    name = models.CharField(max_length=200, verbose_name='اسم المشروع')
    location = models.CharField(max_length=300, verbose_name='الموقع')
    description = models.TextField(blank=True, verbose_name='الوصف')
    developer = models.CharField(max_length=200, blank=True,
                                 verbose_name='المطور العقاري',
                                 help_text='اسم شركة التطوير')
    is_own_project = models.BooleanField(default=True,
                                         verbose_name='مشروع الشركة',
                                         help_text='مشروعنا أم مشروع مطور خارجي')
    logo = models.ImageField(upload_to='projects/logos/', blank=True, null=True,
                             verbose_name='الشعار')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                   related_name='created_projects',
                                   verbose_name='أضيف بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'مشروع'
        verbose_name_plural = 'المشاريع'
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    @property
    def total_units(self):
        return self.units.filter(is_active=True).count()

    @property
    def available_units(self):
        return self.units.filter(
            is_active=True,
            status__name='Available'
        ).count()

    @property
    def sold_units(self):
        return self.units.filter(
            is_active=True,
            status__name='Sold'
        ).count()

    @property
    def reserved_units(self):
        return self.units.filter(
            is_active=True,
            status__name='Reserved'
        ).count()

    @property
    def resale_units(self):
        return self.units.filter(
            is_active=True,
            is_resale=True
        ).count()

    @property
    def sold_percentage(self):
        tot = self.total_units
        if tot > 0:
            return round((self.sold_units / tot) * 100)
        return 0

    @property
    def min_price(self):
        from django.db.models import Min
        return self.units.filter(is_active=True, price__gt=0).aggregate(Min('price'))['price__min']

    @property
    def max_price(self):
        from django.db.models import Max
        return self.units.filter(is_active=True, price__gt=0).aggregate(Max('price'))['price__max']

    @property
    def overall_construction_progress(self):
        """Calculates weighted or average construction progress percentage across milestones."""
        milestones = self.milestones.all()
        if not milestones.exists():
            return 0
        total_weight = sum(m.weight_percentage for m in milestones)
        if total_weight > 0:
            weighted_sum = sum(m.progress_percentage * m.weight_percentage for m in milestones)
            return round(weighted_sum / total_weight)
        else:
            total_prog = sum(m.progress_percentage for m in milestones)
            return round(total_prog / milestones.count())

    @property
    def active_launch(self):
        """Returns the current active sales launch if any."""
        return self.launches.filter(status='active').first() or self.launches.first()

    @property
    def completed_milestones_count(self):
        return self.milestones.filter(models.Q(status='completed') | models.Q(progress_percentage=100)).count()


class ProjectLaunch(models.Model):
    """طرح أو مرحلة بيعية للمشروع (Sales Release / Launch Phase)"""
    STATUS_CHOICES = [
        ('upcoming', 'قادم / معلن عنه'),
        ('active', 'مفتوح للبيع والحجز (Active Launch)'),
        ('sold_out', 'مباع بالكامل (Sold Out)'),
        ('closed', 'تم إغلاق الطرح'),
        ('paused', 'معلق مؤقتاً'),
    ]

    project = models.ForeignKey(
        Project, on_delete=models.CASCADE,
        related_name='launches', verbose_name='المشروع'
    )
    name = models.CharField(
        max_length=200, verbose_name='اسم الطرح / المرحلة البيعية',
        help_text='مثال: الطرح الأول - المرحلة الافتتاحية'
    )
    code = models.CharField(
        max_length=50, blank=True, verbose_name='كود الطرح',
        help_text='مثال: PH-01 أو LCH-1'
    )
    launch_date = models.DateField(verbose_name='تاريخ فتح البيع')
    end_date = models.DateField(null=True, blank=True, verbose_name='تاريخ انتهاء الطرح')
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='active',
        verbose_name='حالة الطرح'
    )
    target_sales_revenue = models.DecimalField(
        max_digits=14, decimal_places=0, default=0, blank=True,
        verbose_name='المبيعات المستهدفة (ج.م)'
    )
    pricing_terms = models.TextField(
        blank=True, verbose_name='شروط وتسهيلات الدفع الخاصة بالطرح',
        help_text='مثال: مقدم 10% وتقسيط حتى 7 سنوات'
    )
    notes = models.TextField(blank=True, verbose_name='ملاحظات وتفاصيل إضافية')
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='أضيف بواسطة'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'طرح بيعي للمشروع'
        verbose_name_plural = 'طروحات ومراحل بيع المشاريع'
        ordering = ['-launch_date', '-created_at']

    def __str__(self):
        return f"{self.project.name} - {self.name}"

    @property
    def total_units(self):
        return self.units.filter(is_active=True).count()

    @property
    def available_units(self):
        return self.units.filter(is_active=True, status__name='Available').count()

    @property
    def sold_units(self):
        return self.units.filter(is_active=True, status__name='Sold').count()

    @property
    def reserved_units(self):
        return self.units.filter(is_active=True, status__name='Reserved').count()

    @property
    def sold_percentage(self):
        tot = self.total_units
        if tot > 0:
            return round((self.sold_units / tot) * 100, 1)
        return 0

    @property
    def total_sales_value(self):
        from django.db.models import Sum
        val = self.units.filter(is_active=True, status__name='Sold').aggregate(Sum('price'))['price__sum']
        return val or 0

    @property
    def target_achievement_percentage(self):
        if self.target_sales_revenue and self.target_sales_revenue > 0:
            return round((float(self.total_sales_value) / float(self.target_sales_revenue)) * 100, 1)
        return 0


class ProjectMilestone(models.Model):
    """مرحلة تنفيذ إنشائي للمشروع (Construction Milestone / Phase)"""
    STATUS_CHOICES = [
        ('not_started', 'لم تبدأ بعد'),
        ('in_progress', 'قيد التنفيذ والعمل'),
        ('completed', 'مكتملة بنجاح'),
        ('delayed', 'متأخرة عن الجدول'),
        ('on_hold', 'معلقة مؤقتاً'),
    ]

    project = models.ForeignKey(
        Project, on_delete=models.CASCADE,
        related_name='milestones', verbose_name='المشروع'
    )
    title = models.CharField(
        max_length=200, verbose_name='اسم مرحلة التنفيذ',
        help_text='مثال: الحفر والأساسات، الهيكل الخرساني، التشطيبات والمرافق'
    )
    description = models.TextField(blank=True, verbose_name='وصف الأعمال والتفاصيل الفنية')
    order = models.PositiveIntegerField(default=1, verbose_name='ترتيب المرحلة')
    target_start_date = models.DateField(null=True, blank=True, verbose_name='تاريخ البدء المستهدف')
    target_completion_date = models.DateField(null=True, blank=True, verbose_name='تاريخ الانتهاء المستهدف')
    actual_completion_date = models.DateField(null=True, blank=True, verbose_name='تاريخ الانتهاء الفعلي')
    progress_percentage = models.PositiveIntegerField(
        default=0, verbose_name='نسبة إنجاز المرحلة (%)',
        help_text='من 0 إلى 100%'
    )
    weight_percentage = models.PositiveIntegerField(
        default=0, verbose_name='الوزن النسبي في المشروع (%)',
        help_text='وزن هذه المرحلة من إجمالي تنفيذ المشروع'
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='not_started',
        verbose_name='حالة المرحلة'
    )
    contractor_name = models.CharField(
        max_length=200, blank=True, verbose_name='المقاول / الشركة المنفذة'
    )
    featured_image = models.ImageField(
        upload_to='projects/milestones/', blank=True, null=True,
        verbose_name='صورة توثيق الإنجاز'
    )
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='سجلت بواسطة'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'مرحلة تنفيذ إنشائي'
        verbose_name_plural = 'مراحل التنفيذ الإنشائي'
        ordering = ['order', 'target_start_date', 'created_at']

    def __str__(self):
        return f"{self.project.name} - {self.title} ({self.progress_percentage}%)"

    @property
    def is_completed(self):
        return self.status == 'completed' or self.progress_percentage >= 100


class MilestoneProgressUpdate(models.Model):
    """سجل التحديث الميداني والصور لمرحلة التنفيذ"""
    milestone = models.ForeignKey(
        ProjectMilestone, on_delete=models.CASCADE,
        related_name='progress_updates', verbose_name='المرحلة'
    )
    progress_percentage = models.PositiveIntegerField(verbose_name='نسبة الإنجاز المسجلة (%)')
    notes = models.TextField(verbose_name='ملاحظات وتقرير الإنجاز الميداني')
    photo = models.ImageField(
        upload_to='projects/milestones/updates/', blank=True, null=True,
        verbose_name='صورة توثيق الموقع'
    )
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='سجل التحديث بواسطة'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ التحديث')

    class Meta:
        verbose_name = 'تحديث إنجاز مرحلة'
        verbose_name_plural = 'سجل تحديثات الإنجاز'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.milestone.title} - {self.progress_percentage}% ({self.created_at.strftime('%Y-%m-%d')})"


class ProjectImage(models.Model):
    """صور المشروع"""
    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                related_name='images', verbose_name='المشروع')
    image = models.ImageField(upload_to='projects/images/', verbose_name='الصورة')
    caption = models.CharField(max_length=200, blank=True, verbose_name='التعليق')
    is_primary = models.BooleanField(default=False, verbose_name='صورة رئيسية')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')

    class Meta:
        verbose_name = 'صورة مشروع'
        verbose_name_plural = 'صور المشاريع'
        ordering = ['order']

    def __str__(self):
        return f'{self.project.name} - {self.caption or "صورة"}'


class ProjectFile(models.Model):
    """ملفات المشروع — مخططات، PDF، عقود، إلخ"""
    FILE_TYPE_CHOICES = [
        ('masterplan', 'مخطط رئيسي'),
        ('brochure', 'بروشور'),
        ('contract', 'عقد نموذجي'),
        ('pricelist', 'قائمة أسعار'),
        ('other', 'أخرى'),
    ]
    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                related_name='files', verbose_name='المشروع')
    file = models.FileField(upload_to='projects/files/', verbose_name='الملف')
    title = models.CharField(max_length=200, verbose_name='عنوان الملف')
    file_type = models.CharField(max_length=20, choices=FILE_TYPE_CHOICES,
                                  default='other', verbose_name='نوع الملف')
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                     verbose_name='رفع بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'ملف مشروع'
        verbose_name_plural = 'ملفات المشاريع'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.project.name} - {self.title}'

    @property
    def extension(self):
        import os
        return os.path.splitext(self.file.name)[1].lower()

    @property
    def is_image(self):
        return self.extension in ['.jpg', '.jpeg', '.png', '.gif', '.webp']

    @property
    def is_pdf(self):
        return self.extension == '.pdf'


class Unit(models.Model):
    """وحدة عقارية"""
    project = models.ForeignKey(Project, on_delete=models.CASCADE,
                                related_name='units', verbose_name='المشروع')
    unit_number = models.CharField(max_length=50, verbose_name='رقم الوحدة')
    unit_type = models.ForeignKey(UnitType, on_delete=models.PROTECT,
                                  related_name='units', verbose_name='نوع الوحدة')
    status = models.ForeignKey(UnitStatus, on_delete=models.PROTECT,
                               related_name='units', verbose_name='الحالة')
    area = models.DecimalField(max_digits=10, decimal_places=2,
                               verbose_name='المساحة (م²)')
    price = models.DecimalField(max_digits=12, decimal_places=0,
                                verbose_name='السعر')
    bedrooms = models.PositiveIntegerField(default=0, verbose_name='غرف النوم')
    bathrooms = models.PositiveIntegerField(default=0, verbose_name='الحمامات')
    floor = models.CharField(max_length=20, blank=True, verbose_name='الطابق')
    building = models.CharField(max_length=50, blank=True, verbose_name='رقم/اسم العمارة أو البلوك')
    view = models.CharField(max_length=100, blank=True, verbose_name='الإطلالة')
    description = models.TextField(blank=True, verbose_name='الوصف')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    is_public = models.BooleanField(default=False, verbose_name='عرض عام',
                                     help_text='السماح بعرض الوحدة في الروابط العامة')
    client = models.ForeignKey('leads.Lead', on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='units', verbose_name='العميل المرتبط')
    launch = models.ForeignKey('ProjectLaunch', on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='units', verbose_name='الطرح / مرحلة البيع')

    # ─── Resale Fields (إعادة البيع) ───
    is_resale = models.BooleanField(default=False, verbose_name='وحدة إعادة بيع (Resale)')
    resale_owner_name = models.CharField(max_length=200, blank=True, verbose_name='اسم المالك الحالي')
    resale_owner_phone = models.CharField(max_length=20, blank=True, verbose_name='هاتف المالك')
    resale_owner_client = models.ForeignKey(
        'leads.Lead', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='resale_units', verbose_name='العميل المالك المسجل'
    )
    original_contract_price = models.DecimalField(
        max_digits=14, decimal_places=0, null=True, blank=True, verbose_name='سعر الشراء الأصلي'
    )
    paid_amount_to_developer = models.DecimalField(
        max_digits=14, decimal_places=0, null=True, blank=True, verbose_name='المدفوع للمطور حتى الآن'
    )
    over_price = models.DecimalField(
        max_digits=14, decimal_places=0, null=True, blank=True, verbose_name='قيمة الأوفر المطلوب (المكسب)'
    )
    remaining_installments_amount = models.DecimalField(
        max_digits=14, decimal_places=0, null=True, blank=True, verbose_name='المتبقي من أقساط للمطور'
    )
    MAINTENANCE_CHOICES = [
        ('paid', 'مدفوعة بالكامل'),
        ('unpaid', 'غير مدفوعة'),
        ('included', 'مضمنة بالسعر المطلوب'),
    ]
    maintenance_deposit_status = models.CharField(
        max_length=50, blank=True, choices=MAINTENANCE_CHOICES, verbose_name='موقف وديعة الصيانة'
    )
    commission_amount = models.DecimalField(
        max_digits=12, decimal_places=0, null=True, blank=True, verbose_name='عمولة الشركة المقررة'
    )
    resale_listed_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الطرح للريسيل')

    # ─── Quick Reservation Fields ───
    reservation_deposit = models.DecimalField(
        max_digits=12, decimal_places=0, null=True, blank=True, verbose_name='مبلغ جدية الحجز'
    )
    reservation_expires_at = models.DateField(
        null=True, blank=True, verbose_name='تاريخ انتهاء الحجز'
    )
    reserved_by = models.ForeignKey(
        'auth.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reserved_units', verbose_name='حُجزت بواسطة'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total_resale_required_cash(self):
        """Cash required upfront from buyer: Paid amount + Over price."""
        if not self.is_resale:
            return None
        paid = self.paid_amount_to_developer or 0
        over = self.over_price or 0
        return paid + over

    @property
    def total_resale_price(self):
        """Total price for resale unit: Required cash + Remaining installments."""
        if not self.is_resale:
            return self.price
        cash = self.total_resale_required_cash or 0
        rem = self.remaining_installments_amount or 0
        return cash + rem if (cash + rem) > 0 else self.price

    @property
    def latest_contract(self):
        """Return the latest active/completed contract/invoice for this unit."""
        return self.invoices.exclude(status='cancelled').select_related('lead').order_by('-created_at').first()

    @property
    def auto_resale_data(self):
        """Extract initial resale data automatically from the latest contract or linked client."""
        contract = self.latest_contract
        if contract and contract.lead:
            owner_name = contract.lead.full_name
            owner_phone = contract.lead.phone
            orig_price = contract.total_amount
            paid = contract.paid_amount
            remaining = contract.remaining_amount
            client = contract.lead
        elif self.client:
            owner_name = self.client.full_name
            owner_phone = self.client.phone
            orig_price = self.price
            paid = 0
            remaining = self.price
            client = self.client
        else:
            owner_name = self.resale_owner_name
            owner_phone = self.resale_owner_phone
            orig_price = self.original_contract_price or self.price
            paid = self.paid_amount_to_developer or 0
            remaining = self.remaining_installments_amount or 0
            client = self.resale_owner_client

        return {
            'owner_name': owner_name or '',
            'owner_phone': owner_phone or '',
            'orig_price': orig_price or self.price,
            'paid': paid or 0,
            'remaining': remaining or 0,
            'client': client,
        }

    class Meta:
        verbose_name = 'وحدة'
        verbose_name_plural = 'الوحدات'
        unique_together = [('project', 'unit_number')]
        ordering = ['unit_number']
        indexes = [
            models.Index(fields=['project', 'status'], name='idx_unit_project_status'),
            models.Index(fields=['price'], name='idx_unit_price'),
            models.Index(fields=['unit_type', 'status'], name='idx_unit_type_status'),
        ]

    def __str__(self):
        return f'{self.unit_number} - {self.project.name}'


class UnitPricing(models.Model):
    """أسعار الوحدة حسب طريقة الدفع — كاش / تقسيط / تقسيط طويل"""
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE,
                             related_name='pricing_plans', verbose_name='الوحدة')
    label = models.CharField(max_length=100, verbose_name='وصف السعر',
                             help_text='مثال: كاش، تقسيط 3 سنوات، تقسيط 5 سنوات')
    price = models.DecimalField(max_digits=14, decimal_places=0, verbose_name='السعر')
    is_default = models.BooleanField(default=False, verbose_name='السعر الافتراضي')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'سعر وحدة'
        verbose_name_plural = 'أسعار الوحدات'
        ordering = ['price']

    def __str__(self):
        return f'{self.unit} - {self.label}: {self.price}'


class UnitImage(models.Model):
    """صور الوحدة"""
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE,
                             related_name='images', verbose_name='الوحدة')
    image = models.ImageField(upload_to='units/images/', verbose_name='الصورة')
    caption = models.CharField(max_length=200, blank=True, verbose_name='التعليق')
    is_primary = models.BooleanField(default=False, verbose_name='صورة رئيسية')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')

    class Meta:
        verbose_name = 'صورة وحدة'
        verbose_name_plural = 'صور الوحدات'
        ordering = ['-is_primary', 'order']

    def __str__(self):
        return f'{self.unit} - {self.caption or "صورة"}'


class UnitAttachment(models.Model):
    """مرفقات الوحدة (ملفات PDF، مستندات، إلخ)"""
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE,
                             related_name='attachments', verbose_name='الوحدة')
    file = models.FileField(upload_to='units/attachments/', verbose_name='الملف')
    title = models.CharField(max_length=200, verbose_name='عنوان الملف')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مرفق وحدة'
        verbose_name_plural = 'مرفقات الوحدات'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.unit} - {self.title}'

    @property
    def extension(self):
        import os
        return os.path.splitext(self.file.name)[1].lower()


class UnitFeature(models.Model):
    """مميزات الوحدة — التشطيب، الإطلالة، الموقع، إلخ."""

    ICON_CHOICES = [
        ('bi-brush', 'تشطيب'),
        ('bi-eye', 'إطلالة'),
        ('bi-geo-alt', 'موقع'),
        ('bi-sun', 'إضاءة'),
        ('bi-wind', 'تهوية'),
        ('bi-shield-check', 'أمان'),
        ('bi-car-front', 'مواقف'),
        ('bi-tree', 'حديقة'),
        ('bi-water', 'مسبح'),
        ('bi-building', 'مرافق'),
        ('bi-wifi', 'تقنية'),
        ('bi-thermometer-half', 'تكييف'),
        ('bi-door-open', 'مدخل'),
        ('bi-hammer', 'بناء'),
        ('bi-star', 'ميزة أخرى'),
    ]

    unit = models.ForeignKey(Unit, on_delete=models.CASCADE,
                             related_name='features', verbose_name='الوحدة')
    label = models.CharField(max_length=100, verbose_name='الميزة',
                             help_text='مثال: التشطيب، الإطلالة، الموقع')
    value = models.CharField(max_length=200, verbose_name='القيمة',
                             help_text='مثال: سوبر لوكس، بحري، الحي الأول')
    icon = models.CharField(max_length=30, default='bi-star', verbose_name='الأيقونة',
                            choices=ICON_CHOICES)
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')

    class Meta:
        verbose_name = 'ميزة وحدة'
        verbose_name_plural = 'مميزات الوحدات'
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.unit} - {self.label}: {self.value}'

