"""
Client Requests API Views.
"""
from django.db.models import Q
from rest_framework import viewsets, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from apps.accounts.permissions import IsInternalCRMUser, HasModulePermission
from .models import RequestStatus, ClientRequest
from .serializers import RequestStatusSerializer, ClientRequestSerializer
from apps.projects.models import Unit
from apps.projects.serializers import UnitSerializer


class RequestStatusViewSet(viewsets.ReadOnlyModelViewSet):
    """حالات طلبات العملاء"""
    queryset = RequestStatus.objects.filter(is_active=True)
    serializer_class = RequestStatusSerializer
    permission_classes = [IsInternalCRMUser]


class ClientRequestViewSet(viewsets.ModelViewSet):
    """إدارة طلبات العملاء ومطابقة المخزون المتاح"""
    queryset = ClientRequest.objects.select_related(
        'lead', 'preferred_project', 'preferred_unit_type', 'status', 'created_by'
    ).all()
    serializer_class = ClientRequestSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'preferred_project', 'preferred_unit_type', 'delivery_type']
    search_fields = ['description', 'preferred_location', 'lead__full_name', 'lead__phone']
    ordering_fields = ['created_at', 'budget_min', 'budget_max']

    def get_permissions(self):
        if self.action == 'destroy':
            return [IsInternalCRMUser(), HasModulePermission('client_requests', 'delete', allowed_roles=['admin', 'sales_manager'])]
        if self.action == 'create':
            return [IsInternalCRMUser(), HasModulePermission('client_requests', 'create', allowed_roles=['admin', 'sales_manager'])]
        if self.action in ['update', 'partial_update']:
            return [IsInternalCRMUser(), HasModulePermission('client_requests', 'edit', allowed_roles=['admin', 'sales_manager'])]
        return [IsInternalCRMUser(), HasModulePermission('client_requests', 'view', allowed_roles=['admin', 'sales_manager'])]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return ClientRequest.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return ClientRequest.objects.none()
        if getattr(user, 'is_superuser', False):
            return qs
        profile = getattr(user, 'profile', None)
        if profile is None:
            return qs if getattr(user, 'is_staff', False) else ClientRequest.objects.none()
        if profile.is_admin or profile.is_manager or profile.get_scope('client_requests') == 'all':
            return qs
        return qs.filter(
            Q(lead__assigned_to=user) | Q(lead__created_by=user) | Q(created_by=user)
        )

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['get'])
    def matching_units(self, request, pk=None):
        """البحث عن الوحدات المتاحة المطابقة لمعايير طلب العميل"""
        req = self.get_object()
        units = Unit.objects.filter(is_active=True, status__name='Available')

        if req.preferred_project:
            units = units.filter(project=req.preferred_project)
        if req.preferred_unit_type:
            units = units.filter(unit_type=req.preferred_unit_type)
        if req.budget_min:
            units = units.filter(price__gte=req.budget_min)
        if req.budget_max:
            units = units.filter(price__lte=req.budget_max)
        if req.preferred_area_min:
            units = units.filter(area__gte=req.preferred_area_min)
        if req.preferred_area_max:
            units = units.filter(area__lte=req.preferred_area_max)
        if req.preferred_bedrooms:
            units = units.filter(bedrooms=req.preferred_bedrooms)

        return Response({
            'request_id': req.id,
            'client': req.lead.full_name,
            'count': units.count(),
            'matching_units': UnitSerializer(units[:30], many=True).data
        })
