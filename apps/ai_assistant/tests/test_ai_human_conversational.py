"""Tests for AI Assistant Human-Like Conversational Capabilities & Session History."""
import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from apps.ai_assistant.models import AIChatSession, AIChatMessage
from apps.ai_assistant.services.ai_engine import AIAssistantEngine
from apps.ai_assistant.services.query_templates import match_query_template

User = get_user_model()


@pytest.mark.django_db
class TestAIConversationalAndHistory:

    @pytest.fixture(autouse=True)
    def setup_data(self, db):
        self.user = User.objects.create_superuser(
            username='admin_test',
            email='admin@aqarcrm.com',
            password='adminpassword123'
        )

    def test_query_templates_generate_crm_links(self):
        """Pre-compiled query templates should include CRM link paths."""
        template = match_query_template("ما هي الأقساط المتأخرة المستحقة؟")
        assert template is not None
        assert "invoice_id" in template["sql"]
        assert "lead_id" in template["sql"]

        mock_data = [{
            "invoice_id": 23,
            "invoice_number": "CON-00023",
            "lead_id": 12,
            "client_name": "عمرو خالد",
            "overdue_balance": 10777150,
            "due_date": "2026-08-01",
            "agent_name": "أحمد علي"
        }]
        synthesized = template["synthesizer"](mock_data)
        assert "/leads/12/" in synthesized
        assert "/contracts/23/" in synthesized

    def test_session_management_endpoints(self, client):
        """Tests full lifecycle of chat sessions."""
        client.force_login(self.user)

        # 1. Create a new session
        response = client.post(reverse('ai_assistant:session_new'))
        assert response.status_code == 200
        active_sessions = AIChatSession.objects.filter(user=self.user, is_active=True)
        assert active_sessions.count() == 1
        sess1 = active_sessions.first()

        # 2. List sessions
        response = client.get(reverse('ai_assistant:sessions_list'))
        assert response.status_code == 200
        assert sess1.title in response.content.decode('utf-8')

        # 3. Create second session
        response = client.post(reverse('ai_assistant:session_new'))
        assert response.status_code == 200
        sess2 = AIChatSession.objects.get(user=self.user, is_active=True)
        assert sess2.id != sess1.id

        # 5. Delete sess2
        response = client.post(reverse('ai_assistant:session_delete', kwargs={'session_id': sess2.id}))
        assert response.status_code == 200
        assert not AIChatSession.objects.filter(id=sess2.id).exists()

    def test_intelligent_local_summary_seller_clients(self):
        """Intelligent local summary should format seller clients nicely with links and stages."""
        engine = AIAssistantEngine(api_key="")
        mock_data = [
            {"seller_name": "فاطمة الزهراء", "full_name": "عمرو خالد", "lead_id": 758, "phone": "01120312525", "stage_name": "تم البيع"},
            {"seller_name": "فاطمة الزهراء", "full_name": "هشام النجار", "lead_id": 615, "phone": "+20157819958", "stage_name": "تفاوض"},
        ]
        summary = engine._generate_intelligent_local_summary("من هم عملاء البائعة فاطمة الزهراء؟", "SELECT...", mock_data)
        assert "فاطمة الزهراء" in summary
        assert "/leads/758/" in summary
        assert "عمرو خالد" in summary
        assert "تم البيع" in summary
