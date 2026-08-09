"""
Pipeline App - Sales stages and lead stage tracking.
"""
from django.db import models
from django.contrib.auth.models import User


class Stage(models.Model):
    """مرحلة في مسار البيع - ديناميكية"""
    name = models.CharField(max_length=100, verbose_name='Name')
    name_ar = models.CharField(max_length=100, verbose_name='الاسم بالعربية')
    color = models.CharField(max_length=7, default='#0d6efd', verbose_name='اللون')
    order = models.PositiveIntegerField(default=0, verbose_name='الترتيب')
    is_default = models.BooleanField(default=False, verbose_name='المرحلة الافتراضية')
    is_won = models.BooleanField(default=False, verbose_name='مرحلة الفوز')
    is_lost = models.BooleanField(default=False, verbose_name='مرحلة الخسارة')
    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مرحلة بيع'
        verbose_name_plural = 'مراحل البيع'
        ordering = ['order']

    def __str__(self):
        return self.name_ar

    def save(self, *args, **kwargs):
        # Ensure only one default stage
        if self.is_default:
            Stage.objects.filter(is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)


class LeadStageHistory(models.Model):
    """تاريخ انتقال العميل بين المراحل"""
    lead = models.ForeignKey('leads.Lead', on_delete=models.CASCADE,
                             related_name='stage_history', verbose_name='العميل')
    from_stage = models.ForeignKey(Stage, on_delete=models.SET_NULL, null=True,
                                   related_name='transitions_from',
                                   verbose_name='من مرحلة')
    to_stage = models.ForeignKey(Stage, on_delete=models.PROTECT,
                                 related_name='transitions_to',
                                 verbose_name='إلى مرحلة')
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                   verbose_name='بواسطة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    changed_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ التغيير')

    class Meta:
        verbose_name = 'سجل مرحلة'
        verbose_name_plural = 'سجل المراحل'
        ordering = ['-changed_at']

    def __str__(self):
        return f'{self.lead} - {self.from_stage} → {self.to_stage}'
