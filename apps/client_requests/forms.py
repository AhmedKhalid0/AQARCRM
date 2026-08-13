from django import forms
from .models import ClientRequest

class ClientRequestForm(forms.ModelForm):
    class Meta:
        model = ClientRequest
        fields = [
            'lead', 'description', 'budget_min', 'budget_max',
            'preferred_area_min', 'preferred_area_max', 'preferred_location',
            'preferred_bedrooms', 'status', 'notes'
        ]
        widgets = {
            'lead': forms.Select(attrs={'class': 'form-select searchable-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'budget_min': forms.NumberInput(attrs={'class': 'form-control'}),
            'budget_max': forms.NumberInput(attrs={'class': 'form-control'}),
            'preferred_area_min': forms.NumberInput(attrs={'class': 'form-control'}),
            'preferred_area_max': forms.NumberInput(attrs={'class': 'form-control'}),
            'preferred_location': forms.TextInput(attrs={'class': 'form-control'}),
            'preferred_bedrooms': forms.NumberInput(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user and not getattr(user.profile, 'is_manager', False):
            # Sales agents can only select their own leads
            from apps.leads.models import Lead
            self.fields['lead'].queryset = Lead.objects.filter(assigned_to=user, is_active=True)
