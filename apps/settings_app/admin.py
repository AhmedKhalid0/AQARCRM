from django.contrib import admin
from .models import SystemSettings, DynamicChoice, DynamicChoiceOption

class DynamicChoiceOptionInline(admin.TabularInline):
    model = DynamicChoiceOption
    extra = 2

@admin.register(SystemSettings)
class SystemSettingsAdmin(admin.ModelAdmin):
    list_display = ['company_name', 'currency_code', 'currency_symbol', 'default_language']

@admin.register(DynamicChoice)
class DynamicChoiceAdmin(admin.ModelAdmin):
    list_display = ['category', 'category_ar', 'is_active']
    inlines = [DynamicChoiceOptionInline]
