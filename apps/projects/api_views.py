"""Projects API Views"""
from rest_framework import viewsets
from .models import Project, Unit, UnitType, UnitStatus
from .serializers import ProjectSerializer, UnitSerializer, UnitTypeSerializer, UnitStatusSerializer
from apps.accounts.permissions import IsSalesManager


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer

    def get_queryset(self):
        return Project.objects.filter(is_active=True).prefetch_related('images', 'units')

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsSalesManager()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class UnitViewSet(viewsets.ModelViewSet):
    serializer_class = UnitSerializer

    def get_queryset(self):
        qs = Unit.objects.filter(is_active=True).select_related(
            'project', 'unit_type', 'status')
        project_id = self.request.query_params.get('project')
        if project_id:
            qs = qs.filter(project_id=project_id)
        return qs

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsSalesManager()]
        return super().get_permissions()


class UnitTypeViewSet(viewsets.ModelViewSet):
    queryset = UnitType.objects.filter(is_active=True)
    serializer_class = UnitTypeSerializer
    permission_classes = [IsSalesManager]


class UnitStatusViewSet(viewsets.ModelViewSet):
    queryset = UnitStatus.objects.filter(is_active=True)
    serializer_class = UnitStatusSerializer
    permission_classes = [IsSalesManager]
