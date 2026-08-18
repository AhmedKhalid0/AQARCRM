from django.urls import path
from .api_views import MetaLeadGenWebhookView

urlpatterns = [
    path('webhook/', MetaLeadGenWebhookView.as_view(), name='meta_leadgen_webhook'),
]
