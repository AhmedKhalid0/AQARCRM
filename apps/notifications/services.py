"""
Notification Services — Helper functions for in-app & real-time notification dispatching.
"""
import logging
from .models import Notification

logger = logging.getLogger(__name__)


def create_notification(user, title, message, notification_type='system', link_url=''):
    """إنشاء وحفظ إشعار جديد للمستخدم مع إمكانية البث اللحظي عبر WebSocket."""
    if not user:
        return None

    # Map generic types to supported model choices
    valid_types = [t[0] for t in Notification.TYPES]
    if notification_type not in valid_types:
        notification_type = 'system'

    notif = Notification.objects.create(
        user=user,
        title=title,
        message=message,
        notification_type=notification_type,
        url=link_url or ''
    )
    return notif
