"""
Accounts Web URL Patterns
"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    
    # User Management
    path('settings/users/', views.user_list_view, name='user_list'),
    path('settings/users/create/', views.user_create_view, name='user_create'),
    path('settings/users/<int:pk>/edit/', views.user_update_view, name='user_update'),

    # Role & Permissions Management
    path('settings/roles/', views.role_list_view, name='role_list'),
    path('settings/roles/create/', views.role_create_view, name='role_create'),
    path('settings/roles/<int:pk>/edit/', views.role_update_view, name='role_update'),
    path('settings/roles/<int:pk>/delete/', views.role_delete_view, name='role_delete'),
]
