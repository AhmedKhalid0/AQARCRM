import pytest
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.settings_app.models import SystemSettings, SubscriptionPlan
from apps.projects.models import Project
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage


@pytest.mark.django_db
class TestModularFeaturesAndQuotas:

    def setup_method(self):
        # 1. Ensure SystemSettings exists
        self.settings = SystemSettings.get_settings()

        # 2. Create Roles
        self.admin_role, _ = Role.objects.get_or_create(
            name='admin',
            defaults={'name_ar': 'مدير النظام', 'permissions': {'full_access': True}}
        )
        self.agent_role, _ = Role.objects.get_or_create(
            name='sales_agent',
            defaults={'name_ar': 'مسؤول مبيعات'}
        )

        # 3. Create Admin User
        self.admin_user = User.objects.create_user(
            username='admin_test',
            email='admin@test.com',
            password='password123'
        )
        self.admin_profile, _ = UserProfile.objects.get_or_create(
            user=self.admin_user,
            defaults={'role': self.admin_role}
        )

        # 4. Create Plans
        self.starter_plan = SubscriptionPlan.objects.create(
            name_ar='الباقة الأساسية',
            code='test_starter',
            price=2500,
            max_users=2,
            max_projects=1,
            max_leads_monthly=2,
            has_whatsapp=False,
            has_sms=True,
            has_voip=False,
            has_meta_leads=False,
            has_ai_assistant=False,
            has_automation=False,
            has_cheques=True,
            has_commissions=False,
        )

        self.pro_plan = SubscriptionPlan.objects.create(
            name_ar='الباقة الاحترافية',
            code='test_pro',
            price=5500,
            max_users=10,
            max_projects=10,
            max_leads_monthly=100,
            has_whatsapp=True,
            has_sms=True,
            has_voip=True,
            has_meta_leads=True,
            has_ai_assistant=True,
            has_automation=True,
            has_cheques=True,
            has_commissions=True,
        )

    def test_is_module_enabled_logic(self):
        """Test is_module_enabled method on SystemSettings with different plans."""
        self.settings.subscription_plan = self.starter_plan
        self.settings.save()

        # Starter plan has no whatsapp or ai
        assert self.settings.is_module_enabled('whatsapp') is False
        assert self.settings.is_module_enabled('ai_assistant') is False
        assert self.settings.is_module_enabled('voip') is False
        assert self.settings.is_module_enabled('sms') is True
        assert self.settings.is_module_enabled('cheques') is True

        # Pro plan has all modules enabled
        self.settings.subscription_plan = self.pro_plan
        self.settings.save()

        assert self.settings.is_module_enabled('whatsapp') is True
        assert self.settings.is_module_enabled('ai_assistant') is True
        assert self.settings.is_module_enabled('voip') is True
        assert self.settings.is_module_enabled('automation') is True

    def test_require_module_decorator_blocks_locked_features(self, client):
        """Test that accessing disabled modules returns HTTP 403 locked page."""
        self.settings.subscription_plan = self.starter_plan
        self.settings.save()

        client.login(username='admin_test', password='password123')

        # Try to access WhatsApp inbox (disabled in starter)
        response = client.get(reverse('whatsapp_inbox'))
        assert response.status_code == 403
        assert 'هذه الميزة غير مفعلة في باقتك الحالية' in response.content.decode('utf-8')

        # Try to access VoIP call list (disabled in starter)
        response_voip = client.get(reverse('voip:call_list'))
        assert response_voip.status_code == 403

        # Switch to Pro plan
        self.settings.subscription_plan = self.pro_plan
        self.settings.save()

        # Access WhatsApp inbox again (should succeed)
        response_allowed = client.get(reverse('whatsapp_inbox'))
        assert response_allowed.status_code == 200

    def test_max_projects_quota_enforcement(self, client):
        """Test that project creation is blocked when reaching max_projects limit."""
        self.settings.subscription_plan = self.starter_plan  # max_projects = 1
        self.settings.save()

        client.login(username='admin_test', password='password123')

        # Create 1 active project (reaches limit)
        Project.objects.create(name='مشروع النرجس', is_active=True)

        # Attempt to create another project
        response = client.post(reverse('project_create'), {
            'name': 'مشروع الياسمين',
            'location': 'التجمع الخامس',
        }, follow=True)

        # Should redirect back with error message and not create second project
        assert Project.objects.count() == 1
        messages = list(response.context.get('messages', []))
        assert any('لقد وصلت إلى الحد الأقصى للمشاريع' in str(m) for m in messages)

    def test_max_leads_monthly_quota_enforcement(self, client):
        """Test that lead creation is blocked when reaching max_leads_monthly limit."""
        self.settings.subscription_plan = self.starter_plan  # max_leads_monthly = 2
        self.settings.save()

        client.login(username='admin_test', password='password123')

        source, _ = LeadSource.objects.get_or_create(name='direct', defaults={'name_ar': 'مباشر'})
        stage, _ = Stage.objects.get_or_create(name='new', defaults={'name_ar': 'جديد', 'order': 1})

        # Create 2 leads this month (reaches limit)
        Lead.objects.create(full_name='عميل 1', phone='01000000001', source=source, current_stage=stage)
        Lead.objects.create(full_name='عميل 2', phone='01000000002', source=source, current_stage=stage)

        # Attempt to create 3rd lead
        response = client.post(reverse('lead_create'), {
            'full_name': 'عميل 3',
            'phone': '01000000003',
            'source': source.id,
            'current_stage': stage.id,
        }, follow=True)

        # Should redirect back with error message and not create 3rd lead
        assert Lead.objects.count() == 2
        messages = list(response.context.get('messages', []))
        assert any('لقد وصلت إلى الحد الأقصى الشهري للعملاء' in str(m) for m in messages)
