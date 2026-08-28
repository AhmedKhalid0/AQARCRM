"""Common app URLs including secure media access."""
from django.urls import path, re_path
from . import views

urlpatterns = [
    re_path(r'^media/secure/(?P<filepath>.+)$', views.secure_media_view, name='secure_media'),
]
