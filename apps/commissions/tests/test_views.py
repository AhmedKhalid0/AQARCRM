import pytest
from decimal import Decimal
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone
from apps.accounts.models import UserProfile, Role
from apps.commissions.models import CommissionPlan, SalesTarget, DealCommission
from apps.payments.models import Invoice
from apps.leads.models import Lead
from apps.projects.models import Project, Unit, UnitType, UnitStatus


@pytest.mark.django_db
class TestCommissionViews:
    @pytest.fixture
    def setup_users(self):
        admin_role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير النظام'})
        agent_role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})

        admin_user = User.objects.create_superuser(username='admin_user', password='password')
        admin_profile, _ = UserProfile.objects.get_or_create(user=admin_user, defaults={'role': admin_role})
        admin_profile.role = admin_role
        admin_profile.save()

        agent_user = User.objects.create_user(username='agent_user', password='password')
        agent_profile, _ = UserProfile.objects.get_or_create(user=agent_user, defaults={'role': agent_role})
        agent_profile.role = agent_role
        agent_profile.save()

        return {
            'admin': admin_user,
            'agent': agent_user,
        }

    def test_commission_dashboard_access_admin(self, client, setup_users):
        admin = setup_users['admin']
        client.force_login(admin)
        response = client.get(reverse('commission_dashboard'))
        assert response.status_code == 200
        assert 'لوحة العمولات والمستهدفات البيعية' in response.content.decode('utf-8')

    def test_commission_dashboard_redirects_agent_to_my_commissions(self, client, setup_users):
        agent = setup_users['agent']
        client.force_login(agent)
        response = client.get(reverse('commission_dashboard'))
        assert response.status_code == 302
        assert response.url == reverse('my_commissions')

    def test_deal_commission_list_view(self, client, setup_users):
        admin = setup_users['admin']
        client.force_login(admin)
        response = client.get(reverse('deal_commission_list'))
        assert response.status_code == 200
        assert 'سجل عمولات العقود' in response.content.decode('utf-8')

    def test_sales_target_list_and_create(self, client, setup_users):
        admin = setup_users['admin']
        client.force_login(admin)
        
        # List
        response = client.get(reverse('sales_target_list'))
        assert response.status_code == 200

        # Create target
        now_date = timezone.now().date()
        post_data = {
            'user': setup_users['agent'].id,
            'period_type': 'monthly',
            'start_date': now_date.replace(day=1).strftime('%Y-%m-%d'),
            'end_date': now_date.strftime('%Y-%m-%d'),
            'target_amount': 5000000,
            'target_units_count': 3,
            'avg_unit_price': 1666667,
            'notes': 'Test Target',
        }
        res = client.post(reverse('sales_target_create'), data=post_data)
        assert res.status_code == 302
        target = SalesTarget.objects.filter(user=setup_users['agent']).first()
        assert target is not None
        assert target.target_units_count == 3
        assert target.target_amount == Decimal('5000000')
        assert target.avg_target_unit_price == Decimal('1666667')

    def test_sales_target_bulk_create(self, client, setup_users):
        admin = setup_users['admin']
        agent1 = setup_users['agent']
        agent2 = User.objects.create_user(username='agent2', password='password')
        client.force_login(admin)

        now_date = timezone.now().date()
        start_str = now_date.replace(day=1).strftime('%Y-%m-%d')
        end_str = now_date.strftime('%Y-%m-%d')

        bulk_data = {
            'period_type': 'monthly',
            'start_date': start_str,
            'end_date': end_str,
            'target_units_count': 2,
            'avg_unit_price': 3500000,
            'target_amount': 7000000,
            'selected_users': [agent1.id, agent2.id],
            'overwrite_existing': True,
            'notes': 'Monthly Team Target',
        }

        res = client.post(reverse('sales_target_bulk_create'), data=bulk_data)
        assert res.status_code == 302
        assert res.url == reverse('sales_target_list')

        # Verify both agents got target created
        t1 = SalesTarget.objects.get(user=agent1, start_date=start_str)
        t2 = SalesTarget.objects.get(user=agent2, start_date=start_str)

        assert t1.target_units_count == 2
        assert t1.target_amount == Decimal('7000000')
        assert t2.target_units_count == 2
        assert t2.target_amount == Decimal('7000000')

    def test_my_commissions_view(self, client, setup_users):
        agent = setup_users['agent']
        client.force_login(agent)
        response = client.get(reverse('my_commissions'))
        assert response.status_code == 200
        assert 'عمولاتي ومستهدفاتي البيعية' in response.content.decode('utf-8')

