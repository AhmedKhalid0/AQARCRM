"""Projects Web URLs"""
from django.urls import path
from . import views

urlpatterns = [
    path('', views.project_list_view, name='project_list'),
    path('units/', views.unit_list_view, name='unit_list'),
    path('create/', views.project_create_view, name='project_create'),
    path('<int:pk>/', views.project_detail_view, name='project_detail'),
    path('<int:pk>/edit/', views.project_update_view, name='project_update'),
    path('<int:pk>/files/upload/', views.project_file_upload_view, name='project_file_upload'),
    path('<int:pk>/images/upload/', views.project_image_upload_view, name='project_image_upload'),
    path('files/<int:pk>/delete/', views.project_file_delete_view, name='project_file_delete'),
    path('<int:project_pk>/units/create/', views.unit_create_view, name='unit_create'),
    path('units/<int:pk>/', views.unit_detail_view, name='unit_detail'),
    path('units/<int:pk>/edit/', views.unit_update_view, name='unit_update'),
    path('units/<int:pk>/images/upload/', views.unit_image_upload_view, name='unit_image_upload'),
    path('units/<int:pk>/toggle-public/', views.unit_toggle_public_view, name='unit_toggle_public'),
    path('units/<int:pk>/features/add/', views.unit_add_feature_view, name='unit_add_feature'),
    path('features/<int:pk>/delete/', views.unit_delete_feature_view, name='unit_delete_feature'),
    path('units/<int:pk>/attachments/upload/', views.unit_attachment_upload_view, name='unit_attachment_upload'),
    path('units/<int:pk>/status/', views.unit_status_change_view, name='unit_status_change'),
    path('calculator/', views.price_calculator_view, name='price_calculator'),
    # Public pages (no login required)
    path('showcase/', views.public_units_list_view, name='public_units'),
    path('showcase/<int:pk>/', views.public_unit_detail_view, name='public_unit_detail'),
]
