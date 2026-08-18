"""Activities Web URLs"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.activity_list_view, name='activity_list'),
    path('create/', views.activity_create_view, name='activity_create'),
    path('<int:pk>/edit/', views.activity_update_view, name='activity_update'),
    path('<int:pk>/delete/', views.activity_delete_view, name='activity_delete'),
    path('<int:pk>/complete/', views.activity_complete, name='activity_complete'),
    path('quick-add/<int:lead_id>/', views.activity_quick_add, name='activity_quick_add'),
    path('lead/<int:lead_id>/quick-add/', views.activity_quick_add, name='activity_quick_add_lead'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('calendar/events/', views.calendar_events_api, name='calendar_events'),
    # WhatsApp Templates & Engine
    path('whatsapp-templates/', views.whatsapp_templates_list_view, name='whatsapp_templates_list'),
    path('whatsapp-templates/create/', views.whatsapp_template_create_view, name='whatsapp_template_create'),
    path('whatsapp-templates/<int:pk>/edit/', views.whatsapp_template_update_view, name='whatsapp_template_update'),
    path('whatsapp-templates/<int:pk>/delete/', views.whatsapp_template_delete_view, name='whatsapp_template_delete'),
    path('api/whatsapp/render/', views.whatsapp_template_render_api, name='whatsapp_template_render_api'),
    path('api/whatsapp/send-log/', views.whatsapp_send_log_api, name='whatsapp_send_log_api'),
]
