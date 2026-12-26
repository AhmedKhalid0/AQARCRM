"""
Cheques API Views — REST ViewSets for Cheques and Portfolios.
"""
from django.db.models import Q
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from apps.accounts.permissions import (
    IsInternalCRMUser, HasModulePermission, is_finance_full_scope
)
from .models import ChequePortfolio, Cheque, ChequeActionLog
from .serializers import ChequePortfolioSerializer, ChequeSerializer, ChequeActionLogSerializer

CHEQUE_MANAGER_ROLES = ['admin', 'sales_manager', 'accountant']


class ChequeViewSet(viewsets.ModelViewSet):
    """إدارة وتتبع الشيكات البنكية"""
    queryset = Cheque.objects.select_related(
        'lead', 'invoice', 'invoice__unit', 'portfolio', 'created_by'
    ).prefetch_related('action_logs').all()
    serializer_class = ChequeSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'bank_name', 'lead', 'invoice', 'portfolio', 'due_date']
    search_fields = ['cheque_number', 'drawer_name', 'lead__full_name', 'bank_name']
    ordering_fields = ['due_date', 'amount', 'created_at']

    def get_permissions(self):
        if self.action in ['collect', 'bounce', 'create', 'update', 'partial_update', 'destroy']:
            return [IsInternalCRMUser(), HasModulePermission('finance', 'cheques', allowed_roles=CHEQUE_MANAGER_ROLES)]
        return [IsInternalCRMUser(), HasModulePermission('finance', 'view', allowed_roles=CHEQUE_MANAGER_ROLES)]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Cheque.objects.none()
        user = self.request.user
        qs = super().get_queryset()
        if not user.is_authenticated:
            return Cheque.objects.none()
        if is_finance_full_scope(user):
            return qs
        return qs.filter(
            Q(lead__assigned_to=user)
            | Q(lead__created_by=user)
            | Q(invoice__created_by=user)
            | Q(created_by=user)
        )

    def perform_create(self, serializer):
        cheque = serializer.save(created_by=self.request.user)
        ChequeActionLog.objects.create(
            cheque=cheque,
            action='created',
            performed_by=self.request.user,
            notes='تم استلام الشيك وتسجيله بالمنظومة'
        )

    @action(detail=True, methods=['post'])
    def collect(self, request, pk=None):
        """تحصيل الشيك بنجاح"""
        cheque = self.get_object()
        cheque.status = 'collected'
        cheque.collection_date = timezone.now().date()
        cheque.save()

        ChequeActionLog.objects.create(
            cheque=cheque,
            action='collected',
            performed_by=request.user,
            notes=request.data.get('notes', 'تم تحصيل الشيك وإيداعه بحساب الشركة')
        )
        return Response({'message': 'تم تحصيل الشيك بنجاح.', 'cheque': ChequeSerializer(cheque).data})

    @action(detail=True, methods=['post'])
    def bounce(self, request, pk=None):
        """تسجيل ارتداد أو رفض الشيك من البنك"""
        cheque = self.get_object()
        reason = request.data.get('bounce_reason', 'رفض بنكي لعدم كفاية الرصيد')
        cheque.status = 'bounced'
        cheque.bounce_date = timezone.now().date()
        cheque.bounce_reason = reason
        cheque.save()

        ChequeActionLog.objects.create(
            cheque=cheque,
            action='bounced',
            performed_by=request.user,
            notes=reason
        )
        return Response({'message': 'تم تسجيل ارتداد الشيك وتنبيه الإدارة.', 'cheque': ChequeSerializer(cheque).data})


class ChequePortfolioViewSet(viewsets.ModelViewSet):
    """حوافظ إيداع الشيكات بالبنوك"""
    queryset = ChequePortfolio.objects.select_related('delivered_by', 'created_by').prefetch_related('cheques').all()
    serializer_class = ChequePortfolioSerializer
    permission_classes = [IsInternalCRMUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'depositing_bank', 'submission_date']
    search_fields = ['portfolio_number', 'depositing_bank', 'bank_account_number']

    def get_permissions(self):
        return [IsInternalCRMUser(), HasModulePermission('finance', 'cheques', allowed_roles=CHEQUE_MANAGER_ROLES)]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
