from django.urls import path
from .api_views import MetaWebhookView, SendWhatsAppMessageAPIView

urlpatterns = [
    path('webhook/', MetaWebhookView.as_view(), name='whatsapp_webhook'),
    path('send/', SendWhatsAppMessageAPIView.as_view(), name='whatsapp_send_api'),
]

