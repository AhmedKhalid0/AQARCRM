"""
Commissions API Views.
"""
from rest_framework import viewsets, permissions, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from .models import CommissionPlan, SalesTarget, DealCommission
from .serializers import CommissionPlanSerializer, SalesTargetSerializer, DealCommissionSerializer


class CommissionPlanViewSet(viewsets.ModelViewSet):
    """خطط وسياسات احتساب العمولات"""
    queryset = CommissionPlan.objects.prefetch_related('tiers').all()
    serializer_class = CommissionPlanSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['calculation_type', 'is_active', 'is_default']
    search_fields = ['name', 'notes']


class DealCommissionViewSet(viewsets.ModelViewSet):
    """سجلات استحقاق وصرف العمولات البيعية"""
    queryset = DealCommission.objects.select_related(
        'plan', 'invoice', 'invoice__lead', 'invoice__unit', 'agent', 'manager', 'approved_by', 'paid_by'
    ).all()
    serializer_class = DealCommissionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'agent', 'manager', 'invoice']
    search_fields = ['invoice__invoice_number', 'agent__first_name', 'agent__last_name', 'invoice__lead__full_name']
    ordering_fields = ['created_at', 'agent_commission_amount', 'total_commission']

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
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['period_type', 'user']
    search_fields = ['user__first_name', 'user__last_name', 'notes']
    ordering_fields = ['start_date', 'target_amount']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
