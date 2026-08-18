from django.db.models import Q
from rest_framework import viewsets, permissions
from .models import Lead
from .serializers import LeadSerializer

class LeadViewSet(viewsets.ModelViewSet):
    serializer_class = LeadSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        if getattr(user.profile, 'is_manager', False) or getattr(user.profile, 'is_admin', False):
            return Lead.objects.all()
        return Lead.objects.filter(Q(assigned_to=user) | Q(created_by=user))
        
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
