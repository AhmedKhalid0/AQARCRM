from django.db.models import Q
from rest_framework import viewsets
from apps.accounts.permissions import IsInternalCRMUser, HasModulePermission
from .models import Activity
from .serializers import ActivitySerializer


class ActivityViewSet(viewsets.ModelViewSet):
    """API viewset for Activities"""
    serializer_class = ActivitySerializer
    permission_classes = [IsInternalCRMUser]

    def get_permissions(self):
        if self.action == 'destroy':
            return [IsInternalCRMUser(), HasModulePermission('activities', 'delete', allowed_roles=['admin', 'sales_manager'])]
        if self.action == 'create':
            return [IsInternalCRMUser(), HasModulePermission('activities', 'create', allowed_roles=['admin', 'sales_manager'])]
        if self.action in ['update', 'partial_update']:
            return [IsInternalCRMUser(), HasModulePermission('activities', 'edit', allowed_roles=['admin', 'sales_manager'])]
        return [IsInternalCRMUser(), HasModulePermission('activities', 'view', allowed_roles=['admin', 'sales_manager'])]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Activity.objects.none()
        user = self.request.user
        if not user.is_authenticated:
            return Activity.objects.none()
        if getattr(user, 'is_superuser', False):
            return Activity.objects.all()
        profile = getattr(user, 'profile', None)
        if profile is None:
            return Activity.objects.all() if getattr(user, 'is_staff', False) else Activity.objects.none()
        if profile.is_admin or profile.is_manager or profile.get_scope('activities') == 'all':
            return Activity.objects.all()
        return Activity.objects.filter(
            Q(assigned_to=user) | Q(created_by=user) | Q(lead__assigned_to=user) | Q(lead__created_by=user)
        )

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, assigned_to=self.request.user)
