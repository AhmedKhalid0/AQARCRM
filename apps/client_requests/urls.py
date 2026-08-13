from django.urls import path
from . import views

urlpatterns = [
    path('', views.request_list_view, name='request_list'),
    path('create/', views.request_create_view, name='request_create'),
    path('<int:pk>/', views.request_detail_view, name='request_detail'),
    path('<int:pk>/edit/', views.request_update_view, name='request_update'),
]
