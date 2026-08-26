"""URL Configuration for AI Assistant & Recommendation Engine."""
from django.urls import path
from . import views

app_name = 'ai_assistant'

urlpatterns = [
    # ─── Dedicated Standalone AI Chat Page ───
    path('', views.ai_chat_page_view, name='index'),
    path('chat/', views.ai_chat_page_view, name='chat_page'),

    # ─── AI Executive Chat & Analysis Endpoints ───
    path('chat/drawer/', views.ai_chat_drawer_view, name='chat_drawer'),
    path('chat/send/', views.ai_chat_send_message_view, name='chat_send'),
    path('chat/clear/', views.ai_chat_clear_view, name='chat_clear'),
    path('chat/export/<int:message_id>/', views.ai_chat_export_excel_view, name='chat_export_excel'),
    path('chat/export-pdf/<int:message_id>/', views.ai_chat_export_pdf_view, name='chat_export_pdf'),
    path('chat/confirm-action/<int:message_id>/', views.ai_chat_confirm_action_view, name='chat_confirm_action'),
    path('chat/cancel-action/<int:message_id>/', views.ai_chat_cancel_action_view, name='chat_cancel_action'),

    # ─── Chat Sessions & History ───
    path('chat/sessions/', views.ai_sessions_list_view, name='sessions_list'),
    path('chat/session/new/', views.ai_session_new_view, name='session_new'),
    path('chat/session/<int:session_id>/switch/', views.ai_session_switch_view, name='session_switch'),
    path('chat/session/<int:session_id>/delete/', views.ai_session_delete_view, name='session_delete'),

    # ─── AI Recommendations & Smart Matching ───
    path('recommendations/lead/<int:lead_id>/', views.ai_lead_recommendations_view, name='lead_recommendations'),
    path('recommendations/unit/<int:unit_id>/', views.ai_unit_buyers_match_view, name='unit_buyers_match'),
    path('pitch/generate/', views.ai_generate_pitch_view, name='generate_pitch'),
]
