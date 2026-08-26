"""
Reports App API URLs.
"""
from django.urls import path
from .api_views import ExecutiveKPIsAPIView, CashFlowSummaryAPIView

urlpatterns = [
    path('kpis/', ExecutiveKPIsAPIView.as_view(), name='api_reports_kpis'),
    path('cash-flow-summary/', CashFlowSummaryAPIView.as_view(), name='api_reports_cash_flow_summary'),
]
