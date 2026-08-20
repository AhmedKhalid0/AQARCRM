"""URL Configuration for AI Assistant & Recommendation Engine."""
from django.urls import path
from . import views

app_name = 'ai_assistant'

urlpatterns = [
    # ─── AI Executive Chat & Analysis ───
    path('chat/drawer/', views.ai_chat_drawer_view, name='chat_drawer'),
    path('chat/send/', views.ai_chat_send_message_view, name='chat_send'),
    path('chat/clear/', views.ai_chat_clear_view, name='chat_clear'),
    path('chat/export/<int:message_id>/', views.ai_chat_export_excel_view, name='chat_export_excel'),

    # ─── AI Recommendations & Smart Matching ───
    path('recommendations/lead/<int:lead_id>/', views.ai_lead_recommendations_view, name='lead_recommendations'),
    path('recommendations/unit/<int:unit_id>/', views.ai_unit_buyers_match_view, name='unit_buyers_match'),
    path('pitch/generate/', views.ai_generate_pitch_view, name='generate_pitch'),
]
