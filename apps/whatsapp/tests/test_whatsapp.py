import json
import pytest
from unittest.mock import patch
from django.urls import reverse
from django.utils import timezone
from apps.accounts.tests.factories import UserFactory, RoleFactory, UserProfileFactory
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.pipeline.tests.factories import StageFactory
from apps.whatsapp.models import WhatsAppConfig, WhatsAppConversation, WhatsAppMessage


@pytest.mark.django_db
class TestWhatsAppIntegration:

    @pytest.fixture(autouse=True)
    def setup_config_and_stages(self):
        Stage.objects.get_or_create(
            name='new',
            defaults={'name_ar': 'جديد', 'order': 1, 'is_active': True}
        )
        config = WhatsAppConfig.get_solo()
        config.phone_number_id = '123456789012345'
        config.access_token = 'EAAG_TEST_TOKEN'
        config.verify_token = 'my_secret_verify_token_2026'
        config.is_active = True
        config.auto_create_lead = True
        config.auto_reply_enabled = False  # disable during mock tests unless tested
        config.save()
        return config

    def test_meta_webhook_challenge_verification(self, client):
        # 1. Valid token
        url = reverse('whatsapp_webhook')
        response = client.get(url, {
            'hub.mode': 'subscribe',
            'hub.verify_token': 'my_secret_verify_token_2026',
            'hub.challenge': 'CHALLENGE_STRING_12345'
        })
        assert response.status_code == 200
        assert response.content.decode('utf-8') == 'CHALLENGE_STRING_12345'

        # 2. Invalid token
        response_invalid = client.get(url, {
            'hub.mode': 'subscribe',
            'hub.verify_token': 'WRONG_TOKEN',
            'hub.challenge': 'CHALLENGE_STRING_12345'
        })
        assert response_invalid.status_code == 403

    def test_incoming_facebook_ad_message_creates_lead(self, client):
        webhook_payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "123456",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {
                            "display_phone_number": "01000000000",
                            "phone_number_id": "123456789012345"
                        },
                        "contacts": [{
                            "profile": {"name": "طارق الشناوي"},
                            "wa_id": "201012345678"
                        }],
                        "messages": [{
                            "from": "201012345678",
                            "id": "wamid.HBgLMjAxMDEyMzQ1Njc4FQIAEhgg",
                            "timestamp": "1771171200",
                            "type": "text",
                            "text": {"body": "أريد معرفة أسعار كمبوند اللوتس"},
                            "referral": {
                                "source_type": "ad",
                                "source_id": "ad_987654321",
                                "source_url": "https://fb.me/lotus_compound_ad",
                                "headline": "مشروع اللوتس - التجمع الخامس",
                                "body": "شقق فاخرة بمقدم 10%"
                            }
                        }]
                    },
                    "field": "messages"
                }]
            }]
        }

        response = client.post(
            reverse('whatsapp_webhook'),
            data=json.dumps(webhook_payload),
            content_type='application/json'
        )
        assert response.status_code == 200

        # Verify Lead was automatically created
        lead = Lead.objects.filter(phone='01012345678').first()
        assert lead is not None
        assert lead.full_name == 'طارق الشناوي'
        assert lead.source.name == 'إعلانات فيسبوك واتساب'
        assert 'مشروع اللوتس' in lead.notes

        # Verify Conversation was created and linked
        conv = WhatsAppConversation.objects.filter(phone='01012345678').first()
        assert conv is not None
        assert conv.lead == lead
        assert conv.ad_id == 'ad_987654321'
        assert conv.ad_title == 'مشروع اللوتس - التجمع الخامس'
        assert conv.unread_count == 1
        assert conv.is_window_open is True

        # Verify Message was recorded
        msg = WhatsAppMessage.objects.filter(conversation=conv).first()
        assert msg is not None
        assert msg.direction == 'inbound'
        assert msg.text == 'أريد معرفة أسعار كمبوند اللوتس'
        assert msg.message_id == 'wamid.HBgLMjAxMDEyMzQ1Njc4FQIAEhgg'

    def test_existing_lead_message_appends_to_conversation(self, client, sales_user):
        stage = Stage.objects.first()
        existing_lead = Lead.objects.create(
            full_name='أحمد عبد الله',
            phone='01099887766',
            current_stage=stage,
            assigned_to=sales_user
        )

        webhook_payload = {
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "123456",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "contacts": [{
                            "profile": {"name": "أحمد عبد الله"},
                            "wa_id": "201099887766"
                        }],
                        "messages": [{
                            "from": "201099887766",
                            "id": "wamid.EXISTING_MSG_123",
                            "timestamp": "1771171300",
                            "type": "text",
                            "text": {"body": "مستعد لدفع المقدم غداً"}
                        }]
                    },
                    "field": "messages"
                }]
            }]
        }

        response = client.post(
            reverse('whatsapp_webhook'),
            data=json.dumps(webhook_payload),
            content_type='application/json'
        )
        assert response.status_code == 200

        # No duplicate lead created
        assert Lead.objects.filter(phone='01099887766').count() == 1

        conv = WhatsAppConversation.objects.filter(phone='01099887766').first()
        assert conv is not None
        assert conv.lead == existing_lead
        assert conv.assigned_to == sales_user

        msg = WhatsAppMessage.objects.filter(message_id='wamid.EXISTING_MSG_123').first()
        assert msg is not None
        assert msg.text == 'مستعد لدفع المقدم غداً'

    def test_sales_agent_cannot_see_other_agents_chats(self, client, sales_user, sales_role):
        # Create second sales agent
        sales_user_2 = UserFactory(username='sales_rep_2')
        UserProfileFactory(user=sales_user_2, role=sales_role)

        stage = Stage.objects.first()
        lead1 = Lead.objects.create(full_name='عميل بائع 1', phone='01011111111', current_stage=stage, assigned_to=sales_user)
        lead2 = Lead.objects.create(full_name='عميل بائع 2', phone='01022222222', current_stage=stage, assigned_to=sales_user_2)

        conv1 = WhatsAppConversation.objects.create(lead=lead1, phone='01011111111', assigned_to=sales_user)
        conv2 = WhatsAppConversation.objects.create(lead=lead2, phone='01022222222', assigned_to=sales_user_2)

        # Login as sales_user 1
        client.force_login(sales_user)

        # 1. Inbox list must only contain conv1
        response = client.get(reverse('whatsapp_inbox'))
        assert response.status_code == 200
        convs_in_ctx = list(response.context['conversations'])
        assert conv1 in convs_in_ctx
        assert conv2 not in convs_in_ctx

        # 2. Accessing thread for conv2 must be Forbidden
        thread_response = client.get(reverse('whatsapp_thread', kwargs={'pk': conv2.pk}))
        assert thread_response.status_code == 403

        # 3. Sending message to conv2 must be Forbidden
        send_response = client.post(reverse('whatsapp_send_message', kwargs={'pk': conv2.pk}), {'text': 'مرحباً'})
        assert send_response.status_code == 403

    def test_sales_manager_can_see_all_chats_and_filter_by_agent(self, auth_manager_client, sales_user, sales_role):
        sales_user_2 = UserFactory(username='sales_rep_b')
        UserProfileFactory(user=sales_user_2, role=sales_role)

        stage = Stage.objects.first()
        lead1 = Lead.objects.create(full_name='عميل 1', phone='01033333333', current_stage=stage, assigned_to=sales_user)
        lead2 = Lead.objects.create(full_name='عميل 2', phone='01044444444', current_stage=stage, assigned_to=sales_user_2)

        conv1 = WhatsAppConversation.objects.create(lead=lead1, phone='01033333333', assigned_to=sales_user)
        conv2 = WhatsAppConversation.objects.create(lead=lead2, phone='01044444444', assigned_to=sales_user_2)

        # Manager can view all conversations
        response = auth_manager_client.get(reverse('whatsapp_inbox'))
        assert response.status_code == 200
        convs_in_ctx = list(response.context['conversations'])
        assert conv1 in convs_in_ctx
        assert conv2 in convs_in_ctx

        # Manager filters by sales_user
        response_filtered = auth_manager_client.get(reverse('whatsapp_inbox') + f'?agent={sales_user.pk}')
        assert response_filtered.status_code == 200
        filtered_convs = list(response_filtered.context['conversations'])
        assert conv1 in filtered_convs
        assert conv2 not in filtered_convs

    @patch('apps.whatsapp.services.MetaCloudApiService.send_text_message')
    def test_outbound_send_message_view(self, mock_send_text, client, sales_user):
        mock_send_text.return_value = {
            'status': 'success',
            'wamid': 'wamid.OUTBOUND_MOCK_123'
        }

        stage = Stage.objects.first()
        lead = Lead.objects.create(full_name='عميل إرسال', phone='01055555555', current_stage=stage, assigned_to=sales_user)
        conv = WhatsAppConversation.objects.create(lead=lead, phone='01055555555', assigned_to=sales_user)

        client.force_login(sales_user)
        response = client.post(
            reverse('whatsapp_send_message', kwargs={'pk': conv.pk}),
            {'text': 'أهلاً بك يا فندم، تم إرسال البروشور'},
            HTTP_HX_REQUEST='true'
        )
        assert response.status_code == 200

        # Check message saved in DB
        msg = WhatsAppMessage.objects.filter(conversation=conv, direction='outbound').first()
        assert msg is not None
        assert msg.text == 'أهلاً بك يا فندم، تم إرسال البروشور'
        assert msg.sent_by == sales_user
        assert msg.status == 'sent'
        assert msg.message_id == 'wamid.OUTBOUND_MOCK_123'

    def test_webhook_rejects_empty_verify_token_and_removed_hardcoded_fallback(self, client, monkeypatch):
        monkeypatch.delenv('WHATSAPP_WEBHOOK_VERIFY_TOKEN', raising=False)
        config = WhatsAppConfig.get_solo()
        config.verify_token = ''
        config.save()

        url = reverse('whatsapp_webhook')
        # Hardcoded legacy fallback must no longer work
        resp_legacy = client.get(url, {
            'hub.mode': 'subscribe',
            'hub.verify_token': 'aqar_crm_meta_webhook_secret_2026',
            'hub.challenge': 'CHALLENGE_REJECT'
        })
        assert resp_legacy.status_code == 403

        # Empty token must also be rejected
        resp_empty = client.get(url, {
            'hub.mode': 'subscribe',
            'hub.verify_token': '',
            'hub.challenge': 'CHALLENGE_REJECT'
        })
        assert resp_empty.status_code == 403

        # Env var fallback works when explicitly configured
        monkeypatch.setenv('WHATSAPP_WEBHOOK_VERIFY_TOKEN', 'env_verified_token_2026')
        resp_env = client.get(url, {
            'hub.mode': 'subscribe',
            'hub.verify_token': 'env_verified_token_2026',
            'hub.challenge': 'CHALLENGE_ENV_OK'
        })
        assert resp_env.status_code == 200
        assert resp_env.content.decode('utf-8') == 'CHALLENGE_ENV_OK'

    def test_webhook_post_enforces_hmac_sha256_signature_when_app_secret_set(self, client):
        import hashlib
        import hmac

        config = WhatsAppConfig.get_solo()
        config.app_secret = 'wa_meta_app_secret_xyz'
        config.save()

        payload_bytes = json.dumps({
            "object": "whatsapp_business_account",
            "entry": [{
                "id": "123456",
                "changes": [{
                    "value": {
                        "messaging_product": "whatsapp",
                        "contacts": [{"profile": {"name": "عميل موقّع"}, "wa_id": "201088776655"}],
                        "messages": [{
                            "from": "201088776655",
                            "id": "wamid.SIGNED_WA_001",
                            "timestamp": "1771171400",
                            "type": "text",
                            "text": {"body": "رسالة موثقة"}
                        }]
                    },
                    "field": "messages"
                }]
            }]
        }).encode('utf-8')

        url = reverse('whatsapp_webhook')

        # 1. Missing signature -> 403
        assert client.post(url, data=payload_bytes, content_type='application/json').status_code == 403

        # 2. Wrong signature -> 403
        assert client.post(
            url,
            data=payload_bytes,
            content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256='sha256=0000invalid'
        ).status_code == 403

        # 3. Valid signature -> 200
        valid_sig = 'sha256=' + hmac.new(
            config.app_secret.encode('utf-8'),
            payload_bytes,
            hashlib.sha256
        ).hexdigest()
        resp_ok = client.post(
            url,
            data=payload_bytes,
            content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256=valid_sig
        )
        assert resp_ok.status_code == 200
        assert WhatsAppMessage.objects.filter(message_id='wamid.SIGNED_WA_001').exists()

    def test_send_whatsapp_api_rejects_external_broker_user(self, client):
        from apps.brokers.models import BrokerCompany, BrokerEmployee

        broker_user = UserFactory(username='wa_ext_broker')
        company = BrokerCompany.objects.create(
            name='WA Broker Co',
            contact_person='Manager',
            phone='01022001100'
        )
        BrokerEmployee.objects.create(
            broker=company,
            user=broker_user,
            full_name='WA Broker Agent',
            phone='01022001101'
        )

        client.force_login(broker_user)
        resp = client.post(
            reverse('whatsapp_send_api'),
            data=json.dumps({'phone': '01012345678', 'message': 'Unauthorized'}),
            content_type='application/json'
        )
        assert resp.status_code == 403
