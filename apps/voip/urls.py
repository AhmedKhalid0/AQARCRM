"""
VoIP App URL Patterns.
"""
from django.urls import path
from . import views

app_name = 'voip'

urlpatterns = [
    path('settings/', views.voip_settings_view, name='settings'),
    path('calls/', views.call_list_view, name='call_list'),
    path('missed/', views.missed_calls_dashboard_view, name='missed_calls'),
    path('call/initiate/', views.initiate_call_view, name='initiate_call'),
    path('call/hangup/', views.hangup_call_view, name='hangup_call'),
    path('call/simulate-inbound/', views.simulate_incoming_call_view, name='simulate_inbound'),
    path('call/<str:call_id>/callback-done/', views.mark_callback_completed_view, name='mark_callback_completed'),
    path('call/<str:call_id>/ai-analyze/', views.trigger_ai_analysis_view, name='trigger_ai_analysis'),
    path('webhook/', views.call_webhook_view, name='webhook'),
]
