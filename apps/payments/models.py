"""Payments - Stub for Phase 5"""
from django.db import models
class Payment(models.Model):
    STATUS_CHOICES = [('pending', 'معلق'), ('paid', 'مدفوع'), ('overdue', 'متأخر'), ('cancelled', 'ملغي')]
    lead = models.ForeignKey('leads.Lead', on_delete=models.CASCADE, related_name='payments')
    unit = models.ForeignKey('projects.Unit', on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='المبلغ')
    payment_type = models.CharField(max_length=100, blank=True, verbose_name='نوع الدفعة')
    payment_method = models.CharField(max_length=100, blank=True, verbose_name='طريقة الدفع')
    due_date = models.DateField(verbose_name='تاريخ الاستحقاق')
    paid_date = models.DateField(null=True, blank=True, verbose_name='تاريخ الدفع')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    receipt_number = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = 'دفعة'
        verbose_name_plural = 'المدفوعات'
        ordering = ['due_date']
    def __str__(self):
        return f'{self.lead} - {self.amount} ({self.get_status_display()})'
