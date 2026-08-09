"""Notifications - Stub for Phase 4"""
from django.db import models

class Notification(models.Model):
    TYPES = [
        ('lead_assigned', 'عميل جديد مُعيّن'),
        ('lead_reassigned', 'نقل عميل'),
        ('stage_changed', 'تغيير مرحلة'),
        ('activity_reminder', 'تذكير بنشاط'),
        ('activity_assigned', 'نشاط مُعيّن'),
        ('request_matched', 'طلب مطابق'),
        ('payment_due', 'دفعة مستحقة'),
        ('system', 'إشعار نظام'),
    ]
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=30, choices=TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    url = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = 'إشعار'
        verbose_name_plural = 'الإشعارات'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['user', 'is_read', '-created_at'], name='idx_notif_user_unread')]
    def __str__(self):
        return f'{self.title} → {self.user}'
