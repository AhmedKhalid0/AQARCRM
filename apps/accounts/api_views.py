"""
Accounts API Views
"""
from django.contrib.auth.models import User
from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Role, UserProfile
from .serializers import (
    RoleSerializer, UserProfileSerializer, UserDetailSerializer,
    UserSelfProfileUpdateSerializer, ChangePasswordSerializer
)
from .permissions import IsAdmin, IsInternalCRMUser
from drf_spectacular.utils import extend_schema


class RoleViewSet(viewsets.ModelViewSet):
    """API endpoint for roles."""
    queryset = Role.objects.filter(is_active=True)
    serializer_class = RoleSerializer
    permission_classes = [IsInternalCRMUser, IsAdmin]


class UserProfileViewSet(viewsets.ModelViewSet):
    """API endpoint for user profiles."""
    serializer_class = UserProfileSerializer
    permission_classes = [IsInternalCRMUser, IsAdmin]

    def get_queryset(self):
        return UserProfile.objects.select_related(
            'user', 'role', 'manager__user'
        ).filter(is_active=True)


@extend_schema(
    summary="بيانات وملف المستخدم الحالي (Current User Profile)",
    description="استرجاع أو تعديل بيانات المستخدم المسجل الدخول حالياً (الاسم، البريد، الهاتف، الصورة الشخصية).",
    responses={200: UserDetailSerializer}
)
@api_view(['GET', 'PUT', 'PATCH'])
@permission_classes([IsInternalCRMUser])
def me_view(request):
    """Get or update current user profile details."""
    user = request.user
    profile = getattr(user, 'profile', None)

    if request.method in ['PUT', 'PATCH']:
        serializer = UserSelfProfileUpdateSerializer(data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            data = serializer.validated_data
            if 'first_name' in data:
                user.first_name = data['first_name']
            if 'last_name' in data:
                user.last_name = data['last_name']
            if 'email' in data:
                email = data['email'].strip()
                if email and User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
                    return Response({'status': 'error', 'message': 'هذا البريد الإلكتروني مسجل بالفعل لمستخدم آخر.'}, status=status.HTTP_400_BAD_REQUEST)
                user.email = email
            user.save()

            if profile:
                if 'phone' in data:
                    profile.phone = data['phone']
                if 'avatar' in data:
                    profile.avatar = data['avatar']
                profile.save()

            output_serializer = UserDetailSerializer(profile)
            return Response({'status': 'success', 'message': 'تم تحديث الملف الشخصي بنجاح', 'data': output_serializer.data})
        return Response({'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    serializer = UserDetailSerializer(profile)
    return Response({'status': 'success', 'data': serializer.data})


@extend_schema(
    summary="تغيير كلمة المرور ذاتياً (Change Password API)",
    description="تغيير كلمة مرور المستخدم المسجل الدخول حالياً.",
    request=ChangePasswordSerializer,
    responses={200: dict}
)
@api_view(['POST'])
@permission_classes([IsInternalCRMUser])
def change_password_api_view(request):
    """Change current user's password securely."""
    serializer = ChangePasswordSerializer(data=request.data)
    if serializer.is_valid():
        old_password = serializer.validated_data['old_password']
        new_password = serializer.validated_data['new_password']

        if not request.user.check_password(old_password):
            return Response({'status': 'error', 'message': 'كلمة المرور الحالية غير صحيحة.'}, status=status.HTTP_400_BAD_REQUEST)

        request.user.set_password(new_password)
        request.user.save()
        return Response({'status': 'success', 'message': 'تم تغيير كلمة المرور بنجاح.'})

    return Response({'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


