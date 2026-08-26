"""
Accounts API URL Patterns
"""
from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import api_views

router = DefaultRouter()
router.register(r'roles', api_views.RoleViewSet, basename='api-role')
router.register(r'users', api_views.UserProfileViewSet, basename='api-user')

urlpatterns = [
    path('login/', TokenObtainPairView.as_view(), name='api-token'),
    path('refresh/', TokenRefreshView.as_view(), name='api-token-refresh'),
    path('me/', api_views.me_view, name='api-me'),
    path('change-password/', api_views.change_password_api_view, name='api-change-password'),
] + router.urls
