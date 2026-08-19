"""Unit Tests for AI Executive Assistant, SQL Guardrails, Schema Provider, and Views."""
import pytest
from unittest.mock import patch, MagicMock
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.test import Client

from apps.ai_assistant.models import AIChatSession, AIChatMessage
from apps.ai_assistant.services.sql_guardrail import validate_and_sanitize_sql
from apps.ai_assistant.services.schema_provider import get_crm_database_schema_context
from apps.ai_assistant.services.ai_engine import AIAssistantEngine

User = get_user_model()


@pytest.mark.django_db
class TestSQLGuardrail:
    """Tests for SQL Guardrail & Security Validator."""

    def test_valid_select_query_passes(self):
        query = "SELECT count(*) as total FROM leads_lead WHERE status = 'won'"
        is_valid, sql, error = validate_and_sanitize_sql(query)
        assert is_valid is True
        assert "SELECT count(*) as total FROM leads_lead WHERE status = 'won'" in sql
        assert "LIMIT" in sql
        assert error is None

    def test_forbidden_keywords_are_blocked(self):
        dangerous_queries = [
            "DELETE FROM leads_lead",
            "DROP TABLE projects_unit",
            "UPDATE payments_invoice SET status = 'completed'",
            "INSERT INTO leads_lead (first_name) VALUES ('Hacker')",
            "ALTER TABLE auth_user ADD COLUMN role varchar",
            "TRUNCATE TABLE cheques_cheque",
            "PRAGMA table_info('leads_lead')",
        ]
        for dq in dangerous_queries:
            is_valid, sql, error = validate_and_sanitize_sql(dq)
            assert is_valid is False
            assert error is not None

    def test_multiple_statement_chaining_is_blocked(self):
        query = "SELECT * FROM leads_lead; DROP TABLE leads_lead;"
        is_valid, sql, error = validate_and_sanitize_sql(query)
        assert is_valid is False
        assert "أكثر من استعلام" in error or "مرفوض" in error

    def test_limit_is_appended_if_missing(self):
        query = "SELECT id, first_name FROM leads_lead"
        is_valid, sql, error = validate_and_sanitize_sql(query)
        assert is_valid is True
        assert "LIMIT 50" in sql


class TestSchemaProvider:
    """Tests for CRM Database Schema Generator."""

    def test_schema_contains_core_tables(self):
        schema = get_crm_database_schema_context()
        assert "leads_lead" in schema
        assert "projects_project" in schema
        assert "projects_unit" in schema
        assert "payments_invoice" in schema
        assert "payments_installment" in schema
        assert "cheques_cheque" in schema
        assert "commissions_commission" in schema
        assert "activities_activity" in schema
        assert "auth_user" in schema


@pytest.mark.django_db
class TestAIAssistantEngine:
    """Tests for AI Engine Processing and Fallbacks."""

    def test_missing_api_key_returns_friendly_guidance(self, monkeypatch):
        monkeypatch.setattr('apps.ai_assistant.services.ai_engine.get_gemini_api_key', lambda: None)
        engine = AIAssistantEngine(api_key=None)
        res = engine.process_user_query("كم عدد العملاء؟")
        assert res["success"] is False
        assert "GEMINI_API_KEY" in res["content"]
        assert res["is_error"] is True

    @patch('apps.ai_assistant.services.ai_engine.requests.post')
    def test_successful_query_execution_with_mocked_gemini(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '{"needs_sql": true, "sql": "SELECT count(*) as total_leads FROM leads_lead", "explanation": "استخراج عدد العملاء", "chart_type": null}'
                            }
                        ]
                    }
                }
            ]
        }
        mock_post.return_value = mock_response

        engine = AIAssistantEngine(api_key="mock_test_key")
        res = engine.process_user_query("كم عدد العملاء المسجلين؟")
        assert res["success"] is True
        assert res["sql_query"] is not None
        assert "leads_lead" in res["sql_query"]
        assert res["is_error"] is False


@pytest.mark.django_db
class TestAIAssistantViews:
    """Tests for AI Assistant Web Views and Endpoints."""

    @pytest.fixture
    def auth_client(self):
        client = Client()
        user = User.objects.create_user(
            username='admin_test',
            password='testpassword123',
            first_name='أحمد',
            last_name='خالد',
            is_staff=True
        )
        client.login(username='admin_test', password='testpassword123')
        return client, user

    def test_drawer_view_requires_login(self):
        client = Client()
        url = reverse('ai_assistant:chat_drawer')
        resp = client.get(url)
        assert resp.status_code == 302

    def test_drawer_view_authenticated(self, auth_client):
        client, user = auth_client
        url = reverse('ai_assistant:chat_drawer')
        resp = client.get(url)
        assert resp.status_code == 200
        assert "المساعد التحليلي الذكي" in resp.content.decode('utf-8')

    @patch('apps.ai_assistant.services.ai_engine.AIAssistantEngine.process_user_query')
    def test_send_message_view(self, mock_process, auth_client):
        client, user = auth_client
        mock_process.return_value = {
            "success": True,
            "content": "تم استخراج عدد العملاء: 10 عملاء",
            "sql_query": "SELECT count(*) FROM leads_lead",
            "raw_data": [{"count": 10}],
            "chart_config": None,
            "execution_time_ms": 120,
            "is_error": False,
        }

        url = reverse('ai_assistant:chat_send')
        resp = client.post(url, {'question': 'كم عدد العملاء؟'}, HTTP_HX_REQUEST='true')
        assert resp.status_code == 200
        assert "10 عملاء" in resp.content.decode('utf-8')
        assert AIChatMessage.objects.filter(session__user=user, sender='user').exists()
        assert AIChatMessage.objects.filter(session__user=user, sender='assistant').exists()

    def test_clear_chat_view(self, auth_client):
        client, user = auth_client
        session = AIChatSession.objects.create(user=user, title='Test Session')
        AIChatMessage.objects.create(session=session, sender='user', content='سؤال تجريبي')
        
        url = reverse('ai_assistant:chat_clear')
        resp = client.post(url, HTTP_HX_REQUEST='true')
        assert resp.status_code == 200
        assert session.messages.count() == 0

    def test_export_excel_view(self, auth_client):
        client, user = auth_client
        session = AIChatSession.objects.create(user=user, title='Test Session')
        msg = AIChatMessage.objects.create(
            session=session,
            sender='assistant',
            content='نتائج تجريبية',
            raw_data_json=[{'unit_number': 'U-101', 'price': 1500000}, {'unit_number': 'U-102', 'price': 2000000}]
        )
        
        url = reverse('ai_assistant:chat_export_excel', args=[msg.id])
        resp = client.get(url)
        assert resp.status_code == 200
        assert resp['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        assert f'ai_analytics_export_{msg.id}' in resp['Content-Disposition']
