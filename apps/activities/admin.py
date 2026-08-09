from django.contrib import admin
from .models import Activity, ActivityType
@admin.register(ActivityType)
class ActivityTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'name_ar', 'icon', 'color', 'is_active']
@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ['title', 'lead', 'activity_type', 'scheduled_at', 'is_completed']
    list_filter = ['activity_type', 'is_completed']
