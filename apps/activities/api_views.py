from django.db.models import Q
from rest_framework import viewsets
from .models import Activity
from .serializers import ActivitySerializer

class ActivityViewSet(viewsets.ModelViewSet):
    """API viewset for Activities"""
    serializer_class = ActivitySerializer

    def get_queryset(self):
        user = self.request.user
        if getattr(user, 'profile', None) and (user.profile.is_admin or user.profile.is_manager):
            return Activity.objects.all()
        return Activity.objects.filter(
            Q(assigned_to=user) | Q(created_by=user) | Q(lead__assigned_to=user) | Q(lead__created_by=user)
        )

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, assigned_to=self.request.user)
