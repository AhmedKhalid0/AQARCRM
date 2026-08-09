"""Audit Views - View audit log entries."""
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import redirect
from auditlog.models import LogEntry
from apps.accounts.permissions import has_role

@login_required
def audit_log_view(request):
    if not has_role(request.user, 'admin', 'sales_manager'):
        messages.error(request, 'ليس لديك صلاحية الوصول.')
        return redirect('dashboard')

    entries = LogEntry.objects.select_related('actor', 'content_type').order_by('-timestamp')[:200]

    # Filters
    actor_filter = request.GET.get('actor', '')
    if actor_filter:
        entries = entries.filter(actor_id=actor_filter)

    action_filter = request.GET.get('action', '')
    if action_filter:
        entries = entries.filter(action=int(action_filter))

    context = {
        'entries': entries,
        'actor_filter': actor_filter,
        'action_filter': action_filter,
    }
    return render(request, 'audit/audit_log.html', context)
