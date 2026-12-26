"""
Notifications API Views.
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.accounts.permissions import IsInternalCRMUser
from .models import Notification
from .serializers import NotificationSerializer


class NotificationViewSet(viewsets.ModelViewSet):
    """إشعارات وتنبيهات المستخدم الحالية"""
    serializer_class = NotificationSerializer
    permission_classes = [IsInternalCRMUser]
    http_method_names = ['get', 'post', 'delete']

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        if not self.request.user.is_authenticated:
            return Notification.objects.none()
        return Notification.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """تحديد الإشعار كمقروء"""
        notif = self.get_object()
        notif.is_read = True
        notif.save(update_fields=['is_read'])
        return Response({'message': 'تم تحديد الإشعار كمقروء.', 'id': notif.id})

    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        """تحديد جميع إشعارات المستخدم كمقروءة"""
        count = self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({'message': 'تم تحديد كافة الإشعارات كمقروءة.', 'updated_count': count})

    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        """عدد الإشعارات غير المقروءة للمستخدم الحالي"""
        count = self.get_queryset().filter(is_read=False).count()
        return Response({'unread_count': count})
