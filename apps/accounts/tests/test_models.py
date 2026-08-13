import pytest
from apps.accounts.models import Role, UserProfile
from django.contrib.auth.models import User

@pytest.mark.django_db
class TestAccountsModels:
    
    def test_role_creation(self):
        role = Role.objects.create(name='admin', name_ar='مدير النظام')
        assert role.name == 'admin'
        assert str(role) == 'مدير النظام'
        
    def test_user_profile_permissions(self, admin_user, sales_user):
        assert admin_user.profile.is_manager is True
        assert admin_user.profile.is_admin is True
        
        assert sales_user.profile.is_admin is False
        assert sales_user.profile.is_manager is False
        assert sales_user.profile.is_sales is True
        
        # Test full name and str
        assert admin_user.profile.full_name == admin_user.get_full_name()
        assert str(admin_user.profile) == f'{admin_user.get_full_name()} (مدير النظام)'
        
    def test_role_has_full_access(self):
        role = Role.objects.create(name='custom_admin', name_ar='مدير مخصص', permissions={'full_access': True})
        assert role.has_full_access is True
        
        role2 = Role.objects.create(name='guest', name_ar='زائر')
        assert role2.has_full_access is False
