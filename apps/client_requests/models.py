"""Client Requests - Stub for Phase 3"""
from django.db import models
class ClientRequest(models.Model):
    STATUS_CHOICES = [('open', 'مفتوح'), ('matched', 'تم المطابقة'), ('fulfilled', 'تم التلبية'), ('cancelled', 'ملغي')]
    lead = models.ForeignKey('leads.Lead', on_delete=models.CASCADE, related_name='requests')
    description = models.TextField(verbose_name='وصف الطلب')
    budget_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    budget_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    preferred_area_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    preferred_area_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    preferred_location = models.CharField(max_length=200, blank=True)
    preferred_bedrooms = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        verbose_name = 'طلب عميل'
        verbose_name_plural = 'طلبات العملاء'
        ordering = ['-created_at']
    def __str__(self):
        return f'طلب {self.lead.full_name} - {self.get_status_display()}'
