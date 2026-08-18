"""Brokers app URLs."""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.broker_list_view, name='broker_list'),
    path('create/', views.broker_create_view, name='broker_create'),
    path('<int:pk>/', views.broker_detail_view, name='broker_detail'),
    path('<int:pk>/edit/', views.broker_edit_view, name='broker_edit'),
    path('<int:pk>/delete/', views.broker_delete_view, name='broker_delete'),
    path('commissions/', views.broker_commission_list_view, name='broker_commission_list'),
    path('commissions/<int:pk>/approve/', views.approve_broker_commission_view, name='approve_broker_commission'),
    path('commissions/<int:pk>/pay/', views.pay_broker_commission_view, name='pay_broker_commission'),
    
    # Public Live Units Portal for Brokers
    path('portal/<uuid:token>/', views.broker_public_portal_view, name='broker_public_portal'),
    path('portal/<uuid:token>/submit-lead/', views.broker_submit_lead_view, name='broker_submit_lead'),
]
