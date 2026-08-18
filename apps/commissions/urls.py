"""Commissions and Targets URL configuration."""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.commission_dashboard_view, name='commission_dashboard'),
    path('deals/', views.deal_commission_list_view, name='deal_commission_list'),
    path('deals/<int:pk>/approve/', views.approve_commission_view, name='approve_commission'),
    path('deals/<int:pk>/pay/', views.pay_commission_view, name='pay_commission'),
    path('targets/', views.sales_target_list_view, name='sales_target_list'),
    path('targets/create/', views.sales_target_create_view, name='sales_target_create'),
    path('targets/bulk/', views.sales_target_bulk_create_view, name='sales_target_bulk_create'),
    path('targets/<int:pk>/edit/', views.sales_target_edit_view, name='sales_target_edit'),
    path('targets/<int:pk>/delete/', views.sales_target_delete_view, name='sales_target_delete'),
    path('my/', views.my_commissions_view, name='my_commissions'),
    path('plans/', views.commission_plan_list_view, name='commission_plan_list'),
    path('recalculate/', views.recalculate_all_commissions_view, name='recalculate_all_commissions'),
]
