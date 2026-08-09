"""Projects API URLs"""
from rest_framework.routers import DefaultRouter
from . import api_views

router = DefaultRouter()
router.register(r'', api_views.ProjectViewSet, basename='api-project')
router.register(r'units', api_views.UnitViewSet, basename='api-unit')
router.register(r'unit-types', api_views.UnitTypeViewSet, basename='api-unit-type')
router.register(r'unit-statuses', api_views.UnitStatusViewSet, basename='api-unit-status')

urlpatterns = router.urls
