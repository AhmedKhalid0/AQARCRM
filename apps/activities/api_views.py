from rest_framework import viewsets
from .models import Activity
from .serializers import ActivitySerializer

class ActivityViewSet(viewsets.ModelViewSet):
    """API viewset for Activities"""
    serializer_class = ActivitySerializer

    def get_queryset(self):
        user = self.request.user
        if getattr(user, 'profile', None) and user.profile.is_manager:
            return Activity.objects.all()
        return Activity.objects.filter(assigned_to=user)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, assigned_to=self.request.user)
