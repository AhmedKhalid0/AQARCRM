from django.contrib import admin
from .models import Project, ProjectImage, Unit, UnitType, UnitStatus


class ProjectImageInline(admin.TabularInline):
    model = ProjectImage
    extra = 1


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'location', 'developer', 'is_own_project', 'is_active', 'created_at']
    list_filter = ['is_own_project', 'is_active']
    search_fields = ['name', 'location', 'developer']
    inlines = [ProjectImageInline]


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ['unit_number', 'project', 'unit_type', 'status', 'area', 'price']
    list_filter = ['project', 'unit_type', 'status']
    search_fields = ['unit_number', 'project__name']


@admin.register(UnitType)
class UnitTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'name_ar', 'is_active']


@admin.register(UnitStatus)
class UnitStatusAdmin(admin.ModelAdmin):
    list_display = ['name', 'name_ar', 'color', 'order', 'is_active']
    list_editable = ['order']
