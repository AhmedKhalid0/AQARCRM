from django.urls import path
from . import views

app_name = 'automation'

urlpatterns = [
    path('', views.rule_list_view, name='rule_list'),
    path('templates/', views.template_library_view, name='template_library'),
    path('templates/<int:pk>/favorite/', views.template_toggle_favorite_view, name='template_toggle_favorite'),
    path('rules/create/', views.rule_create_view, name='rule_create'),
    path('rules/<int:pk>/edit/', views.rule_update_view, name='rule_update'),
    path('rules/<int:pk>/toggle/', views.rule_toggle_active_view, name='rule_toggle'),
    path('rules/<int:pk>/delete/', views.rule_delete_view, name='rule_delete'),
    path('rules/<int:pk>/test/', views.rule_test_trigger_view, name='rule_test'),
    path('logs/', views.log_list_view, name='log_list'),
]
