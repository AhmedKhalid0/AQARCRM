"""Activities - Stub for Phase 3"""
from django.db import models

class ActivityType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    name_ar = models.CharField(max_length=100)
    icon = models.CharField(max_length=50, default='bi-activity')
    color = models.CharField(max_length=7, default='#0d6efd')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = 'نوع نشاط'
        verbose_name_plural = 'أنواع الأنشطة'
        ordering = ['name_ar']
    def __str__(self):
        return self.name_ar

class Activity(models.Model):
    lead = models.ForeignKey('leads.Lead', on_delete=models.CASCADE, related_name='activities')
    activity_type = models.ForeignKey(ActivityType, on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    is_completed = models.BooleanField(default=False)
    outcome = models.TextField(blank=True)
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='created_activities')
    assigned_to = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='assigned_activities')
    reminder_before = models.PositiveIntegerField(null=True, blank=True, help_text='تذكير قبل كم دقيقة')
    PRIORITY_CHOICES = [
        ('low', 'منخفض'),
        ('normal', 'عادي'),
        ('urgent', 'عاجل'),
    ]
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='normal', verbose_name='الأولوية')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'نشاط'
        verbose_name_plural = 'الأنشطة'
        ordering = ['-scheduled_at']
        indexes = [
            models.Index(fields=['assigned_to', 'scheduled_at'], name='idx_activity_schedule'),
            models.Index(fields=['lead', '-created_at'], name='idx_activity_lead'),
        ]

    def __str__(self):
        return self.title

    @property
    def is_overdue(self):
        from django.utils import timezone
        return not self.is_completed and self.scheduled_at and self.scheduled_at < timezone.now()

    @property
    def is_today(self):
        from django.utils import timezone
        return self.scheduled_at and self.scheduled_at.date() == timezone.now().date()


class WhatsAppTemplate(models.Model):
    """قوالب رسائل الواتساب للتواصل السريع مع العملاء"""
    CATEGORY_CHOICES = [
        ('welcome', 'ترحيب وتعريف بالشركة'),
        ('project_info', 'عرض تفاصيل مشروع وبروشور'),
        ('unit_offer', 'عرض مواصفات وسعر وحدة / ريسيل'),
        ('meeting', 'تأكيد موعد معاينة ميدانية أو اجتماع'),
        ('follow_up', 'متابعة دورية للعميل'),
        ('contract_payment', 'تذكير بأقساط أو دفعات تعاقد'),
        ('general', 'رسالة عامة / مخصصة'),
    ]

    title = models.CharField(max_length=150, verbose_name='اسم القالب')
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='general', verbose_name='التصنيف')
    template_text = models.TextField(
        verbose_name='نص القالب',
        help_text='المتغيرات المتاحة: {{client_name}}, {{agent_name}}, {{agent_phone}}, {{company_name}}, {{project_name}}, {{project_location_url}}, {{project_brochure_url}}, {{unit_number}}, {{unit_type}}, {{unit_price}}, {{meeting_date}}, {{meeting_time}}, {{meeting_location}}'
    )
    is_active = models.BooleanField(default=True, verbose_name='مفعل')
    order = models.PositiveIntegerField(default=0, verbose_name='ترتيب العرض')
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, verbose_name='المنشئ')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'قالب واتساب'
        verbose_name_plural = 'قوالب الواتساب'
        ordering = ['order', 'title']

    def __str__(self):
        return f"{self.title} ({self.get_category_display()})"

    def render(self, context):
        """Replace all {{placeholder}} occurrences with values from context dictionary."""
        text = self.template_text
        for key, val in context.items():
            placeholder = f"{{{{{key}}}}}"
            text = text.replace(placeholder, str(val) if val is not None else "")
        return text
