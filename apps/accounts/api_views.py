"""
Accounts API Views
"""
from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Role, UserProfile
from .serializers import RoleSerializer, UserProfileSerializer, UserDetailSerializer
from .permissions import IsAdmin


class RoleViewSet(viewsets.ModelViewSet):
    """API endpoint for roles."""
    queryset = Role.objects.filter(is_active=True)
    serializer_class = RoleSerializer
    permission_classes = [IsAdmin]


class UserProfileViewSet(viewsets.ModelViewSet):
    """API endpoint for user profiles."""
    serializer_class = UserProfileSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        return UserProfile.objects.select_related(
            'user', 'role', 'manager__user'
        ).filter(is_active=True)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me_view(request):
    """Get current user details."""
    serializer = UserDetailSerializer(request.user.profile)
    return Response({'status': 'success', 'data': serializer.data})
