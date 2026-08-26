"""Tests for SaaS Subscription Plans and AI Token Quota Governance."""
import pytest
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.cache import cache

from apps.settings_app.models import SystemSettings, SubscriptionPlan
from apps.ai_assistant.models import AITokenUsageLog
from apps.ai_assistant.services.quota_service import AIQuotaService


@pytest.mark.django_db
class TestSubscriptionAndQuotaModels:

    def setup_method(self):
        cache.clear()
        self.plan = SubscriptionPlan.objects.create(
            name_ar="الباقة التجريبية",
            code="test_plan",
            price=3000,
            ai_monthly_token_quota=500000,
            max_users=10,
            has_whatsapp=True
        )
        self.settings = SystemSettings.get_settings()
        self.settings.subscription_plan = self.plan
        self.settings.ai_monthly_token_quota = 500000
        self.settings.ai_tokens_used_this_month = 100000
        self.settings.ai_extra_tokens_balance = 50000
        self.settings.custom_gemini_api_key = ""
        self.settings.save()
        cache.delete('system_settings')

    def test_total_ai_token_limit(self):
        # 500,000 quota + 50,000 extra = 550,000
        assert self.settings.total_ai_token_limit == 550000

    def test_ai_tokens_remaining(self):
        # 550,000 total - 100,000 used = 450,000
        assert self.settings.ai_tokens_remaining == 450000

    def test_ai_quota_usage_percent(self):
        # 100,000 / 550,000 = 18.2%
        assert round(self.settings.ai_quota_usage_percent, 1) == 18.2

    def test_is_ai_quota_exceeded_false_when_under(self):
        assert self.settings.is_ai_quota_exceeded is False

    def test_is_ai_quota_exceeded_true_when_exceeded(self):
        self.settings.ai_tokens_used_this_month = 600000
        self.settings.save()
        assert self.settings.is_ai_quota_exceeded is True

    def test_custom_api_key_bypasses_quota(self):
        self.settings.ai_tokens_used_this_month = 600000
        self.settings.custom_gemini_api_key = "AIzaSyCustomKey123"
        self.settings.save()
        assert self.settings.is_custom_ai_key_active is True
        assert self.settings.is_ai_quota_exceeded is False
        assert self.settings.ai_quota_usage_percent == 0


@pytest.mark.django_db
class TestAIQuotaService:

    def setup_method(self):
        cache.clear()
        self.user = User.objects.create_user(username="test_agent", password="password")
        self.settings = SystemSettings.get_settings()
        self.settings.ai_assistant_enabled = True
        self.settings.ai_allowed_roles = "all"
        self.settings.ai_monthly_token_quota = 100000
        self.settings.ai_tokens_used_this_month = 0
        self.settings.ai_extra_tokens_balance = 0
        self.settings.custom_gemini_api_key = ""
        self.settings.save()
        cache.delete('system_settings')

    def test_can_execute_query_when_healthy(self):
        allowed, reason, is_custom = AIQuotaService.can_execute_query(self.user)
        assert allowed is True
        assert is_custom is False

    def test_can_execute_query_blocked_when_quota_exceeded(self):
        self.settings.ai_tokens_used_this_month = 150000
        self.settings.save()
        cache.delete('system_settings')

        allowed, reason, is_custom = AIQuotaService.can_execute_query(self.user)
        assert allowed is False
        assert "استنفدت شركتكم كوتا توكنز الذكاء الاصطناعي" in reason

    def test_can_execute_query_allowed_with_byok_even_if_exceeded(self):
        self.settings.ai_tokens_used_this_month = 150000
        self.settings.custom_gemini_api_key = "AIzaSyBYOKKey"
        self.settings.save()
        cache.delete('system_settings')

        allowed, reason, is_custom = AIQuotaService.can_execute_query(self.user)
        assert allowed is True
        assert is_custom is True

    def test_record_usage_increments_accumulator_and_creates_log(self):
        log_entry = AIQuotaService.record_usage(
            user=self.user,
            query_preview="ما هي أفضل المبيعات؟",
            prompt_tokens=400,
            completion_tokens=150,
            total_tokens=550,
            model_used="gemini-2.5-flash"
        )
        assert log_entry is not None
        assert log_entry.total_tokens == 550
        assert AITokenUsageLog.objects.filter(pk=log_entry.pk).exists()

        refreshed_settings = SystemSettings.get_settings()
        assert refreshed_settings.ai_tokens_used_this_month == 550

    def test_add_extra_tokens(self):
        new_balance = AIQuotaService.add_extra_tokens(250000)
        assert new_balance == 250000
        assert SystemSettings.get_settings().ai_extra_tokens_balance == 250000

    def test_reset_monthly_quota(self):
        self.settings.ai_tokens_used_this_month = 85000
        self.settings.save()

        success = AIQuotaService.reset_monthly_quota()
        assert success is True
        assert SystemSettings.get_settings().ai_tokens_used_this_month == 0


@pytest.mark.django_db
class TestSubscriptionViews:

    def setup_method(self):
        cache.clear()
        self.plan = SubscriptionPlan.objects.create(
            name_ar="الباقة المميزة",
            code="premium",
            price=8000,
            ai_monthly_token_quota=3000000
        )

    def test_settings_dashboard_renders_subscription_tab(self, auth_client):
        response = auth_client.get(reverse('settings_dashboard'))
        assert response.status_code == 200
        assert "باقة الاشتراك وكوتا الذكاء الاصطناعي" in response.content.decode('utf-8')
        assert "tab-subscription" in response.content.decode('utf-8')

    def test_save_subscription_settings(self, auth_client):
        data = {
            'subscription_plan': self.plan.pk,
            'subscription_status': 'active',
            'ai_monthly_token_quota': 3500000,
            'ai_extra_tokens_balance': 100000,
            'custom_gemini_api_key': '',
            'ai_assistant_enabled': True,
            'ai_daily_limit_per_user': 60,
            'ai_rate_limit_per_minute': 6,
            'ai_allowed_roles': 'admin,manager',
        }
        response = auth_client.post(reverse('settings_subscription_save'), data)
        assert response.status_code == 302

        refreshed = SystemSettings.get_settings()
        assert refreshed.subscription_plan == self.plan
        assert refreshed.ai_monthly_token_quota == 3500000
        assert refreshed.ai_extra_tokens_balance == 100000

    def test_add_extra_tokens_view(self, auth_client):
        response = auth_client.post(reverse('settings_subscription_add_tokens'), {'amount': 500000})
        assert response.status_code == 302

        assert SystemSettings.get_settings().ai_extra_tokens_balance == 500000

    def test_reset_ai_quota_view(self, auth_client):
        sys_settings = SystemSettings.get_settings()
        sys_settings.ai_tokens_used_this_month = 45000
        sys_settings.save()

        response = auth_client.post(reverse('settings_subscription_reset_quota'))
        assert response.status_code == 302

        assert SystemSettings.get_settings().ai_tokens_used_this_month == 0
