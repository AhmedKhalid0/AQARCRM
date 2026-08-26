"""
Client Requests App API URLs.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api_views import RequestStatusViewSet, ClientRequestViewSet

router = DefaultRouter()
router.register(r'requests', ClientRequestViewSet, basename='api_client_request')
router.register(r'statuses', RequestStatusViewSet, basename='api_request_status')

urlpatterns = [
    path('', include(router.urls)),
]
