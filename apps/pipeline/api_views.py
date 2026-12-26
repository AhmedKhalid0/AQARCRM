from rest_framework import viewsets
from apps.accounts.permissions import IsInternalCRMUser
from .models import Stage
from .serializers import StageSerializer


class StageViewSet(viewsets.ReadOnlyModelViewSet):
    """API viewset for Pipeline Stages (Read-Only)"""
    queryset = Stage.objects.filter(is_active=True).order_by('order')
    serializer_class = StageSerializer
    permission_classes = [IsInternalCRMUser]
