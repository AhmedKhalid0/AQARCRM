from rest_framework.routers import DefaultRouter
from .api_views import StageViewSet

router = DefaultRouter()
router.register(r'stages', StageViewSet, basename='api-stages')

urlpatterns = router.urls
