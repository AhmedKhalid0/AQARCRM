"""
Client Portal Authentication Decorators
Ensures client portal requests are authenticated via secure session.
"""
from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from apps.client_portal.models import ClientAccount


def client_login_required(view_func):
    """
    Decorator for views that require client portal authentication.
    Checks request.session['client_account_id'] and injects request.client_account.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        client_id = request.session.get('client_account_id')
        if not client_id:
            return redirect('client_portal:portal_login')

        try:
            client_account = ClientAccount.objects.select_related('lead').get(id=client_id, is_active=True)
            request.client_account = client_account
        except ClientAccount.DoesNotExist:
            request.session.pop('client_account_id', None)
            messages.error(request, "انتهت صلاحية جلسة الدخول، يرجى تسجيل الدخول مجدداً.")
            return redirect('client_portal:portal_login')

        return view_func(request, *args, **kwargs)
    return _wrapped_view
