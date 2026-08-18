import pytest
from django.urls import reverse

@pytest.mark.django_db
class TestAccountsViews:
    def test_login_page_loads(self, client):
        response = client.get(reverse('login'))
        assert response.status_code == 200
        assert 'تسجيل الدخول' in response.content.decode()

    def test_login_success(self, client, admin_user):
        response = client.post(reverse('login'), {
            'username': admin_user.username,
            'password': 'password123'
        })
        # Should redirect to dashboard on success
        assert response.status_code == 302
        assert response.url == reverse('dashboard')

    def test_login_failure(self, client, admin_user):
        response = client.post(reverse('login'), {
            'username': admin_user.username,
            'password': 'wrongpassword'
        })
        assert response.status_code == 200
        assert 'اسم المستخدم أو كلمة المرور غير صحيحة' in response.content.decode()

    def test_logout(self, auth_client):
        response = auth_client.get(reverse('logout'))
        # Should redirect to login page
        assert response.status_code == 302
        assert response.url == reverse('login')

    def test_dashboard_access_sales(self, auth_sales_client):
        response = auth_sales_client.get(reverse('dashboard'))
        assert response.status_code == 200
        # Sales should not see user list or settings in sidebar, or total_sales_agents
        assert response.context['total_sales_agents'] == 0

    def test_dashboard_access_admin(self, auth_client):
        response = auth_client.get(reverse('dashboard'))
        assert response.status_code == 200
        # Admin should see total_sales_agents
        assert 'total_sales_agents' in response.context

    def test_user_list_access_admin(self, auth_client):
        response = auth_client.get(reverse('user_list'))
        assert response.status_code == 200

    def test_user_list_access_sales_denied(self, auth_sales_client):
        response = auth_sales_client.get(reverse('user_list'))
        assert response.status_code == 302
        assert response.url == reverse('dashboard')

    def test_user_create_access_admin(self, auth_client):
        response = auth_client.get(reverse('user_create'))
        assert response.status_code == 200

    def test_user_create_access_sales_denied(self, auth_sales_client):
        response = auth_sales_client.get(reverse('user_create'))
        assert response.status_code == 302
        assert response.url == reverse('dashboard')

    def test_user_update_access_admin(self, auth_client, sales_user):
        response = auth_client.get(reverse('user_update', kwargs={'pk': sales_user.profile.pk}))
        assert response.status_code == 200

    def test_user_update_access_sales_denied(self, auth_sales_client, sales_user):
        response = auth_sales_client.get(reverse('user_update', kwargs={'pk': sales_user.profile.pk}))
        assert response.status_code == 302
        assert response.url == reverse('dashboard')

    def test_dashboard_period_filters(self, auth_client):
        for period in ['today', 'week', 'month', 'year', 'all']:
            response = auth_client.get(f"{reverse('dashboard')}?period={period}")
            assert response.status_code == 200
            assert 'sales_volume' in response.context
            assert 'collection_rate' in response.context
            assert 'active_requests' in response.context
            assert 'stage_data' in response.context
