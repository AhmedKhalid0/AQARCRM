"""
Accounts Serializers
"""
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Role, UserProfile


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ['id', 'name', 'name_ar', 'permissions', 'is_active', 'created_at']


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email']


class UserProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    role = RoleSerializer(read_only=True)
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = UserProfile
        fields = ['id', 'user', 'role', 'phone', 'avatar', 'manager',
                  'is_active', 'full_name', 'created_at']


class UserDetailSerializer(serializers.ModelSerializer):
    """Detailed user profile for /auth/me/ endpoint."""
    user = UserSerializer(source='*', read_only=True)
    role_name = serializers.CharField(source='role.name', read_only=True)
    role_name_ar = serializers.CharField(source='role.name_ar', read_only=True)
    full_name = serializers.CharField(read_only=True)
    is_admin = serializers.BooleanField(read_only=True)
    is_manager = serializers.BooleanField(read_only=True)

    class Meta:
        model = UserProfile
        fields = ['id', 'user', 'role_name', 'role_name_ar', 'phone',
                  'avatar', 'full_name', 'is_admin', 'is_manager']
