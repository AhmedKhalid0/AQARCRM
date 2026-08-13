"""
Projects Forms
"""
from django import forms
from .models import Project, Unit, UnitType, UnitStatus


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'location', 'description', 'developer',
                  'is_own_project', 'logo']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'location': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'developer': forms.TextInput(attrs={'class': 'form-control'}),
            'is_own_project': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'logo': forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'name': 'اسم المشروع',
            'location': 'الموقع',
            'description': 'الوصف',
            'developer': 'المطور العقاري',
            'is_own_project': 'مشروع الشركة',
            'logo': 'شعار المشروع',
        }


class UnitForm(forms.ModelForm):
    class Meta:
        model = Unit
        fields = ['unit_number', 'unit_type', 'status', 'area', 'price',
                  'bedrooms', 'bathrooms', 'floor', 'view', 'description']
        widgets = {
            'unit_number': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'unit_type': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'status': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'area': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'step': '0.01'}),
            'price': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr', 'step': '1'}),
            'bedrooms': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'bathrooms': forms.NumberInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'floor': forms.TextInput(attrs={'class': 'form-control', 'dir': 'ltr'}),
            'view': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
        labels = {
            'unit_number': 'رقم الوحدة',
            'unit_type': 'نوع الوحدة',
            'status': 'الحالة',
            'area': 'المساحة (م²)',
            'price': 'السعر',
            'bedrooms': 'غرف النوم',
            'bathrooms': 'الحمامات',
            'floor': 'الطابق',
            'view': 'الإطلالة',
            'description': 'الوصف',
        }
