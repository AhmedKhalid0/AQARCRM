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
