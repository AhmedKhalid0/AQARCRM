import pytest
from apps.accounts.tests.factories import UserFactory, RoleFactory, UserProfileFactory
import django.test
import django.template.context

# Patch for pytest-django 4.13 compatibility with Django 5.1
if not hasattr(django.test.TestCase, '_pre_setup_ran_eagerly'):
    django.test.TestCase._pre_setup_ran_eagerly = False

# Patch for Python 3.14 copy() bug on Django Contexts
def patched_context_copy(self):
    duplicate = object.__new__(self.__class__)
    duplicate.__dict__.update(self.__dict__)
    duplicate.dicts = self.dicts[:]
    return duplicate

django.template.context.BaseContext.__copy__ = patched_context_copy
@pytest.fixture
def admin_role(db):
    return RoleFactory(name='admin', name_ar='مدير النظام')

@pytest.fixture
def sales_manager_role(db):
    return RoleFactory(name='sales_manager', name_ar='مدير مبيعات')

@pytest.fixture
def sales_role(db):
    return RoleFactory(name='sales_agent', name_ar='مبيعات')

@pytest.fixture
def admin_user(db, admin_role):
    user = UserFactory(username='admin')
    # Use update_or_create to handle post_save signal that creates profile automatically
    from apps.accounts.models import UserProfile
    profile, created = UserProfile.objects.update_or_create(
        user=user,
        defaults={'role': admin_role}
    )
    return user

@pytest.fixture
def sales_manager_user(db, sales_manager_role):
    user = UserFactory(username='sales_manager')
    from apps.accounts.models import UserProfile
    UserProfile.objects.update_or_create(
        user=user,
        defaults={'role': sales_manager_role}
    )
    return user

@pytest.fixture
def sales_user(db, sales_role):
    user = UserFactory(username='sales')
    from apps.accounts.models import UserProfile
    UserProfile.objects.update_or_create(
        user=user,
        defaults={'role': sales_role}
    )
    return user

@pytest.fixture
def auth_client(client, admin_user):
    """Returns a client authenticated as an admin user."""
    client.force_login(admin_user)
    return client

@pytest.fixture
def auth_sales_client(client, sales_user):
    """Returns a client authenticated as a sales user."""
    client.force_login(sales_user)
    return client

@pytest.fixture
def auth_manager_client(client, sales_manager_user):
    """Returns a client authenticated as a sales manager user."""
    client.force_login(sales_manager_user)
    return client

