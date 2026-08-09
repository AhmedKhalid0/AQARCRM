from django.contrib import admin
from .models import Lead, LeadSource

@admin.register(LeadSource)
class LeadSourceAdmin(admin.ModelAdmin):
    list_display = ['name', 'name_ar', 'is_active']

@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ['full_name', 'phone', 'assigned_to', 'current_stage', 'source', 'created_at']
    list_filter = ['current_stage', 'source', 'assigned_to']
    search_fields = ['full_name', 'phone', 'email']
