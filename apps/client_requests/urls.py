from django.urls import path
from . import views

urlpatterns = [
    path('', views.request_list_view, name='request_list'),
    path('create/', views.request_create_view, name='request_create'),
    path('<int:pk>/', views.request_detail_view, name='request_detail'),
    path('<int:pk>/edit/', views.request_update_view, name='request_update'),
    path('<int:pk>/delete/', views.request_delete_view, name='request_delete'),
    
    # Workflow Actions
    path('<int:pk>/status/<int:status_id>/', views.request_change_status, name='request_change_status'),
    path('<int:pk>/propose/<int:unit_id>/', views.request_propose_unit_action, name='request_propose_unit'),
    path('<int:pk>/feedback/<int:proposal_id>/', views.request_proposal_feedback_action, name='request_proposal_feedback'),
    path('<int:pk>/close-won/', views.request_close_won_action, name='request_close_won'),
    path('<int:pk>/close-lost/', views.request_close_lost_action, name='request_close_lost'),
    path('<int:pk>/schedule-viewing/', views.request_schedule_viewing_action, name='request_schedule_viewing'),
]
