"""
Accounts Web URL Patterns
"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('settings/users/', views.user_list_view, name='user_list'),
    path('settings/users/create/', views.user_create_view, name='user_create'),
    path('settings/users/<int:pk>/edit/', views.user_update_view, name='user_update'),
]
