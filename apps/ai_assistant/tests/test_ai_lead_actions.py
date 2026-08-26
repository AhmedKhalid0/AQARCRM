"""Tests for Phase 1 AI Actions: Quick Lead Capture & Pipeline Stage Transitions."""
import pytest
from decimal import Decimal
from django.contrib.auth.models import User
from django.test import Client

from apps.leads.models import Lead, LeadAuditLog
from apps.pipeline.models import Stage, LeadStageHistory
from apps.projects.models import Project, UnitType
from apps.ai_assistant.models import AIChatSession, AIChatMessage
from apps.ai_assistant.services.action_service import (
    detect_and_stage_ai_action,
    execute_confirmed_ai_action,
    execute_confirmed_lead_creation,
    execute_confirmed_stage_transition,
)


@pytest.fixture
def phase1_setup(db):
    admin_user = User.objects.create_superuser('admin_p1', 'admin@test.com', 'pass123', first_name='أحمد', last_name='المدير')
    agent1 = User.objects.create_user('agent_p1_1', 'a1@test.com', 'pass123', first_name='سعيد', last_name='مندوب')
    agent2 = User.objects.create_user('agent_p1_2', 'a2@test.com', 'pass123', first_name='طارق', last_name='مندوب')

    stage_new = Stage.objects.create(name='New', name_ar='جديد', order=1, is_default=True, color='#6c757d')
    stage_nego = Stage.objects.create(name='Negotiation', name_ar='تفاوض', order=4, color='#ffc107')
    stage_won = Stage.objects.create(name='Won', name_ar='تم البيع', order=5, is_won=True, color='#198754')
    stage_lost = Stage.objects.create(name='Lost', name_ar='خسارة', order=6, is_lost=True, color='#dc3545')

    project_celia = Project.objects.create(name='سيليا', location='العاصمة الإدارية', created_by=admin_user)
    unit_apt = UnitType.objects.create(name='Apartment', name_ar='شقة')

    existing_lead = Lead.objects.create(
        full_name='عمرو خالد الألفي',
        phone='01120312525',
        current_stage=stage_new,
        budget_max=Decimal('5000000'),
        assigned_to=agent1,
        created_by=admin_user
    )

    session = AIChatSession.objects.create(user=admin_user, title='جلسة اختبار المرحلة الأولى')

    return {
        'admin': admin_user,
        'agent1': agent1,
        'agent2': agent2,
        'stage_new': stage_new,
        'stage_nego': stage_nego,
        'stage_won': stage_won,
        'stage_lost': stage_lost,
        'project_celia': project_celia,
        'unit_apt': unit_apt,
        'existing_lead': existing_lead,
        'session': session
    }


@pytest.mark.django_db
class TestAILeadAndPipelineActions:

    def test_detect_lead_creation_with_project_and_budget(self, phase1_setup):
        query = "سجل عميل جديد اسمه د. حسام المهدي ورقمه 01099887766 مهتم بشقة 3 غرف في مشروع سيليا ميزانيته من 4 إلى 6 مليون"
        res = detect_and_stage_ai_action(query, user=phase1_setup['admin'])

        assert res is not None
        action = res['pending_action']
        assert action['action_type'] == 'create_lead'
        assert 'حسام المهدي' in action['full_name']
        assert action['phone'] == '01099887766'
        assert action['bedrooms'] == 3
        assert action['budget_min'] == 4000000.0
        assert action['budget_max'] == 6000000.0
        assert action['project_id'] == phase1_setup['project_celia'].id
        assert action['unit_type_id'] == phase1_setup['unit_apt'].id

    def test_deduplication_warning_on_existing_phone(self, phase1_setup):
        query = "سجل عميل جديد اسمه عمرو خالد ورقمه 01120312525"
        res = detect_and_stage_ai_action(query, user=phase1_setup['admin'])

        assert res is not None
        assert res['pending_action']['action_type'] == 'duplicate_lead_alert'
        assert res['pending_action']['lead_id'] == phase1_setup['existing_lead'].id
        assert 'مسجل بالفعل' in res['content']

    def test_execute_confirmed_lead_creation(self, phase1_setup):
        action_data = {
            "action_type": "create_lead",
            "status": "pending",
            "full_name": "د. حسام المهدي",
            "phone": "01099887766",
            "budget_min": 4000000,
            "budget_max": 6000000,
            "bedrooms": 3,
            "project_id": phase1_setup['project_celia'].id,
            "unit_type_id": phase1_setup['unit_apt'].id,
            "stage_id": phase1_setup['stage_new'].id,
            "assigned_to_id": phase1_setup['admin'].id,
            "assigned_to_name": "أحمد المدير"
        }

        msg = AIChatMessage.objects.create(
            session=phase1_setup['session'],
            sender='assistant',
            content='تم إعداد العميل',
            pending_action_json=action_data
        )

        res = execute_confirmed_ai_action(msg, phase1_setup['admin'])
        assert res['success'] is True
        lead = res['lead']
        assert lead.id is not None
        assert lead.full_name == 'د. حسام المهدي'
        assert lead.phone == '01099887766'
        assert lead.score is not None

        # Verify audit log & stage history
        assert LeadStageHistory.objects.filter(lead=lead).exists()
        assert LeadAuditLog.objects.filter(lead=lead).exists()

        msg.refresh_from_db()
        assert msg.is_action_completed is True
        assert msg.pending_action_data['lead_id'] == lead.id

    def test_detect_and_stage_stage_transition(self, phase1_setup):
        query = "انقل العميل عمرو خالد لمرحلة التفاوض"
        res = detect_and_stage_ai_action(query, user=phase1_setup['admin'])

        assert res is not None
        action = res['pending_action']
        assert action['action_type'] == 'change_stage'
        assert action['lead_id'] == phase1_setup['existing_lead'].id
        assert action['to_stage_id'] == phase1_setup['stage_nego'].id
        assert action['to_stage_name'] == 'تفاوض'

    def test_execute_confirmed_stage_transition(self, phase1_setup):
        lead = phase1_setup['existing_lead']
        action_data = {
            "action_type": "change_stage",
            "status": "pending",
            "lead_id": lead.id,
            "lead_name": lead.full_name,
            "from_stage_id": phase1_setup['stage_new'].id,
            "to_stage_id": phase1_setup['stage_nego'].id,
            "to_stage_name": "تفاوض",
            "to_stage_color": "#ffc107",
            "assigned_to_name": "سعيد مندوب"
        }

        msg = AIChatMessage.objects.create(
            session=phase1_setup['session'],
            sender='assistant',
            content='تم إعداد النقل',
            pending_action_json=action_data
        )

        res = execute_confirmed_ai_action(msg, phase1_setup['admin'])
        assert res['success'] is True

        lead.refresh_from_db()
        assert lead.current_stage == phase1_setup['stage_nego']

        # Verify LeadStageHistory entry
        history_entry = LeadStageHistory.objects.filter(lead=lead, to_stage=phase1_setup['stage_nego']).first()
        assert history_entry is not None
        assert history_entry.changed_by == phase1_setup['admin']

    def test_stage_transition_to_lost_with_reason(self, phase1_setup):
        query = "سجل خسارة العميل عمرو خالد بسبب ارتفاع الأسعار وعدم توفر شقق"
        res = detect_and_stage_ai_action(query, user=phase1_setup['admin'])

        assert res is not None
        action = res['pending_action']
        assert action['action_type'] == 'change_stage'
        assert action['to_stage_id'] == phase1_setup['stage_lost'].id
        assert 'ارتفاع الأسعار' in action['loss_reason']

    def test_agent_cannot_change_stage_of_unassigned_lead(self, phase1_setup):
        # Lead belongs to Agent 1. Agent 2 tries to change stage.
        lead = phase1_setup['existing_lead']
        action_data = {
            "action_type": "change_stage",
            "status": "pending",
            "lead_id": lead.id,
            "from_stage_id": phase1_setup['stage_new'].id,
            "to_stage_id": phase1_setup['stage_nego'].id,
        }

        msg = AIChatMessage.objects.create(
            session=phase1_setup['session'],
            sender='assistant',
            content='طلب نقل',
            pending_action_json=action_data
        )

        res = execute_confirmed_ai_action(msg, phase1_setup['agent2'])
        assert res['success'] is False
        assert 'صلاحية' in res['error']

    def test_confirm_action_http_endpoint_for_lead_creation(self, phase1_setup):
        client = Client()
        client.force_login(phase1_setup['admin'])

        action_data = {
            "action_type": "create_lead",
            "status": "pending",
            "full_name": "أحمد عبد الله سويلم",
            "phone": "01233445566",
            "stage_id": phase1_setup['stage_new'].id
        }

        msg = AIChatMessage.objects.create(
            session=phase1_setup['session'],
            sender='assistant',
            content='تم التجهيز',
            pending_action_json=action_data
        )

        response = client.post(f"/ai/chat/confirm-action/{msg.id}/")
        assert response.status_code == 200
        assert "تم تسجيل العميل بنجاح في النظام" in response.content.decode('utf-8')

        # Check DB
        assert Lead.objects.filter(phone='01233445566').exists()

    def test_detect_and_execute_lead_update_with_context_history(self, phase1_setup):
        lead = phase1_setup['existing_lead']
        lead.budget_max = 6000000
        lead.save()

        history = [
            {"sender": "user", "content": f"سجل عميل جديد اسمه {lead.full_name}"},
            {"sender": "assistant", "content": f"تم تسجيل العميل بنجاح [{lead.full_name}](/leads/{lead.id}/)"}
        ]

        query = "قم بتعديل ميزانية العميل الي 12 مليون"
        res = detect_and_stage_ai_action(query, user=phase1_setup['admin'], history=history)

        assert res is not None
        action = res['pending_action']
        assert action['action_type'] == 'update_lead'
        assert action['lead_id'] == lead.id
        assert action['budget_max'] == 12000000.0

        # Execute confirmed update
        msg = AIChatMessage.objects.create(
            session=phase1_setup['session'],
            sender='assistant',
            content='تعديل ميزانية',
            pending_action_json=action
        )

        exec_res = execute_confirmed_ai_action(msg, phase1_setup['admin'])
        assert exec_res['success'] is True

        lead.refresh_from_db()
        assert lead.budget_max == 12000000.0

