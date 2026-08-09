"""
AQAR CRM - Root URL Configuration
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Django Admin
    path('admin/', admin.site.urls),

    # Web URLs
    path('', include('apps.accounts.urls')),
    path('projects/', include('apps.projects.urls')),
    path('leads/', include('apps.leads.urls')),
    path('pipeline/', include('apps.pipeline.urls')),
    path('activities/', include('apps.activities.urls')),
    path('settings/', include('apps.settings_app.urls')),
    path('audit/', include('apps.audit.urls')),

    # API URLs
    path('api/v1/auth/', include('apps.accounts.api_urls')),
    path('api/v1/projects/', include('apps.projects.api_urls')),
    path('api/v1/settings/', include('apps.settings_app.api_urls')),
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
