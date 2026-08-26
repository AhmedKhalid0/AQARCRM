"""
AI Assistant App API URLs.
"""
from django.urls import path
from .api_views import AIChatAPIView, AILeadSummaryAPIView

urlpatterns = [
    path('chat/', AIChatAPIView.as_view(), name='api_ai_chat'),
    path('leads/<int:lead_id>/summary/', AILeadSummaryAPIView.as_view(), name='api_ai_lead_summary'),
]
