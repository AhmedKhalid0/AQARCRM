"""Notification Views — List, mark read, mark all read, delete."""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib import messages
from .models import Notification


@login_required
def notification_list_view(request):
    """List notifications with filter tabs for all, unread, and read."""
    status_filter = request.GET.get('status', 'all')
    qs = Notification.objects.filter(user=request.user).order_by('-created_at')

    unread_count = qs.filter(is_read=False).count()
    read_count = qs.filter(is_read=True).count()
    all_count = qs.count()

    if status_filter == 'unread':
        notifications = qs.filter(is_read=False)
    elif status_filter == 'read':
        notifications = qs.filter(is_read=True)
    else:
        notifications = qs

    return render(request, 'notifications/notification_list.html', {
        'notifications': notifications[:100],
        'status_filter': status_filter,
        'unread_count': unread_count,
        'read_count': read_count,
        'all_count': all_count,
    })


@login_required
def mark_notification_read(request, pk):
    """Mark a single notification as read and redirect to its destination URL."""
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    if not notif.is_read:
        notif.is_read = True
        notif.save(update_fields=['is_read'])

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'ok', 'is_read': True})

    if notif.url:
        return redirect(notif.url)
    return redirect('notification_list')


@login_required
@require_POST
def mark_all_read_view(request):
    """Mark all unread notifications as read."""
    updated = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'ok', 'updated': updated})
    messages.success(request, 'تم تحديد جميع الإشعارات كمقروءة.')
    return redirect('notification_list')


@login_required
@require_POST
def delete_notification_view(request, pk):
    """Delete a single notification."""
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.delete()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'ok'})
    messages.success(request, 'تم حذف الإشعار بنجاح.')
    return redirect('notification_list')


@login_required
@require_POST
def clear_read_notifications_view(request):
    """Delete all read notifications for the current user."""
    deleted_count, _ = Notification.objects.filter(user=request.user, is_read=True).delete()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'ok', 'deleted': deleted_count})
    messages.success(request, f'تم مسح {deleted_count} إشعار مقروء.')
    return redirect('notification_list')
