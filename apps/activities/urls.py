"""Activities Web URLs"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.activity_list_view, name='activity_list'),
    path('create/', views.activity_create_view, name='activity_create'),
    path('<int:pk>/edit/', views.activity_update_view, name='activity_update'),
    path('<int:pk>/complete/', views.activity_complete, name='activity_complete'),
    path('lead/<int:lead_id>/quick-add/', views.activity_quick_add, name='activity_quick_add'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('calendar/events/', views.calendar_events_api, name='calendar_events'),
]
