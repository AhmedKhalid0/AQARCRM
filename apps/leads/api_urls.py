from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api_views import LeadViewSet
from .views import lead_detail_api

router = DefaultRouter()
router.register(r'leads', LeadViewSet, basename='api-leads')

urlpatterns = [
    path('', include(router.urls)),
    path('leads/<int:pk>/detail/', lead_detail_api, name='lead_detail_api'),
]

