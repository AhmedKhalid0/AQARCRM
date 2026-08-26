"""
Commissions App API URLs.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api_views import CommissionPlanViewSet, DealCommissionViewSet, SalesTargetViewSet

router = DefaultRouter()
router.register(r'plans', CommissionPlanViewSet, basename='api_commission_plan')
router.register(r'deals', DealCommissionViewSet, basename='api_deal_commission')
router.register(r'targets', SalesTargetViewSet, basename='api_sales_target')

urlpatterns = [
    path('', include(router.urls)),
]
