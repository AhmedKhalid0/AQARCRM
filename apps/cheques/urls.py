from django.urls import path
from . import views

urlpatterns = [
    # Dashboard & Master List
    path('', views.cheques_dashboard_view, name='cheques_dashboard'),
    path('list/', views.cheques_list_view, name='cheques_list'),
    
    # Cheque CRUD
    path('create/', views.cheque_create_view, name='cheque_create'),
    path('<int:pk>/', views.cheque_detail_view, name='cheque_detail'),
    path('<int:pk>/edit/', views.cheque_update_view, name='cheque_update'),
    path('<int:pk>/delete/', views.cheque_delete_view, name='cheque_delete'),
    
    # Batch Generator from Contract
    path('generate-from-contract/<int:invoice_pk>/', views.cheque_batch_generate_view, name='cheque_batch_generate'),
    
    # Portfolios
    path('portfolios/', views.portfolio_list_view, name='portfolio_list'),
    path('portfolios/create/', views.portfolio_create_view, name='portfolio_create'),
    path('portfolios/<int:pk>/', views.portfolio_detail_view, name='portfolio_detail'),
    path('portfolios/<int:pk>/print/', views.portfolio_print_view, name='portfolio_print'),
    
    # AJAX Lifecycle Actions
    path('<int:pk>/collect/', views.cheque_collect_ajax, name='cheque_collect_ajax'),
    path('<int:pk>/bounce/', views.cheque_bounce_ajax, name='cheque_bounce_ajax'),
    path('<int:pk>/replace/', views.cheque_replace_ajax, name='cheque_replace_ajax'),
    path('<int:pk>/return/', views.cheque_return_ajax, name='cheque_return_ajax'),
]
