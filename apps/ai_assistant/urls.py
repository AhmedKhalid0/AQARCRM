"""URL Configuration for AI Assistant."""
from django.urls import path
from . import views

app_name = 'ai_assistant'

urlpatterns = [
    path('chat/drawer/', views.ai_chat_drawer_view, name='chat_drawer'),
    path('chat/send/', views.ai_chat_send_message_view, name='chat_send'),
    path('chat/clear/', views.ai_chat_clear_view, name='chat_clear'),
    path('chat/export/<int:message_id>/', views.ai_chat_export_excel_view, name='chat_export_excel'),
]
