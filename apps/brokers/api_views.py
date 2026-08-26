"""
Brokers API Views.
"""
from rest_framework import viewsets, permissions, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from .models import BrokerCompany, BrokerCommission
from .serializers import BrokerCompanySerializer, BrokerCommissionSerializer


class BrokerCompanyViewSet(viewsets.ModelViewSet):
    """شركات البروكرز والمسوقين العقاريين الخارجيين"""
    queryset = BrokerCompany.objects.prefetch_related('commissions', 'leads').all()
    serializer_class = BrokerCompanySerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['is_active', 'commission_policy']
    search_fields = ['name', 'contact_person', 'phone', 'email']
    ordering_fields = ['name', 'created_at']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class BrokerCommissionViewSet(viewsets.ModelViewSet):
    """سجلات احتساب وصرف عمولات البروكرز"""
    queryset = BrokerCommission.objects.select_related(
        'broker', 'invoice', 'invoice__lead', 'approved_by', 'paid_by'
    ).all()
    serializer_class = BrokerCommissionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'broker', 'invoice']
    search_fields = ['broker__name', 'invoice__invoice_number', 'invoice__lead__full_name']
    ordering_fields = ['created_at', 'commission_amount']

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """اعتماد عمولة البروكر"""
        comm = self.get_object()
        comm.status = 'approved'
        comm.approved_at = timezone.now()
        comm.approved_by = request.user
        comm.save()
        return Response({'message': 'تم اعتماد عمولة البروكر بنجاح.', 'commission': BrokerCommissionSerializer(comm).data})

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        """صرف عمولة البروكر"""
        comm = self.get_object()
        comm.status = 'paid'
        comm.paid_at = timezone.now()
        comm.paid_by = request.user
        comm.payment_reference = request.data.get('payment_reference', '')
        comm.save()
        return Response({'message': 'تم تسجيل صرف عمولة البروكر بنجاح.', 'commission': BrokerCommissionSerializer(comm).data})
