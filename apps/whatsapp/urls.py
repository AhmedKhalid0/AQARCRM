from django.urls import path
from . import views

urlpatterns = [
    path('inbox/', views.inbox_view, name='whatsapp_inbox'),
    path('thread/<int:pk>/', views.conversation_thread_view, name='whatsapp_thread'),
    path('send/<int:pk>/', views.send_message_view, name='whatsapp_send_message'),
    path('lead-chat/<int:lead_id>/', views.lead_chat_widget_view, name='whatsapp_lead_chat'),
    path('settings/', views.settings_view, name='whatsapp_settings'),
    path('settings/test-connection/', views.test_connection_view, name='whatsapp_test_connection'),
]
