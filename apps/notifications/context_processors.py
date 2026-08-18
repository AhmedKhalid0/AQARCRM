from django.shortcuts import render
from .models import Notification

def unread_notifications(request):
    if hasattr(request, 'user') and request.user.is_authenticated:
        qs = Notification.objects.filter(user=request.user, is_read=False).order_by('-created_at')
        return {
            'unread_notifications_count': qs.count(),
            'recent_notifications': qs[:5]
        }
    return {}
