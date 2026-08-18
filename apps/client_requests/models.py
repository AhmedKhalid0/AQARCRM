"""Client Requests Models — Dynamic request tracking & lifecycle."""
from django.db import models
from django.contrib.auth.models import User


class RequestStatus(models.Model):
    """حالة طلب العميل — ديناميكية"""
    name = models.CharField(max_length=100, unique=True, verbose_name='Name')
    name_ar = models.CharField(max_length=100, verbose_name='الاسم بالعربية')
    color = models.CharField(max_length=7, default='#6c757d', verbose_name='اللون')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'حالة طلب'
        verbose_name_plural = 'حالات الطلبات'
        ordering = ['order']

    def __str__(self):
        return self.name_ar


class ClientRequest(models.Model):
    """طلب عميل ومتابعة دورة حياته حتى التقفيل"""
    
    DELIVERY_CHOICES = [
        ('any', 'أي موعد تسليم'),
        ('ready', 'تسليم فوري / جاهز'),
        ('under_construction', 'قيد الإنشاء / استلام مستقبلي'),
    ]

    PAYMENT_PREFERENCE_CHOICES = [
        ('any', 'أي طريقة دفع'),
        ('cash', 'كاش / نقدي'),
        ('installments', 'تقسيط مباشر'),
        ('mortgage', 'تمويل عقاري'),
    ]

    lead = models.ForeignKey('leads.Lead', on_delete=models.CASCADE, related_name='requests', verbose_name='العميل')
    description = models.TextField(verbose_name='وصف الطلب')
    preferred_project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL,
                                          null=True, blank=True, related_name='client_requests',
                                          verbose_name='المشروع المفضل')
    preferred_unit_type = models.ForeignKey('projects.UnitType', on_delete=models.SET_NULL,
                                            null=True, blank=True, verbose_name='نوع الوحدة')
    budget_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                     verbose_name='الميزانية من')
    budget_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                     verbose_name='الميزانية إلى')
    preferred_area_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                             verbose_name='المساحة من (م²)')
    preferred_area_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                             verbose_name='المساحة إلى (م²)')
    preferred_location = models.CharField(max_length=200, blank=True, verbose_name='المنطقة / الموقع المفضل')
    preferred_bedrooms = models.PositiveIntegerField(null=True, blank=True, verbose_name='عدد الغرف')
    
    delivery_type = models.CharField(max_length=30, choices=DELIVERY_CHOICES, default='any',
                                    verbose_name='حالة الاستلام المفضلة')
    payment_method_preference = models.CharField(max_length=30, choices=PAYMENT_PREFERENCE_CHOICES, default='any',
                                                 verbose_name='طريقة الدفع المفضلة')

    status = models.ForeignKey(RequestStatus, on_delete=models.PROTECT, verbose_name='الحالة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات داخلية')

    # Outcome / Closing Details
    selected_unit = models.ForeignKey('projects.Unit', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='won_requests', verbose_name='الوحدة المتعاقد عليها')
    invoice = models.ForeignKey('payments.Invoice', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='client_requests', verbose_name='الفاتورة / العقد المرتبط')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='تاريخ الإغلاق')
    closed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='closed_client_requests', verbose_name='أغلق بواسطة')
    cancellation_reason = models.CharField(max_length=200, blank=True, verbose_name='سبب عدم التوفيق / الإلغاء')
    cancellation_notes = models.TextField(blank=True, verbose_name='تفاصيل الإلغاء')

    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_client_requests',
                                   verbose_name='أضيف بواسطة')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الإنشاء')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='تاريخ التحديث')

    class Meta:
        verbose_name = 'طلب عميل'
        verbose_name_plural = 'طلبات العملاء'
        ordering = ['-created_at']

    def __str__(self):
        return f'طلب {self.lead.full_name} - {self.status.name_ar}'

    @property
    def is_closed_won(self):
        return self.status.name.lower() in ('won', 'closed_won', 'مكتمل - تم التعاقد') or self.invoice is not None

    @property
    def is_closed_lost(self):
        return self.status.name.lower() in ('lost', 'closed_lost', 'مغلق - لم يتم الاتفاق', 'cancelled', 'ملغى')

    @property
    def is_active(self):
        return not (self.is_closed_won or self.is_closed_lost)


class RequestUnitProposal(models.Model):
    """ترشيح وعرض وحدة معينة للطلب مع متابعة رأي العميل"""

    PROPOSAL_STATUS_CHOICES = [
        ('proposed', 'تم الاقتراح / العرض'),
        ('interested', 'العميل مهتم'),
        ('viewed', 'تمت المعاينة'),
        ('negotiating', 'قيد التفاوض'),
        ('reserved', 'تم الحجز'),
        ('contracted', 'تم التعاقد'),
        ('rejected', 'مرفوض من العميل'),
    ]

    request = models.ForeignKey(ClientRequest, on_delete=models.CASCADE, related_name='proposals',
                                verbose_name='الطلب')
    unit = models.ForeignKey('projects.Unit', on_delete=models.CASCADE, related_name='request_proposals',
                             verbose_name='الوحدة المعروضة')
    status = models.CharField(max_length=30, choices=PROPOSAL_STATUS_CHOICES, default='proposed',
                              verbose_name='موقف العميل من الوحدة')
    client_feedback = models.TextField(blank=True, verbose_name='ملاحظات أو تعليق العميل')
    proposed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    verbose_name='تم الاقتراح بواسطة')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الاقتراح')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='تاريخ التحديث')

    class Meta:
        verbose_name = 'ترشيح وحدة لطلب'
        verbose_name_plural = 'ترشيحات الوحدات للطلبات'
        unique_together = ['request', 'unit']
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.request.lead.full_name} - {self.unit.unit_number} ({self.get_status_display()})'
