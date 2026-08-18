import django_filters
from django import forms
from django.db.models import Q
from .models import Invoice, INVOICE_STATUS_CHOICES
from apps.projects.models import Project
from django.contrib.auth import get_user_model

User = get_user_model()

class InvoiceFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(
        method='filter_search',
        widget=forms.TextInput(attrs={
            'class': 'form-control border-0 bg-transparent shadow-none px-3',
            'placeholder': 'بحث بالاسم أو رقم العقد أو الوحدة...'
        })
    )
    
    project = django_filters.ModelChoiceFilter(
        field_name='unit__project',
        queryset=Project.objects.all(),
        empty_label='كل المشاريع',
        widget=forms.Select(attrs={'class': 'form-select shadow-sm border-0 bg-light rounded-pill px-4'})
    )

    created_by = django_filters.ModelChoiceFilter(
        queryset=User.objects.filter(is_active=True),
        empty_label='منشئ العقد (الكل)',
        widget=forms.Select(attrs={'class': 'form-select shadow-sm border-0 bg-light rounded-pill px-4'})
    )

    date_from = django_filters.DateFilter(
        field_name='created_at', lookup_expr='gte',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control shadow-sm border-0 bg-light rounded-pill px-4', 'title': 'من تاريخ'})
    )

    date_to = django_filters.DateFilter(
        field_name='created_at', lookup_expr='lte',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control shadow-sm border-0 bg-light rounded-pill px-4', 'title': 'إلى تاريخ'})
    )

    status = django_filters.ChoiceFilter(
        choices=INVOICE_STATUS_CHOICES,
        empty_label='حالة العقد (الكل)',
        widget=forms.Select(attrs={'class': 'form-select shadow-sm border-0 bg-light rounded-pill px-4'})
    )

    class Meta:
        model = Invoice
        fields = ['search', 'project', 'created_by', 'date_from', 'date_to', 'status']

    def filter_search(self, queryset, name, value):
        if value:
            return queryset.filter(
                Q(lead__full_name__icontains=value) |
                Q(invoice_number__icontains=value) |
                Q(unit__unit_number__icontains=value)
            )
        return queryset


class InstallmentFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(
        method='filter_search',
        widget=forms.TextInput(attrs={
            'class': 'form-control border-0 bg-transparent shadow-none px-3',
            'placeholder': 'بحث برقم العقد أو العميل...'
        })
    )
    
    project = django_filters.ModelChoiceFilter(
        field_name='invoice__unit__project',
        queryset=Project.objects.all(),
        empty_label='كل المشاريع',
        widget=forms.Select(attrs={'class': 'form-select shadow-sm border-0 bg-light rounded-pill px-4'})
    )

    date_from = django_filters.DateFilter(
        field_name='due_date', lookup_expr='gte',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control shadow-sm border-0 bg-light rounded-pill px-4', 'title': 'تاريخ الاستحقاق من'})
    )

    date_to = django_filters.DateFilter(
        field_name='due_date', lookup_expr='lte',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control shadow-sm border-0 bg-light rounded-pill px-4', 'title': 'تاريخ الاستحقاق إلى'})
    )

    status = django_filters.ChoiceFilter(
        field_name='status',
        choices=[('pending', 'قيد الانتظار'), ('partial', 'مدفوع جزئياً'), ('paid', 'مدفوع'), ('overdue', 'متأخر')],
        empty_label='حالة القسط (الكل)',
        widget=forms.Select(attrs={'class': 'form-select shadow-sm border-0 bg-light rounded-pill px-4'})
    )

    def filter_search(self, queryset, name, value):
        if value:
            return queryset.filter(
                Q(invoice__invoice_number__icontains=value) |
                Q(invoice__lead__full_name__icontains=value)
            ).distinct()
        return queryset
