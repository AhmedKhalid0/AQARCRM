from rest_framework.routers import DefaultRouter
from .api_views import ActivityViewSet

router = DefaultRouter()
router.register(r'activities', ActivityViewSet, basename='api-activities')

urlpatterns = router.urls
