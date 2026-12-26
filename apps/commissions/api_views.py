"""
Commissions API Views.
"""
from django.db.models import Q
from rest_framework import viewsets, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from apps.accounts.permissions import IsInternalCRMUser, HasModulePermission
from .models import CommissionPlan, SalesTarget, DealCommission
from .serializers import CommissionPlanSerializer, SalesTargetSerializer, DealCommissionSerializer

COMMISSION_MANAGER_ROLES = ['admin', 'sales_manager', 'accountant']


def _can_view_all_commissions(user):
    if getattr(user, 'is_superuser', False):
        return True
    profile = getattr(user, 'profile', None)
    if profile is None:
        return bool(getattr(user, 'is_staff', False))
    return bool(
        profile.is_admin
        or profile.is_manager
        or profile.is_accountant
        or profile.has_perm('commissions', 'view_all')
    )


class CommissionPlanViewSet(viewsets.ModelViewSet):
    """خطط وسياسات احتساب العمولات"""
    queryset = CommissionPlan.objects.prefetch_related('tiers').all()
    serializer_class = CommissionPlanSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['calculation_type', 'is_active', 'is_default']
    search_fields = ['name', 'notes']

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasModulePermission('commissions', 'manage', allowed_roles=COMMISSION_MANAGER_ROLES)]
        return [IsInternalCRMUser(), HasModulePermission('commissions', 'view_own', allowed_roles=COMMISSION_MANAGER_ROLES)]


class DealCommissionViewSet(viewsets.ModelViewSet):
    """سجلات استحقاق وصرف العمولات البيعية"""
    queryset = DealCommission.objects.select_related(
        'plan', 'invoice', 'invoice__lead', 'invoice__unit', 'agent', 'manager', 'approved_by', 'paid_by'
    ).all()
    serializer_class = DealCommissionSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'agent', 'manager', 'invoice']
    search_fields = ['invoice__invoice_number', 'agent__first_name', 'agent__last_name', 'invoice__lead__full_name']
    ordering_fields = ['created_at', 'agent_commission_amount', 'total_commission']

    def get_permissions(self):
        if self.action in ['approve', 'pay', 'create', 'update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasModulePermission('commissions', 'manage', allowed_roles=COMMISSION_MANAGER_ROLES)]
        return [IsInternalCRMUser(), HasModulePermission('commissions', 'view_own', allowed_roles=COMMISSION_MANAGER_ROLES)]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return DealCommission.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return DealCommission.objects.none()
        if _can_view_all_commissions(user):
            return qs
        return qs.filter(Q(agent=user) | Q(manager=user))

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """اعتماد العمولة وجعلها جاهزة للصرف"""
        comm = self.get_object()
        comm.status = 'approved'
        comm.approved_at = timezone.now()
        comm.approved_by = request.user
        comm.save()
        return Response({'message': 'تم اعتماد العمولة بنجاح.', 'commission': DealCommissionSerializer(comm).data})

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        """تسجيل صرف العمولة للمستفيدين"""
        comm = self.get_object()
        comm.status = 'paid'
        comm.paid_at = timezone.now()
        comm.paid_by = request.user
        comm.payment_reference = request.data.get('payment_reference', '')
        comm.save()
        return Response({'message': 'تم تسجيل صرف العمولة بنجاح.', 'commission': DealCommissionSerializer(comm).data})


class SalesTargetViewSet(viewsets.ModelViewSet):
    """مستهدفات المبيعات والتارجت الفردي والجماعي"""
    queryset = SalesTarget.objects.select_related('user', 'created_by').all()
    serializer_class = SalesTargetSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['period_type', 'user']
    search_fields = ['user__first_name', 'user__last_name', 'notes']
    ordering_fields = ['start_date', 'target_amount']

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasModulePermission('commissions', 'manage', allowed_roles=COMMISSION_MANAGER_ROLES)]
        return [IsInternalCRMUser(), HasModulePermission('commissions', 'view_own', allowed_roles=COMMISSION_MANAGER_ROLES)]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return SalesTarget.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return SalesTarget.objects.none()
        if _can_view_all_commissions(user):
            return qs
        return qs.filter(user=user)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
