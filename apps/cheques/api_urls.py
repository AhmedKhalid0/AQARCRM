"""
Cheques App API URLs.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api_views import ChequeViewSet, ChequePortfolioViewSet

router = DefaultRouter()
router.register(r'cheques', ChequeViewSet, basename='api_cheque')
router.register(r'portfolios', ChequePortfolioViewSet, basename='api_portfolio')

urlpatterns = [
    path('', include(router.urls)),
]
