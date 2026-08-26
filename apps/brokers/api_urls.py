"""
Brokers App API URLs.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api_views import BrokerCompanyViewSet, BrokerCommissionViewSet

router = DefaultRouter()
router.register(r'companies', BrokerCompanyViewSet, basename='api_broker_company')
router.register(r'commissions', BrokerCommissionViewSet, basename='api_broker_commission')

urlpatterns = [
    path('', include(router.urls)),
]
