"""
Brokers API Views.
"""
from rest_framework import viewsets, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from apps.accounts.permissions import IsInternalCRMUser, HasRolePermission
from .models import BrokerCompany, BrokerCommission
from .serializers import BrokerCompanySerializer, BrokerCommissionSerializer
from .services import (
    approve_broker_company_commission,
    pay_broker_company_commission,
)


class BrokerCompanyViewSet(viewsets.ModelViewSet):
    """شركات البروكرز والمسوقين العقاريين الخارجيين (للموظفين الداخليين المخولين فقط)"""
    queryset = BrokerCompany.objects.prefetch_related('commissions', 'leads').all()
    serializer_class = BrokerCompanySerializer
    permission_classes = [IsInternalCRMUser, HasRolePermission]
    allowed_roles = ['admin', 'sales_manager', 'accountant']
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['is_active', 'commission_policy']
    search_fields = ['name', 'contact_person', 'phone', 'email']
    ordering_fields = ['name', 'created_at']

    def get_permissions(self):
        if self.action == 'destroy':
            return [IsInternalCRMUser(), HasRolePermission(['admin'])]
        if self.action in ['create', 'update', 'partial_update']:
            return [IsInternalCRMUser(), HasRolePermission(['admin', 'sales_manager'])]
        return [IsInternalCRMUser(), HasRolePermission(['admin', 'sales_manager', 'accountant'])]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class BrokerCommissionViewSet(viewsets.ModelViewSet):
    """سجلات احتساب وصرف عمولات البروكرز (للموظفين الداخليين المخولين فقط)"""
    queryset = BrokerCommission.objects.select_related(
        'broker', 'broker_employee', 'invoice', 'invoice__lead',
        'company_approved_by', 'company_paid_by'
    ).all()
    serializer_class = BrokerCommissionSerializer
    permission_classes = [IsInternalCRMUser, HasRolePermission]
    allowed_roles = ['admin', 'sales_manager', 'accountant']
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['company_status', 'employee_status', 'broker', 'invoice']
    search_fields = ['broker__name', 'invoice__invoice_number', 'invoice__lead__full_name']
    ordering_fields = ['created_at', 'total_commission_amount']

    def get_permissions(self):
        if self.action in ['approve', 'create', 'update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasRolePermission(['admin', 'sales_manager'])]
        if self.action == 'pay':
            return [IsInternalCRMUser(), HasRolePermission(['admin', 'sales_manager', 'accountant'])]
        return [IsInternalCRMUser(), HasRolePermission(['admin', 'sales_manager', 'accountant'])]

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """اعتماد عمولة البروكر"""
        comm = self.get_object()
        approve_broker_company_commission(comm, request.user)
        return Response({'message': 'تم اعتماد عمولة البروكر بنجاح.', 'commission': BrokerCommissionSerializer(comm).data})

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        """صرف عمولة البروكر"""
        comm = self.get_object()
        payment_ref = request.data.get('payment_reference', '')
        notes = request.data.get('notes', '')
        pay_broker_company_commission(comm, payment_ref, request.user, notes)
        return Response({'message': 'تم تسجيل صرف عمولة البروكر بنجاح.', 'commission': BrokerCommissionSerializer(comm).data})
