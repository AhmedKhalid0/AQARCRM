from django.urls import path
from . import views

urlpatterns = [
    # Report pages
    path('', views.dashboard_view, name='reports_dashboard'),
    path('sales-performance/', views.sales_performance_view, name='reports_sales'),
    path('pipeline-analytics/', views.pipeline_analytics_view, name='reports_pipeline'),
    path('projects/', views.project_report_view, name='reports_projects'),
    path('financial/', views.financial_report_view, name='reports_financial'),
    path('cash-flow/', views.cash_flow_report_view, name='reports_cash_flow'),
    path('activities/', views.activity_report_view, name='reports_activities'),
    path('marketing/', views.marketing_report_view, name='reports_marketing'),
    path('inventory/', views.inventory_report_view, name='reports_inventory'),

    # Excel exports
    path('export/financial/', views.reports_export_view, name='reports_export'),
    path('export/cash-flow/', views.export_cash_flow_report, name='export_cash_flow'),
    path('export/sales/', views.export_sales_performance, name='export_sales'),
    path('export/pipeline/', views.export_pipeline_analytics, name='export_pipeline'),
    path('export/projects/', views.export_project_report, name='export_projects'),
    path('export/activities/', views.export_activity_report, name='export_activities'),
]
