"""
VoIP & Call Center System - Comprehensive Test Suite.
Tests Outbound Click-to-Call, Inbound Routing, Missed Call Automation,
SLA Callback Tasks, AI Call Intelligence, and Views.
"""
import pytest
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import time, timedelta
from apps.voip.models import VoIPConfig, UserVoIPExtension, CallRecord
from apps.voip.services.voip_manager import (
    initiate_outbound_call,
    handle_inbound_call_event,
    handle_call_completion,
    create_sla_callback_task,
)
from apps.voip.services.inbound_router import (
    get_or_create_inbound_lead,
    select_agent_for_inbound_call,
)
from apps.voip.services.ai_call_analyzer import analyze_call_with_ai
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.activities.models import Activity


@pytest.fixture
def agent_user(db):
    user = User.objects.create_user(
        username='sales_agent1',
        first_name='أحمد',
        last_name='علي',
        email='agent1@example.com'
    )
    UserVoIPExtension.objects.create(
        user=user,
        extension_number='101',
        is_available_for_calls=True
    )
    return user


@pytest.fixture
def test_lead(db, agent_user):
    stage, _ = Stage.objects.get_or_create(name='New', defaults={'name_ar': 'جديد', 'order': 1})
    source, _ = LeadSource.objects.get_or_create(name='Inbound Call', defaults={'name_ar': 'اتصال هاتفي'})
    return Lead.objects.create(
        full_name='كريم الشناوي',
        phone='01012345678',
        budget_max=4500000,
        current_stage=stage,
        source=source,
        assigned_to=agent_user
    )


@pytest.mark.django_db
class TestVoIPCore:
    def test_voip_config_singleton(self):
        config1 = VoIPConfig.get_solo()
        config2 = VoIPConfig.get_solo()
        assert config1.id == config2.id
        assert config1.is_active is True

    def test_initiate_outbound_call_mock(self, agent_user, test_lead):
        res = initiate_outbound_call(agent_user, test_lead.phone, test_lead)
        assert res['status'] == 'success'
        assert res['provider'] == 'mock'
        assert 'CALL-' in res['call_id']

        call_record = CallRecord.objects.get(call_id=res['call_id'])
        assert call_record.direction == 'outbound'
        assert call_record.agent == agent_user
        assert call_record.lead == test_lead
        assert call_record.destination_number == test_lead.phone

    def test_handle_call_completion_answered(self, agent_user, test_lead):
        res = initiate_outbound_call(agent_user, test_lead.phone, test_lead)
        call_id = res['call_id']

        rec = handle_call_completion(call_id, duration_seconds=125, status='answered', notes='العميل مهتم جداً بفيلا التجمع')
        assert rec is not None
        assert rec.duration_seconds == 125
        assert rec.duration_formatted == '02:05'
        assert rec.call_status == 'answered'
        assert rec.agent_notes == 'العميل مهتم جداً بفيلا التجمع'

    def test_handle_call_completion_missed_creates_sla_task(self, agent_user, test_lead):
        call_record = CallRecord.objects.create(
            call_id='TEST-MISSED-01',
            direction='inbound',
            call_status='ringing',
            agent=agent_user,
            lead=test_lead,
            caller_number=test_lead.phone,
            destination_number='101'
        )

        rec = handle_call_completion('TEST-MISSED-01', duration_seconds=0, status='missed')
        assert rec.call_status == 'missed'

        # Verify SLA callback task was created
        activity = Activity.objects.filter(lead=test_lead, title__icontains='مكالمة فائتة').first()
        assert activity is not None
        assert activity.priority == 'urgent'
        assert activity.assigned_to == agent_user


@pytest.mark.django_db
class TestInboundRouting:
    def test_get_or_create_inbound_lead_existing(self, test_lead):
        lead, created = get_or_create_inbound_lead('01012345678')
        assert created is False
        assert lead.id == test_lead.id

    def test_get_or_create_inbound_lead_new(self):
        lead, created = get_or_create_inbound_lead('01099887766')
        assert created is True
        assert lead.phone == '01099887766'
        assert 'عميل اتصال وارد' in lead.full_name

    def test_inbound_sticky_agent_routing(self, agent_user, test_lead):
        config = VoIPConfig.get_solo()
        config.inbound_routing_strategy = 'dedicated_agent'
        config.save()

        ext = select_agent_for_inbound_call(test_lead)
        assert ext is not None
        assert ext.user == agent_user
        assert ext.extension_number == '101'

    def test_inbound_call_event_handling(self, agent_user, test_lead):
        config = VoIPConfig.get_solo()
        config.work_days = '0,1,2,3,4,5,6'
        config.working_hours_start = time(0, 0)
        config.working_hours_end = time(23, 59, 59)
        config.save()

        res = handle_inbound_call_event(test_lead.phone)
        assert res['status'] == 'success'
        assert res['lead_id'] == test_lead.id
        assert res['target_extension'] == '101'


@pytest.mark.django_db
class TestAICallIntelligence:
    def test_ai_call_analysis_fallback(self, agent_user, test_lead):
        call_record = CallRecord.objects.create(
            call_id='TEST-AI-01',
            direction='outbound',
            call_status='answered',
            agent=agent_user,
            lead=test_lead,
            caller_number='101',
            destination_number=test_lead.phone,
            duration_seconds=180,
            agent_notes='استفسار عن أسعار وتسهيلات مشروع هايد بارك 200م'
        )

        res = analyze_call_with_ai(call_record)
        assert res is not None
        assert call_record.call_summary != ''
        assert call_record.transcription_text != ''
        assert call_record.sentiment in ['positive', 'hot_buyer', 'hesitant', 'price_sensitive', 'neutral']
        assert len(call_record.key_objections) > 0


@pytest.mark.django_db
class TestVoIPViews:
    def test_voip_settings_view_as_staff(self, client, db):
        admin = User.objects.create_superuser('admin_user', 'admin@test.com', 'pass1234')
        client.force_login(admin)
        response = client.get('/voip/settings/')
        assert response.status_code == 200
        assert 'إعدادات السنترال' in response.content.decode('utf-8')

    def test_initiate_call_view(self, client, agent_user, test_lead):
        client.force_login(agent_user)
        response = client.get(f'/voip/call/initiate/?phone={test_lead.phone}&lead_id={test_lead.id}')
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'success'
        assert 'call_id' in data

    def test_hangup_call_view(self, client, agent_user, test_lead):
        client.force_login(agent_user)
        call_record = CallRecord.objects.create(
            call_id='TEST-HANGUP-VIEW',
            direction='outbound',
            call_status='answered',
            agent=agent_user,
            lead=test_lead,
            caller_number='101',
            destination_number=test_lead.phone
        )

        response = client.post('/voip/call/hangup/', {
            'call_id': 'TEST-HANGUP-VIEW',
            'duration_seconds': 45,
            'status': 'answered',
            'notes': 'تمت المكالمة بنجاح'
        })
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'success'

    def test_call_list_view(self, client, agent_user):
        client.force_login(agent_user)
        response = client.get('/voip/calls/')
        assert response.status_code == 200
        assert 'سجل المكالمات' in response.content.decode('utf-8')

    def test_missed_calls_view(self, client, agent_user):
        client.force_login(agent_user)
        response = client.get('/voip/missed/')
        assert response.status_code == 200
        assert 'المكالمات الفائتة' in response.content.decode('utf-8')


@pytest.mark.django_db
class TestVoIPSecurityHardening:
    def test_webhook_rejected_in_production_without_secret(self, client, settings, monkeypatch):
        settings.DEBUG = False
        monkeypatch.delenv('VOIP_WEBHOOK_SECRET', raising=False)
        config = VoIPConfig.get_solo()
        config.provider = 'mock'
        config.auth_token = ''
        config.ami_secret = ''
        config.save()

        resp = client.post(
            '/voip/webhook/',
            data='{"event": "completed", "call_id": "CALL-NOSEC", "duration": 10}',
            content_type='application/json'
        )
        assert resp.status_code == 403

    def test_webhook_enforces_shared_secret_header(self, client, agent_user, test_lead, monkeypatch):
        monkeypatch.setenv('VOIP_WEBHOOK_SECRET', 'super_voip_webhook_secret_42')
        call_record = CallRecord.objects.create(
            call_id='CALL-SEC-01',
            direction='outbound',
            call_status='ringing',
            agent=agent_user,
            lead=test_lead,
            caller_number='101',
            destination_number=test_lead.phone,
        )

        payload = '{"event": "completed", "call_id": "CALL-SEC-01", "duration": 65}'

        # Missing header -> 403
        assert client.post('/voip/webhook/', data=payload, content_type='application/json').status_code == 403

        # Wrong secret -> 403
        assert client.post(
            '/voip/webhook/',
            data=payload,
            content_type='application/json',
            HTTP_X_VOIP_WEBHOOK_SECRET='wrong_secret'
        ).status_code == 403

        # Valid secret -> 200
        resp_ok = client.post(
            '/voip/webhook/',
            data=payload,
            content_type='application/json',
            HTTP_X_VOIP_WEBHOOK_SECRET='super_voip_webhook_secret_42'
        )
        assert resp_ok.status_code == 200
        call_record.refresh_from_db()
        assert call_record.duration_seconds == 65
        assert call_record.call_status == 'answered'

    def test_webhook_accepts_valid_twilio_hmac_sha1_signature(self, client, agent_user, test_lead, monkeypatch):
        import base64
        import hashlib
        import hmac

        monkeypatch.delenv('VOIP_WEBHOOK_SECRET', raising=False)
        config = VoIPConfig.get_solo()
        config.provider = 'twilio'
        config.auth_token = 'twilio_test_auth_token_999'
        config.save()

        call_record = CallRecord.objects.create(
            call_id='CA_TWILIO_12345',
            direction='inbound',
            call_status='ringing',
            agent=agent_user,
            lead=test_lead,
            caller_number=test_lead.phone,
            destination_number='101',
        )

        post_data = {
            'CallDuration': '90',
            'CallSid': 'CA_TWILIO_12345',
            'CallStatus': 'completed',
        }
        full_url = 'http://testserver/voip/webhook/'
        sig_payload = full_url + ''.join(f"{k}{post_data[k]}" for k in sorted(post_data.keys()))
        valid_twilio_sig = base64.b64encode(
            hmac.new(config.auth_token.encode('utf-8'), sig_payload.encode('utf-8'), hashlib.sha1).digest()
        ).decode('utf-8')

        # Wrong signature -> 403
        assert client.post(
            '/voip/webhook/',
            data=post_data,
            HTTP_X_TWILIO_SIGNATURE='invalid_sig'
        ).status_code == 403

        # Valid Twilio signature -> 200
        resp_ok = client.post(
            '/voip/webhook/',
            data=post_data,
            HTTP_X_TWILIO_SIGNATURE=valid_twilio_sig
        )
        assert resp_ok.status_code == 200
        call_record.refresh_from_db()
        assert call_record.duration_seconds == 90

    def test_simulate_incoming_call_restricted_to_debug_or_superuser(self, client, agent_user, settings):
        settings.DEBUG = False

        # Regular agent forbidden
        client.force_login(agent_user)
        resp_agent = client.post('/voip/call/simulate-inbound/', {'caller_number': '01099887766'})
        assert resp_agent.status_code == 403

        # Superuser allowed
        admin = User.objects.create_superuser('voip_super', 'super@test.com', 'pass1234')
        client.force_login(admin)
        resp_super = client.post('/voip/call/simulate-inbound/', {'caller_number': '01099887766'})
        assert resp_super.status_code == 200

    def test_callback_completed_and_ai_analysis_require_post(self, client, agent_user, test_lead):
        call_record = CallRecord.objects.create(
            call_id='CALL-POST-ONLY',
            direction='inbound',
            call_status='missed',
            agent=agent_user,
            lead=test_lead,
            caller_number=test_lead.phone,
            destination_number='101',
        )

        client.force_login(agent_user)

        # GET must be rejected with 405
        assert client.get(f'/voip/call/{call_record.call_id}/callback-done/').status_code == 405
        assert client.get(f'/voip/call/{call_record.call_id}/ai-analyze/').status_code == 405

        # POST succeeds
        resp_cb = client.post(f'/voip/call/{call_record.call_id}/callback-done/')
        assert resp_cb.status_code == 302
        call_record.refresh_from_db()
        assert call_record.is_callback_completed is True

        resp_ai = client.post(f'/voip/call/{call_record.call_id}/ai-analyze/')
        assert resp_ai.status_code == 302

    def test_save_extension_generates_random_sip_password_when_empty(self, client, db):
        admin = User.objects.create_superuser('voip_admin_sip', 'sip@test.com', 'pass1234')
        agent = User.objects.create_user('voip_agent_sip', 'asip@test.com', 'pass1234')
        client.force_login(admin)

        resp = client.post('/voip/settings/', {
            'action': 'save_extension',
            'user_id': agent.id,
            'extension_number': '505',
            'sip_password': '',
        })
        assert resp.status_code == 302

        ext = UserVoIPExtension.objects.get(user=agent)
        assert ext.sip_password != '123456'
        assert len(ext.sip_password) >= 12

    def test_external_broker_rejected_from_voip_views(self, client, test_lead):
        from apps.brokers.models import BrokerCompany, BrokerEmployee

        broker_user = User.objects.create_user('voip_ext_broker', 'vb@test.com', 'pass1234')
        company = BrokerCompany.objects.create(
            name='VoIP Broker Co',
            contact_person='Manager',
            phone='01033445566'
        )
        BrokerEmployee.objects.create(
            broker=company,
            user=broker_user,
            full_name='VoIP Broker Agent',
            phone='01033445567'
        )

        client.force_login(broker_user)
        assert client.get('/voip/calls/').status_code == 403
        assert client.get('/voip/missed/').status_code == 403
        assert client.get('/voip/settings/').status_code == 403
        assert client.get(f'/voip/call/initiate/?phone={test_lead.phone}').status_code == 403
        assert client.post('/voip/call/simulate-inbound/', {'caller_number': '01099887766'}).status_code == 403
