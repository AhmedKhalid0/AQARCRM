"""
Tests for My Profile (ACC-01) and Change Password (ACC-02)
Web views, forms, and REST APIs.
"""
import io
import pytest
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.accounts.models import Role, UserProfile
from apps.accounts.forms import UserProfileSelfUpdateForm, UserPasswordChangeCustomForm
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.activities.models import Activity, ActivityType


@pytest.fixture
def profile_test_data(db):
    """Fixture providing user with full profile, role, leads and activities."""
    role, _ = Role.objects.get_or_create(
        name='sales_agent',
        defaults={'name_ar': 'مسؤول مبيعات', 'is_active': True}
    )
    user = User.objects.create_user(
        username='test_agent',
        email='agent@aqarcrm.com',
        password='OldPassword123!',
        first_name='أحمد',
        last_name='خالد',
    )
    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={'role': role, 'phone': '01011112222', 'is_active': True}
    )

    # Add sample lead and activity
    stage, _ = Stage.objects.get_or_create(name='new', defaults={'name_ar': 'جديد', 'order': 1})
    source, _ = LeadSource.objects.get_or_create(name='facebook', defaults={'name_ar': 'فيسبوك'})
    lead = Lead.objects.create(
        full_name='كريم محمود',
        phone='01099991111',
        current_stage=stage,
        source=source,
        assigned_to=user,
    )
    act_type, _ = ActivityType.objects.get_or_create(name='call', defaults={'name_ar': 'اتصال هاتفي'})
    Activity.objects.create(
        lead=lead,
        activity_type=act_type,
        title='متابعة أولية مع العميل',
        assigned_to=user,
        created_by=user,
        is_completed=True,
    )

    return {'user': user, 'profile': profile, 'role': role, 'lead': lead}


@pytest.mark.django_db
class TestProfileWebView:
    """اختبارات صفحة الملف الشخصي وتغيير كلمة المرور في واجهة الويب"""

    def test_profile_view_get_authenticated(self, client, profile_test_data):
        user = profile_test_data['user']
        client.force_login(user)

        response = client.get(reverse('profile'))
        assert response.status_code == 200
        assert 'أحمد خالد' in response.content.decode('utf-8')
        assert '01011112222' in response.content.decode('utf-8')
        assert 'مسؤول مبيعات' in response.content.decode('utf-8')
        assert 'profile_form' in response.context
        assert 'password_form' in response.context
        assert response.context['assigned_leads_count'] >= 1
        assert response.context['completed_activities_count'] >= 1

    def test_profile_view_redirect_anonymous(self, client):
        response = client.get(reverse('profile'))
        assert response.status_code == 302
        assert '/login/' in response.url

    def test_profile_update_info_success(self, client, profile_test_data):
        user = profile_test_data['user']
        client.force_login(user)

        post_data = {
            'action': 'update_profile',
            'first_name': 'أحمد (معدل)',
            'last_name': 'خالد الصاوي',
            'email': 'ahmed.new@aqarcrm.com',
            'phone': '01088887777',
        }
        response = client.post(reverse('profile'), post_data)
        assert response.status_code == 302
        assert response.url == reverse('profile')

        user.refresh_from_db()
        user.profile.refresh_from_db()
        assert user.first_name == 'أحمد (معدل)'
        assert user.last_name == 'خالد الصاوي'
        assert user.email == 'ahmed.new@aqarcrm.com'
        assert user.profile.phone == '01088887777'

    def test_profile_update_avatar_upload(self, client, profile_test_data):
        user = profile_test_data['user']
        client.force_login(user)

        # Generate small in-memory image
        img = Image.new('RGB', (100, 100), color='blue')
        img_io = io.BytesIO()
        img.save(img_io, format='PNG')
        img_io.seek(0)
        avatar_file = SimpleUploadedFile("avatar.png", img_io.getvalue(), content_type="image/png")

        post_data = {
            'action': 'update_profile',
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email,
            'phone': user.profile.phone,
            'avatar': avatar_file,
        }
        response = client.post(reverse('profile'), post_data)
        assert response.status_code == 302

        user.profile.refresh_from_db()
        assert user.profile.avatar is not None
        assert 'avatar' in user.profile.avatar.name

    def test_profile_update_duplicate_email_error(self, client, profile_test_data):
        user = profile_test_data['user']
        # Create another user with specific email
        User.objects.create_user(username='other_user', email='other@aqarcrm.com', password='Password123!')

        client.force_login(user)
        post_data = {
            'action': 'update_profile',
            'first_name': 'أحمد',
            'last_name': 'خالد',
            'email': 'other@aqarcrm.com',  # Duplicate email
            'phone': '01011112222',
        }
        response = client.post(reverse('profile'), post_data)
        assert response.status_code == 200
        assert 'هذا البريد الإلكتروني مسجل بالفعل لمستخدم آخر.' in response.content.decode('utf-8')

    def test_change_password_success(self, client, profile_test_data):
        user = profile_test_data['user']
        client.force_login(user)

        post_data = {
            'action': 'change_password',
            'old_password': 'OldPassword123!',
            'new_password1': 'NewSecurePass2026!',
            'new_password2': 'NewSecurePass2026!',
        }
        response = client.post(reverse('profile'), post_data)
        assert response.status_code == 302
        assert response.url == reverse('profile')

        # Verify password changed
        user.refresh_from_db()
        assert user.check_password('NewSecurePass2026!')
        assert not user.check_password('OldPassword123!')

    def test_change_password_wrong_old_password(self, client, profile_test_data):
        user = profile_test_data['user']
        client.force_login(user)

        post_data = {
            'action': 'change_password',
            'old_password': 'WrongPassword!',
            'new_password1': 'NewSecurePass2026!',
            'new_password2': 'NewSecurePass2026!',
        }
        response = client.post(reverse('profile'), post_data)
        assert response.status_code == 200
        assert 'كلمة المرور الحالية غير صحيحة.' in response.content.decode('utf-8')

    def test_change_password_mismatch(self, client, profile_test_data):
        user = profile_test_data['user']
        client.force_login(user)

        post_data = {
            'action': 'change_password',
            'old_password': 'OldPassword123!',
            'new_password1': 'NewSecurePass2026!',
            'new_password2': 'MismatchPass999!',
        }
        response = client.post(reverse('profile'), post_data)
        assert response.status_code == 200
        assert 'كلمتا المرور غير متطابقتين.' in response.content.decode('utf-8')


@pytest.mark.django_db
class TestProfileRESTAPIs:
    """اختبارات الـ REST APIs للملف الشخصي وتغيير كلمة المرور"""

    def test_me_api_get(self, profile_test_data):
        from rest_framework.test import APIClient
        user = profile_test_data['user']
        api_client = APIClient()
        api_client.force_authenticate(user=user)

        response = api_client.get(reverse('api-me'))
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'success'
        assert data['data']['phone'] == '01011112222'
        assert data['data']['role_name'] == 'sales_agent'

    def test_me_api_patch_update(self, profile_test_data):
        from rest_framework.test import APIClient
        user = profile_test_data['user']
        api_client = APIClient()
        api_client.force_authenticate(user=user)

        payload = {
            'first_name': 'كريم',
            'last_name': 'عمر',
            'phone': '01055554444',
        }
        response = api_client.patch(reverse('api-me'), payload, format='json')
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'success'

        user.refresh_from_db()
        assert user.first_name == 'كريم'
        assert user.profile.phone == '01055554444'

    def test_change_password_api_success(self, profile_test_data):
        from rest_framework.test import APIClient
        user = profile_test_data['user']
        api_client = APIClient()
        api_client.force_authenticate(user=user)

        payload = {
            'old_password': 'OldPassword123!',
            'new_password': 'ApiNewPass987#',
            'confirm_password': 'ApiNewPass987#',
        }
        response = api_client.post(reverse('api-change-password'), payload, format='json')
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'success'

        user.refresh_from_db()
        assert user.check_password('ApiNewPass987#')

    def test_change_password_api_wrong_old(self, profile_test_data):
        from rest_framework.test import APIClient
        user = profile_test_data['user']
        api_client = APIClient()
        api_client.force_authenticate(user=user)

        payload = {
            'old_password': 'IncorrectOldPassword',
            'new_password': 'ApiNewPass987#',
            'confirm_password': 'ApiNewPass987#',
        }
        response = api_client.post(reverse('api-change-password'), payload, format='json')
        assert response.status_code == 400
        data = response.json()
        assert data['status'] == 'error'
        assert 'كلمة المرور الحالية غير صحيحة.' in data['message']
