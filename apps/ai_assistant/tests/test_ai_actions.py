"""Tests for AI Interactive Actions (Staged Activities & Reminders Confirmation)."""
import pytest
from datetime import datetime
from django.utils import timezone
from django.contrib.auth.models import User
from django.test import Client

from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.activities.models import Activity, ActivityType
from apps.ai_assistant.models import AIChatSession, AIChatMessage
from apps.ai_assistant.services.action_service import (
    parse_arabic_datetime,
    detect_and_stage_activity_action,
    execute_confirmed_activity_action,
)


@pytest.fixture
def test_setup(db):
    admin_user = User.objects.create_superuser('admin_act', 'admin@test.com', 'pass123')
    agent1 = User.objects.create_user('agent_one', 'a1@test.com', 'pass123', first_name='أحمد', last_name='مبيعات')
    agent2 = User.objects.create_user('agent_two', 'a2@test.com', 'pass123', first_name='محمود', last_name='مبيعات')
    
    stage = Stage.objects.create(name='جديد', name_ar='جديد', order=1)
    
    lead_amr = Lead.objects.create(
        full_name='عمرو خالد',
        phone='01120312525',
        current_stage=stage,
        assigned_to=agent1,
        created_by=admin_user
    )

    lead_reham = Lead.objects.create(
        full_name='ريهام شوقي حلمي',
        phone='01009876543',
        current_stage=stage,
        assigned_to=agent2,
        created_by=admin_user
    )

    act_call, _ = ActivityType.objects.get_or_create(
        name='Phone Call',
        defaults={'name_ar': 'اتصال هاتفي', 'icon': 'bi-telephone-fill', 'color': '#0d6efd'}
    )
    act_visit, _ = ActivityType.objects.get_or_create(
        name='Site Visit',
        defaults={'name_ar': 'زيارة موقع', 'icon': 'bi-geo-alt-fill', 'color': '#198754'}
    )

    session = AIChatSession.objects.create(user=admin_user, title='جلسة اختبار الإجراءات')

    return {
        'admin': admin_user,
        'agent1': agent1,
        'agent2': agent2,
        'lead_amr': lead_amr,
        'lead_reham': lead_reham,
        'act_call': act_call,
        'act_visit': act_visit,
        'session': session
    }


@pytest.mark.django_db
class TestAIInteractiveActions:

    def test_parse_arabic_datetime_tomorrow_evening(self):
        dt = parse_arabic_datetime("اريد الاتصال به غدا الساعه 8 مساءا")
        now = timezone.localtime(timezone.now())
        assert dt.hour == 20
        assert dt.minute == 0
        assert (dt.date() - now.date()).days == 1

    def test_detect_and_stage_call_action(self, test_setup):
        question = "اريد انشاء تذكير للعميل عمرو خالد للاتصال به غدا الساعه 8 مساءا"
        result = detect_and_stage_activity_action(question, user=test_setup['admin'])
        
        assert result is not None
        assert 'pending_action' in result
        action = result['pending_action']
        assert action['lead_id'] == test_setup['lead_amr'].id
        assert action['lead_name'] == 'عمرو خالد'
        assert action['status'] == 'pending'
        assert 'اتصال' in action['activity_type_name']
        assert '20:00' in action['scheduled_at']

    def test_detect_and_stage_site_visit_action(self, test_setup):
        question = "جدول لي موعد معاينة وزيارة موقع للعميل ريهام شوقي يوم الاثنين"
        result = detect_and_stage_activity_action(question, user=test_setup['admin'])
        
        assert result is not None
        action = result['pending_action']
        assert action['lead_id'] == test_setup['lead_reham'].id
        assert action['activity_type_name'] == 'زيارة موقع'

    def test_execute_confirmed_activity_action_creates_record(self, test_setup):
        action_data = {
            "action_type": "create_activity",
            "status": "pending",
            "lead_id": test_setup['lead_amr'].id,
            "lead_name": "عمرو خالد",
            "activity_type_id": test_setup['act_call'].id,
            "activity_type_name": "اتصال هاتفي",
            "title": "مكالمة متابعة مع عمرو خالد",
            "scheduled_at": "2026-08-24T20:00:00",
            "priority": "normal"
        }

        msg = AIChatMessage.objects.create(
            session=test_setup['session'],
            sender='assistant',
            content='تم إعداد النشاط',
            pending_action_json=action_data
        )

        res = execute_confirmed_activity_action(msg, test_setup['admin'])
        assert res['success'] is True
        assert res['activity'].id is not None
        assert res['activity'].lead == test_setup['lead_amr']
        assert res['activity'].created_by == test_setup['admin']

        msg.refresh_from_db()
        assert msg.is_action_completed is True
        assert msg.pending_action_data['activity_id'] == res['activity'].id

    def test_agent_cannot_confirm_action_for_unassigned_lead(self, test_setup):
        # Lead Reham belongs to Agent 2. Agent 1 tries to confirm an action on Lead Reham.
        action_data = {
            "action_type": "create_activity",
            "status": "pending",
            "lead_id": test_setup['lead_reham'].id,
            "lead_name": "ريهام شوقي",
            "activity_type_id": test_setup['act_call'].id,
            "title": "مكالمة متابعة",
            "scheduled_at": "2026-08-24T20:00:00",
            "priority": "normal"
        }

        msg = AIChatMessage.objects.create(
            session=test_setup['session'],
            sender='assistant',
            content='تم إعداد النشاط',
            pending_action_json=action_data
        )

        res = execute_confirmed_activity_action(msg, test_setup['agent1'])
        assert res['success'] is False
        assert 'صلاحية' in res['error']

    def test_confirm_action_endpoint(self, test_setup):
        client = Client()
        client.force_login(test_setup['admin'])

        action_data = {
            "action_type": "create_activity",
            "status": "pending",
            "lead_id": test_setup['lead_amr'].id,
            "lead_name": "عمرو خالد",
            "activity_type_id": test_setup['act_call'].id,
            "title": "مكالمة هاتفية",
            "scheduled_at": "2026-08-24T20:00:00",
            "priority": "normal"
        }

        msg = AIChatMessage.objects.create(
            session=test_setup['session'],
            sender='assistant',
            content='تم تجهيز البطاقة',
            pending_action_json=action_data
        )

        response = client.post(f"/ai/chat/confirm-action/{msg.id}/")
        assert response.status_code == 200
        assert "تم تأكيد وجدولة النشاط بنجاح" in response.content.decode('utf-8')

        # Check real DB record
        created_act = Activity.objects.filter(lead=test_setup['lead_amr']).first()
        assert created_act is not None

    def test_cancel_action_endpoint(self, test_setup):
        client = Client()
        client.force_login(test_setup['admin'])

        action_data = {
            "action_type": "create_activity",
            "status": "pending",
            "lead_id": test_setup['lead_amr'].id,
            "title": "مكالمة هاتفية"
        }

        msg = AIChatMessage.objects.create(
            session=test_setup['session'],
            sender='assistant',
            content='تم تجهيز البطاقة',
            pending_action_json=action_data
        )

        response = client.post(f"/ai/chat/cancel-action/{msg.id}/")
        assert response.status_code == 200
        assert "تم إلغاء هذا الإجراء المقترح" in response.content.decode('utf-8')
        
        msg.refresh_from_db()
        assert msg.is_action_cancelled is True
