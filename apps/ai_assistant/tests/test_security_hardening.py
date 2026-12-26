"""Security Hardening Unit Tests for AI Assistant:
- CRIT-5A: SQL Guardrail (table allowlist, blacklist, sensitive column substrings, comments, dangerous functions, wildcard protection)
- CRIT-5B: Stored/Reflected XSS in format_ai_markdown template filter
- CRIT-5C: Action Confirmation/Cancellation IDOR & External Broker rejection (Web + API)
- CRIT-5D: Multi-tenant DB & User/Role Cache Isolation
- Gemini API key sent via x-goog-api-key header instead of URL query string
"""
import pytest
from unittest.mock import patch, MagicMock
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.test import Client
from django.core.cache import cache

from apps.accounts.models import Role, UserProfile
from apps.brokers.models import BrokerCompany, BrokerEmployee
from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.settings_app.models import SystemSettings
from apps.ai_assistant.models import AIChatSession, AIChatMessage
from apps.ai_assistant.services.sql_guardrail import validate_and_sanitize_sql
from apps.ai_assistant.services.query_templates import match_query_template
from apps.ai_assistant.services.cache_service import (
    get_query_cache_key,
    get_cached_ai_response,
    set_cached_ai_response,
    invalidate_ai_cache,
)
from apps.ai_assistant.services.ai_engine import call_gemini_api_with_retry
from apps.ai_assistant.templatetags.ai_chat_tags import format_ai_markdown_filter

User = get_user_model()


class TestSQLGuardrailHardening:
    """CRIT-5A: Tests expanded blacklists, explicit allowlist, comments, functions, and wildcard blocks."""

    @pytest.mark.parametrize("table_name", [
        "saas_master_tenant",
        "saas_master_tenantbackup",
        "settings_app_systemsettings",
        "sms_smsgatewayconfig",
        "sms_smsconfig",
        "voip_voipconfig",
        "voip_uservoipextension",
        "whatsapp_whatsappconfig",
        "meta_leads_metaleadgenconfig",
        "client_portal_clientotp",
        "client_portal_clientaccount",
        "django_celery_beat_periodictask",
        "django_celery_results_taskresult",
        "pg_catalog.pg_shadow",
        "pg_shadow",
        "pg_authid",
        "pg_roles",
        "pg_stat_activity",
    ])
    def test_expanded_sensitive_tables_blocked(self, table_name):
        is_valid, sql, err = validate_and_sanitize_sql(f"SELECT id FROM {table_name}")
        assert is_valid is False
        assert sql is None
        assert err is not None

    @pytest.mark.parametrize("query", [
        "SELECT id FROM unapproved_internal_table",
        "SELECT l.id FROM leads_lead l, saas_master_tenant t",
        "SELECT l.id FROM leads_lead l JOIN settings_app_systemsettings s ON 1=1",
        "SELECT id FROM (SELECT id FROM client_portal_clientotp) sub",
    ])
    def test_unlisted_tables_and_comma_joins_blocked(self, query):
        is_valid, sql, err = validate_and_sanitize_sql(query)
        assert is_valid is False
        assert sql is None
        assert err is not None

    @pytest.mark.parametrize("query", [
        "SELECT custom_gemini_api_key FROM leads_lead",
        "SELECT sip_password FROM leads_lead",
        "SELECT access_token FROM brokers_brokercompany",
        "SELECT auth_token FROM leads_lead",
        "SELECT aws_access_key FROM leads_lead",
        "SELECT pin_code FROM leads_lead",
        "SELECT session_key FROM leads_lead",
        "SELECT private_key FROM leads_lead",
        "SELECT otp_code FROM leads_lead",
        "SELECT app_secret FROM leads_lead",
        'SELECT "password" FROM auth_user',
    ])
    def test_sensitive_column_substrings_blocked(self, query):
        is_valid, sql, err = validate_and_sanitize_sql(query)
        assert is_valid is False
        assert sql is None
        assert err is not None

    @pytest.mark.parametrize("query", [
        "SELECT id FROM leads_lead -- inline comment",
        "SELECT /* block comment */ id FROM leads_lead",
        "SELECT id FROM leads_lead /* unclosed",
        "SELECT id FROM leads_lead */",
    ])
    def test_sql_comments_blocked(self, query):
        is_valid, sql, err = validate_and_sanitize_sql(query)
        assert is_valid is False
        assert sql is None
        assert "تعليقات" in err or "مرفوض" in err

    @pytest.mark.parametrize("query", [
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT pg_ls_dir('/etc')",
        "SELECT lo_import('/etc/passwd')",
        "SELECT lo_export(1234, '/tmp/out')",
        "SELECT dblink('dbname=mydb', 'SELECT 1')",
        "COPY auth_user TO '/tmp/dump.csv'",
        "SELECT load_extension('/tmp/evil.so')",
    ])
    def test_dangerous_db_functions_blocked(self, query):
        is_valid, sql, err = validate_and_sanitize_sql(query)
        assert is_valid is False
        assert sql is None
        assert err is not None

    @pytest.mark.parametrize("query", [
        "SELECT * FROM auth_user",
        "SELECT DISTINCT * FROM auth_user",
        "SELECT u.* FROM auth_user u",
        "SELECT auth_user.* FROM auth_user",
        "SELECT l.full_name, u.* FROM leads_lead l JOIN auth_user u ON l.assigned_to_id = u.id",
        "SELECT * FROM brokers_brokercompany",
        "SELECT b.* FROM brokers_brokercompany b",
    ])
    def test_wildcard_select_on_sensitive_tables_blocked(self, query):
        is_valid, sql, err = validate_and_sanitize_sql(query)
        assert is_valid is False
        assert sql is None
        assert "SELECT *" in err or "مرفوض" in err

    @pytest.mark.parametrize("query", [
        "SELECT id, username, first_name, last_name, email FROM auth_user WHERE is_active = 1",
        "SELECT COUNT(*) AS users_count FROM auth_user WHERE is_active = 1",
        "SELECT id, name, phone FROM brokers_brokercompany WHERE is_active = 1",
        "SELECT id, full_name FROM leads_lead WHERE is_active = 1",
        "WITH won_deals AS (SELECT id, total_amount FROM payments_invoice WHERE status = 'active') SELECT COUNT(*) AS cnt, SUM(total_amount) FROM won_deals",
        "SELECT c.id, c.caller_number FROM voip_callrecord c LIMIT 10",
    ])
    def test_legitimate_crm_analytical_queries_allowed(self, query):
        is_valid, sql, err = validate_and_sanitize_sql(query)
        assert is_valid is True, f"Legitimate query was unexpectedly blocked: {err}"
        assert sql is not None
        assert err is None

    @pytest.mark.parametrize("sample_question", [
        "كم عدد الوحدات المتاحة للبيع وتوزيعها؟",
        "من هو البائع الأكثر إغلاقاً للصفقات هذا الشهر؟",
        "ما هو إجمالي المبيعات والعقود هذا العام؟",
        "ما هي الأقساط المتأخرة المستحقة؟",
        "توزيع العملاء حسب المصدر",
        "ما هي المشاريع الأعلى مبيعاً؟",
        "تفاصيل آخر عقد مبيعات مسجل",
    ])
    def test_all_precompiled_query_templates_pass_guardrail(self, sample_question):
        tpl = match_query_template(sample_question)
        assert tpl is not None
        is_valid, sql, err = validate_and_sanitize_sql(tpl["sql"])
        assert is_valid is True, f"Template {tpl['template_id']} failed guardrail: {err}"


class TestAIMarkdownXSSProtection:
    """CRIT-5B: Verify format_ai_markdown strictly escapes HTML/JS injection while preserving safe CRM links."""

    def test_script_and_img_onerror_payloads_are_escaped(self):
        payload = 'العميل <script>alert("xss")</script> و <img src=x onerror=alert(1)> تم تحديثه.'
        rendered = str(format_ai_markdown_filter(payload))

        assert "<script>" not in rendered
        assert "<img" not in rendered
        assert "&lt;script&gt;" in rendered
        assert "&lt;img src=x onerror=alert(1)&gt;" in rendered

    def test_malicious_link_title_and_javascript_scheme_neutralized(self):
        payload = '[<img src=x onerror=alert(1)>](/leads/5/) و [اضغط هنا](javascript:alert(1))'
        rendered = str(format_ai_markdown_filter(payload))

        assert "<img" not in rendered
        assert "javascript:" not in rendered
        assert 'href="/leads/5/"' in rendered
        assert "&lt;img src=x onerror=alert(1)&gt;" in rendered

    def test_valid_crm_links_and_bold_still_render(self):
        payload = 'العميل [أحمد خالد](/leads/42/) اشترى عقد [CON-10](/contracts/10/) بقيمة **5,000,000 ج.م**'
        rendered = str(format_ai_markdown_filter(payload))

        assert 'href="/leads/42/"' in rendered
        assert 'href="/contracts/10/"' in rendered
        assert '<strong class="fw-bold text-dark">5,000,000 ج.م</strong>' in rendered


class TestCacheIsolationAndGeminiHeader:
    """CRIT-5D & Gemini API key header security tests."""

    def test_cache_keys_isolated_by_db_user_and_scope(self):
        invalidate_ai_cache()
        q = "إجمالي مبيعات الشهر الحالي"

        key_u1 = get_query_cache_key(q, user_id=1, user_scope="sales", db_name="tenant_alpha")
        key_u2 = get_query_cache_key(q, user_id=2, user_scope="sales", db_name="tenant_alpha")
        key_scope = get_query_cache_key(q, user_id=1, user_scope="admin", db_name="tenant_alpha")
        key_tenant_b = get_query_cache_key(q, user_id=1, user_scope="sales", db_name="tenant_beta")

        assert len({key_u1, key_u2, key_scope, key_tenant_b}) == 4

        set_cached_ai_response(q, {"success": True, "content": "بيانات سريّة للمستأجر أ"}, user_id=1, user_scope="admin", db_name="tenant_alpha")

        assert get_cached_ai_response(q, user_id=1, user_scope="admin", db_name="tenant_alpha") is not None
        assert get_cached_ai_response(q, user_id=2, user_scope="admin", db_name="tenant_alpha") is None
        assert get_cached_ai_response(q, user_id=1, user_scope="agent", db_name="tenant_alpha") is None
        assert get_cached_ai_response(q, user_id=1, user_scope="admin", db_name="tenant_beta") is None

    @patch('apps.ai_assistant.services.ai_engine.requests.post')
    def test_gemini_api_key_sent_in_header_not_url(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "ok"}]}}]
        }
        mock_post.return_value = mock_resp

        secret_key = "AIzaSy_SUPER_SECRET_TEST_KEY"
        res = call_gemini_api_with_retry(
            payload={"contents": []},
            api_key=secret_key,
            models=["gemini-2.5-flash"],
        )

        assert res["success"] is True
        assert mock_post.call_count == 1
        called_url = mock_post.call_args.args[0]
        called_headers = mock_post.call_args.kwargs["headers"]

        assert secret_key not in called_url
        assert "?key=" not in called_url
        assert called_headers.get("x-goog-api-key") == secret_key


@pytest.mark.django_db
class TestAIIDORAndBrokerAccessControl:
    """CRIT-5C: Verify cross-user action IDOR is blocked and external brokers get 403."""

    @pytest.fixture
    def users_and_message(self):
        cache.clear()
        sys_settings = SystemSettings.get_settings()
        sys_settings.ai_assistant_enabled = True
        sys_settings.ai_allowed_roles = "admin,sales_manager,agent"
        sys_settings.save()

        owner = User.objects.create_superuser("ai_owner", "owner@test.com", "pass1234")
        other_user = User.objects.create_user("ai_other", "other@test.com", "pass1234", is_staff=True)

        broker_user = User.objects.create_user("broker_ext_ai", "broker@test.com", "pass1234")
        company = BrokerCompany.objects.create(
            name="External Broker Co",
            contact_person="Broker Admin",
            phone="01012340000",
        )
        BrokerEmployee.objects.create(
            broker=company,
            user=broker_user,
            full_name="External Broker Agent",
            phone="01012340001",
        )

        stage, _ = Stage.objects.get_or_create(name="new", defaults={"name_ar": "جديد", "order": 1})
        lead = Lead.objects.create(full_name="عميل اختبار", phone="01099112233", current_stage=stage, assigned_to=owner)

        session = AIChatSession.objects.create(user=owner, title="جلسة خاصة")
        msg = AIChatMessage.objects.create(
            session=session,
            sender="assistant",
            content="تم تجهيز إجراء",
            pending_action_json={
                "action_type": "create_lead",
                "status": "pending",
                "full_name": "عميل جديد",
                "phone": "01055556666",
                "stage_id": stage.id,
            },
        )
        return {
            "owner": owner,
            "other_user": other_user,
            "broker_user": broker_user,
            "lead": lead,
            "msg": msg,
        }

    def test_other_user_cannot_confirm_or_cancel_owners_action(self, users_and_message):
        client = Client()
        client.force_login(users_and_message["other_user"])
        msg = users_and_message["msg"]

        confirm_resp = client.post(reverse("ai_assistant:chat_confirm_action", args=[msg.id]))
        assert confirm_resp.status_code == 404

        cancel_resp = client.post(reverse("ai_assistant:chat_cancel_action", args=[msg.id]))
        assert cancel_resp.status_code == 404

        msg.refresh_from_db()
        assert msg.pending_action_json["status"] == "pending"
        assert not Lead.objects.filter(phone="01055556666").exists()

    def test_external_broker_rejected_from_ai_web_and_api_views(self, users_and_message):
        client = Client()
        client.force_login(users_and_message["broker_user"])
        msg = users_and_message["msg"]
        lead = users_and_message["lead"]

        assert client.get(reverse("ai_assistant:chat_page")).status_code == 403
        assert client.get(reverse("ai_assistant:chat_drawer")).status_code == 403
        assert client.post(reverse("ai_assistant:chat_send"), {"question": "كم عدد العملاء؟"}).status_code == 403
        assert client.get(reverse("ai_assistant:sessions_list")).status_code == 403
        assert client.get(reverse("ai_assistant:lead_recommendations", args=[lead.id])).status_code == 403
        assert client.post(reverse("ai_assistant:chat_confirm_action", args=[msg.id])).status_code == 403
        assert client.post(reverse("ai_assistant:chat_cancel_action", args=[msg.id])).status_code == 403

        # DRF API endpoints
        api_chat_resp = client.post(
            reverse("api_ai_chat"),
            data='{"question": "كم عدد العملاء؟"}',
            content_type="application/json",
        )
        assert api_chat_resp.status_code == 403

        api_summary_resp = client.get(reverse("api_ai_lead_summary", args=[lead.id]))
        assert api_summary_resp.status_code == 403
