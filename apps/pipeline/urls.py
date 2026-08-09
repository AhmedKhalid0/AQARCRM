"""Pipeline Web URLs - Kanban Board"""
from django.urls import path
from apps.leads.views import pipeline_view, pipeline_move_lead, pipeline_quick_add

urlpatterns = [
    path('', pipeline_view, name='pipeline'),
    path('move/<int:pk>/', pipeline_move_lead, name='pipeline_move_lead'),
    path('quick-add/', pipeline_quick_add, name='pipeline_quick_add'),
]
