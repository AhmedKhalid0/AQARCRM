"""Projects Web URLs"""
from django.urls import path
from . import views
from . import import_export_views

urlpatterns = [
    path('', views.project_list_view, name='project_list'),
    path('units/', views.unit_list_view, name='unit_list'),
    path('units/import/', import_export_views.unit_import_view, name='unit_import'),
    path('units/import/template/', import_export_views.unit_download_import_template_view, name='unit_download_import_template'),
    path('units/export/', import_export_views.unit_export_view, name='unit_export'),
    path('create/', views.project_create_view, name='project_create'),
    path('<int:pk>/', views.project_detail_view, name='project_detail'),
    path('<int:pk>/edit/', views.project_update_view, name='project_update'),
    path('<int:pk>/files/upload/', views.project_file_upload_view, name='project_file_upload'),
    path('<int:pk>/images/upload/', views.project_image_upload_view, name='project_image_upload'),
    path('files/<int:pk>/delete/', views.project_file_delete_view, name='project_file_delete'),
    path('<int:project_pk>/units/create/', views.unit_create_view, name='unit_create'),
    path('units/create/', views.unit_create_view, name='unit_create_general'),
    path('units/<int:pk>/', views.unit_detail_view, name='unit_detail'),
    path('units/<int:pk>/edit/', views.unit_update_view, name='unit_update'),
    path('units/<int:pk>/images/upload/', views.unit_image_upload_view, name='unit_image_upload'),
    path('units/<int:pk>/toggle-public/', views.unit_toggle_public_view, name='unit_toggle_public'),
    path('units/<int:pk>/features/add/', views.unit_add_feature_view, name='unit_add_feature'),
    path('features/<int:pk>/delete/', views.unit_delete_feature_view, name='unit_delete_feature'),
    path('units/<int:pk>/attachments/upload/', views.unit_attachment_upload_view, name='unit_attachment_upload'),
    path('units/<int:pk>/status/', views.unit_status_change_view, name='unit_status_change'),
    path('units/<int:pk>/resale/', views.unit_convert_to_resale_view, name='unit_convert_to_resale'),
    path('units/<int:pk>/resale/sync/', views.unit_sync_resale_from_contract_view, name='unit_sync_resale_from_contract'),
    path('units/<int:pk>/resale/cancel/', views.unit_cancel_resale_view, name='unit_cancel_resale'),
    path('units/<int:pk>/quick-reserve/', views.quick_reserve_unit_view, name='quick_reserve_unit'),
    path('units/<int:pk>/cancel-reservation/', views.unit_cancel_reservation_view, name='unit_cancel_reservation'),
    # Sales Launches (Phases)
    path('<int:project_pk>/launches/create/', views.project_launch_create_view, name='project_launch_create'),
    path('launches/<int:pk>/edit/', views.project_launch_update_view, name='project_launch_update'),
    path('launches/<int:pk>/delete/', views.project_launch_delete_view, name='project_launch_delete'),
    path('launches/<int:pk>/status/<str:new_status>/', views.project_launch_status_toggle_view, name='project_launch_status_toggle'),
    # Construction Milestones & Progress Updates
    path('<int:project_pk>/milestones/create/', views.project_milestone_create_view, name='project_milestone_create'),
    path('milestones/<int:pk>/edit/', views.project_milestone_update_view, name='project_milestone_update'),
    path('milestones/<int:pk>/delete/', views.project_milestone_delete_view, name='project_milestone_delete'),
    path('milestones/<int:pk>/progress/', views.project_milestone_progress_update_view, name='project_milestone_progress_update'),
    # Project Payment Plans
    path('<int:project_pk>/payment-plans/create/', views.project_payment_plan_create_view, name='project_payment_plan_create'),
    path('payment-plans/<int:pk>/delete/', views.project_payment_plan_delete_view, name='project_payment_plan_delete'),
    path('calculator/', views.price_calculator_view, name='price_calculator'),
    # Public pages (no login required)
    path('showcase/', views.public_units_list_view, name='public_units'),
    path('showcase/<int:pk>/', views.public_unit_detail_view, name='public_unit_detail'),
]
