"""
Reports API Views — Executive KPIs and Analytics Endpoints.
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db.models import Sum, Count, Q
from django.utils import timezone
from datetime import timedelta
from apps.accounts.permissions import IsInternalCRMUser, ModulePermission
from apps.leads.models import Lead
from apps.projects.models import Project, Unit
from apps.payments.models import Invoice, Installment
from apps.cheques.models import Cheque


from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers


class ExecutiveKPIsAPIView(APIView):
    """المؤشرات التنفيذية الرئيسية (Executive Summary Dashboard KPIs)"""
    permission_classes = [IsInternalCRMUser, ModulePermission]
    module_id = 'reports'
    module_action_map = {'GET': 'view'}
    allowed_roles = ['admin', 'sales_manager', 'accountant']

    @extend_schema(
        summary="المؤشرات التنفيذية العامة للنظام (Executive KPIs)",
        description="استرجاع مؤشرات الأداء الحية للعملاء، حجم المبيعات، التحصيلات، الأقساط المتأخرة، والشيكات المعلقة.",
        responses={
            200: inline_serializer(
                name='ExecutiveKPIsResponse',
                fields={
                    'leads': serializers.JSONField(),
                    'sales': serializers.JSONField(),
                    'installments': serializers.JSONField(),
                    'cheques': serializers.JSONField(),
                    'inventory': serializers.JSONField(),
                }
            )
        }
    )
    def get(self, request):
        today = timezone.now().date()
        month_start = today.replace(day=1)

        # Active leads
        total_leads = Lead.objects.count()
        active_leads = Lead.objects.filter(is_active=True).count()
        new_leads_this_month = Lead.objects.filter(created_at__date__gte=month_start).count()

        # Sales volume
        total_sales = Invoice.objects.filter(
            status__in=['active', 'completed']
        ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0

        month_sales = Invoice.objects.filter(
            status__in=['active', 'completed'],
            contract_date__gte=month_start
        ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0

        # Collections & Overdue
        total_collected = Invoice.objects.filter(
            status__in=['active', 'completed']
        ).aggregate(Sum('paid_amount'))['paid_amount__sum'] or 0

        overdue_installments = Installment.objects.filter(
            status='overdue'
        ).aggregate(Sum('amount'), Count('id'))

        overdue_amount = overdue_installments['amount__sum'] or 0
        overdue_count = overdue_installments['id__count'] or 0

        # Cheques
        pending_cheques = Cheque.objects.filter(
            status__in=['received', 'deposited']
        ).aggregate(Sum('amount'), Count('id'))

        # Units inventory
        total_units = Unit.objects.filter(is_active=True).count()
        available_units = Unit.objects.filter(is_active=True, status__name='Available').count()
        sold_units = Unit.objects.filter(is_active=True, status__name='Sold').count()

        return Response({
            'leads': {
                'total': total_leads,
                'active': active_leads,
                'new_this_month': new_leads_this_month
            },
            'sales': {
                'total_volume': float(total_sales),
                'month_volume': float(month_sales),
                'total_collected': float(total_collected),
            },
            'installments': {
                'overdue_count': overdue_count,
                'overdue_amount': float(overdue_amount),
            },
            'cheques': {
                'pending_count': pending_cheques['id__count'] or 0,
                'pending_amount': float(pending_cheques['amount__sum'] or 0),
            },
            'inventory': {
                'total_units': total_units,
                'available_units': available_units,
                'sold_units': sold_units,
                'occupancy_rate': round((sold_units / total_units * 100), 1) if total_units > 0 else 0
            }
        })


class CashFlowSummaryAPIView(APIView):
    """ملخص توقعات التدفقات النقدية والأقساط"""
    permission_classes = [IsInternalCRMUser, ModulePermission]
    module_id = 'reports'
    module_action_map = {'GET': 'financial_reports'}
    allowed_roles = ['admin', 'sales_manager', 'accountant']

    @extend_schema(
        summary="توقعات التدفقات النقدية للـ 12 شهراً القادمة",
        description="استرجاع مبالغ الأقساط المستحقة والمتوقعة والمحصلة لكل شهر قادم.",
        responses={
            200: inline_serializer(
                name='CashFlowSummaryResponse',
                fields={
                    'forecast_period': serializers.CharField(),
                    'projections': serializers.ListField(child=serializers.JSONField()),
                }
            )
        }
    )
    def get(self, request):
        today = timezone.now().date()
        months_data = []

        for i in range(12):
            # Calculate next 12 months
            target_month = (today.month - 1 + i) % 12 + 1
            target_year = today.year + ((today.month - 1 + i) // 12)
            
            installments = Installment.objects.filter(
                due_date__year=target_year,
                due_date__month=target_month
            ).aggregate(
                expected=Sum('amount'),
                collected=Sum('paid_amount'),
                count=Count('id')
            )

            months_data.append({
                'year': target_year,
                'month': target_month,
                'label': f'{target_year}-{target_month:02d}',
                'expected_amount': float(installments['expected'] or 0),
                'collected_amount': float(installments['collected'] or 0),
                'installments_count': installments['count'] or 0,
            })

        return Response({
            'forecast_period': '12_months',
            'projections': months_data
        })
