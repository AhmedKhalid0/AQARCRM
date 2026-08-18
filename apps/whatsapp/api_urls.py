from django.urls import path
from .api_views import MetaWebhookView

urlpatterns = [
    path('webhook/', MetaWebhookView.as_view(), name='whatsapp_webhook'),
]
