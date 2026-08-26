"""
SMS App API URLs.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api_views import SMSTemplateViewSet, SMSCampaignViewSet, SMSMessageLogViewSet, SendSMSAPIView

router = DefaultRouter()
router.register(r'templates', SMSTemplateViewSet, basename='api_sms_template')
router.register(r'campaigns', SMSCampaignViewSet, basename='api_sms_campaign')
router.register(r'logs', SMSMessageLogViewSet, basename='api_sms_log')

urlpatterns = [
    path('send/', SendSMSAPIView.as_view(), name='api_sms_send'),
    path('', include(router.urls)),
]
