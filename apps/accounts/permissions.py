"""
Custom Permission Classes for AQAR CRM
"""
from rest_framework.permissions import BasePermission


class IsAdmin(BasePermission):
    """Only Admin users."""
    message = 'ليس لديك صلاحية الوصول. مطلوب صلاحية مدير النظام.'

    def has_permission(self, request, view):
        if not hasattr(request.user, 'profile'):
            return False
        return request.user.profile.is_admin


class IsSalesManager(BasePermission):
    """Sales Manager or Admin."""
    message = 'ليس لديك صلاحية الوصول. مطلوب صلاحية مدير مبيعات أو أعلى.'

    def has_permission(self, request, view):
        if not hasattr(request.user, 'profile'):
            return False
        return request.user.profile.is_manager


class IsOwnerOrManager(BasePermission):
    """Object owner (assigned_to) or Manager/Admin."""
    message = 'ليس لديك صلاحية الوصول لهذا السجل.'

    def has_object_permission(self, request, view, obj):
        if not hasattr(request.user, 'profile'):
            return False
        if request.user.profile.is_manager:
            return True
        # Check if object has assigned_to field
        if hasattr(obj, 'assigned_to'):
            return obj.assigned_to == request.user
        # Check if object has created_by field
        if hasattr(obj, 'created_by'):
            return obj.created_by == request.user
        return False


def has_role(user, *role_names):
    """Helper function to check user role in views."""
    if not hasattr(user, 'profile'):
        return False
    if user.profile.is_admin:
        return True
    flat_roles = []
    for r in role_names:
        if isinstance(r, (list, tuple, set)):
            flat_roles.extend(r)
        else:
            flat_roles.append(r)
    return user.profile.role.name in flat_roles
