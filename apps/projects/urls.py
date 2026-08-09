"""Projects Web URLs"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.project_list_view, name='project_list'),
    path('create/', views.project_create_view, name='project_create'),
    path('<int:pk>/', views.project_detail_view, name='project_detail'),
    path('<int:pk>/edit/', views.project_update_view, name='project_update'),
    path('<int:project_pk>/units/create/', views.unit_create_view, name='unit_create'),
    path('units/<int:pk>/edit/', views.unit_update_view, name='unit_update'),
]
