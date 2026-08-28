"""
AQAR CRM - Root URL Configuration
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from apps.leads.views import check_phone_api
from apps.settings_app.views import manifest_view, service_worker_view, offline_view

urlpatterns = [
    # PWA Endpoints (Served at Root Scope)
    path('manifest.json', manifest_view, name='pwa_manifest'),
    path('sw.js', service_worker_view, name='pwa_sw'),
    path('offline/', offline_view, name='pwa_offline'),

    # Django Admin
    path('admin/', admin.site.urls),

    # i18n
    path('i18n/', include('django.conf.urls.i18n')),

    # Web URLs
    path('', include('apps.accounts.urls')),
    path('projects/', include('apps.projects.urls')),
    path('leads/', include('apps.leads.urls')),
    path('pipeline/', include('apps.pipeline.urls')),
    path('activities/', include('apps.activities.urls')),
    path('requests/', include('apps.client_requests.urls')),
    path('contracts/', include('apps.payments.urls')),
    path('reports/', include('apps.reports.urls')),
    path('commissions/', include('apps.commissions.urls')),
    path('brokers/', include('apps.brokers.urls')),
    path('settings/', include('apps.settings_app.urls')),
    path('audit/', include('apps.audit.urls')),
    path('notifications/', include('apps.notifications.urls')),
    path('whatsapp/', include('apps.whatsapp.urls')),
    path('meta-leads/', include('apps.meta_leads.urls')),
    path('cheques/', include('apps.cheques.urls')),
    path('sms/', include('apps.sms.urls')),
    path('ai/', include('apps.ai_assistant.urls')),
    path('voip/', include('apps.voip.urls', namespace='voip')),
    path('automation/', include('apps.automation.urls', namespace='automation')),
    path('saas-master/', include('apps.saas_master.urls', namespace='saas_master')),
    path('portal/', include('apps.client_portal.urls', namespace='client_portal')),
    path('', include('apps.common.urls')),


    # API Documentation (OpenAPI 3.0 & Swagger UI) - Protected for Admin/Staff only
    path('api/schema/', __import__('drf_spectacular.views').views.SpectacularAPIView.as_view(permission_classes=[__import__('rest_framework.permissions').permissions.IsAdminUser]), name='schema'),
    path('api/docs/', __import__('drf_spectacular.views').views.SpectacularSwaggerView.as_view(url_name='schema', permission_classes=[__import__('rest_framework.permissions').permissions.IsAdminUser]), name='swagger-ui'),
    path('api/redoc/', __import__('drf_spectacular.views').views.SpectacularRedocView.as_view(url_name='schema', permission_classes=[__import__('rest_framework.permissions').permissions.IsAdminUser]), name='redoc'),

    # REST API Endpoints v1
    path('api/v1/auth/', include('apps.accounts.api_urls')),
    path('api/v1/projects/', include('apps.projects.api_urls')),
    path('api/v1/settings/', include('apps.settings_app.api_urls')),
    path('api/v1/leads/', include('apps.leads.api_urls')),
    path('api/v1/pipeline/', include('apps.pipeline.api_urls')),
    path('api/v1/activities/', include('apps.activities.api_urls')),
    path('api/v1/contracts/', include('apps.payments.api_urls')),
    path('api/v1/payments/', include('apps.payments.api_urls')),
    path('api/v1/cheques/', include('apps.cheques.api_urls')),
    path('api/v1/requests/', include('apps.client_requests.api_urls')),
    path('api/v1/commissions/', include('apps.commissions.api_urls')),
    path('api/v1/brokers/', include('apps.brokers.api_urls')),
    path('api/v1/notifications/', include('apps.notifications.api_urls')),
    path('api/v1/reports/', include('apps.reports.api_urls')),
    path('api/v1/sms/', include('apps.sms.api_urls')),
    path('api/v1/ai/', include('apps.ai_assistant.api_urls')),
    path('api/whatsapp/', include('apps.whatsapp.api_urls')),
    path('api/meta/leadgen/', include('apps.meta_leads.api_urls')),

    # Utility APIs
    path('api/check-phone/', check_phone_api, name='check_phone_api'),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

    # Debug Toolbar
    try:
        import debug_toolbar
        urlpatterns += [path('__debug__/', include(debug_toolbar.urls))]
    except ImportError:
        pass
