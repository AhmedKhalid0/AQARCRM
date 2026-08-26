from django.db.models import Q
from rest_framework import viewsets, permissions
from .models import Lead
from .serializers import LeadSerializer

class LeadViewSet(viewsets.ModelViewSet):
    serializer_class = LeadSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Lead.objects.none()
        user = self.request.user
        if not user.is_authenticated:
            return Lead.objects.none()
        profile = getattr(user, 'profile', None)
        if profile and (profile.is_manager or profile.is_admin):
            return Lead.objects.all()
        return Lead.objects.filter(Q(assigned_to=user) | Q(created_by=user))
        
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

