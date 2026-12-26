from django.db.models import Q
from rest_framework import viewsets
from apps.accounts.permissions import IsInternalCRMUser, HasModulePermission
from .models import Lead
from .serializers import LeadSerializer


class LeadViewSet(viewsets.ModelViewSet):
    serializer_class = LeadSerializer
    permission_classes = [IsInternalCRMUser]

    def get_permissions(self):
        if self.action == 'destroy':
            return [IsInternalCRMUser(), HasModulePermission('leads', 'delete', allowed_roles=['admin', 'sales_manager'])]
        if self.action == 'create':
            return [IsInternalCRMUser(), HasModulePermission('leads', 'create', allowed_roles=['admin', 'sales_manager'])]
        if self.action in ['update', 'partial_update']:
            return [IsInternalCRMUser(), HasModulePermission('leads', 'edit', allowed_roles=['admin', 'sales_manager'])]
        return [IsInternalCRMUser(), HasModulePermission('leads', 'view', allowed_roles=['admin', 'sales_manager'])]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Lead.objects.none()
        user = self.request.user
        if not user.is_authenticated:
            return Lead.objects.none()
        if getattr(user, 'is_superuser', False):
            return Lead.objects.all()
        profile = getattr(user, 'profile', None)
        if profile is None:
            return Lead.objects.all() if getattr(user, 'is_staff', False) else Lead.objects.none()
        if profile.is_manager or profile.is_admin or profile.get_scope('leads') == 'all':
            return Lead.objects.all()
        return Lead.objects.filter(Q(assigned_to=user) | Q(created_by=user))

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

