import json
import pytest
from unittest.mock import patch
from django.urls import reverse
from django.utils import timezone
from apps.accounts.tests.factories import UserFactory, RoleFactory, UserProfileFactory
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.projects.models import Project, UnitType
from apps.meta_leads.models import MetaLeadGenConfig, MetaLeadFormMapping, MetaLeadGenLog


@pytest.mark.django_db
class TestMetaLeadAdsIntegration:

    @pytest.fixture(autouse=True)
    def setup_base_data(self):
        Stage.objects.get_or_create(
            name='new',
            defaults={'name_ar': 'جديد', 'order': 1, 'is_active': True}
        )
        config = MetaLeadGenConfig.get_solo()
        config.page_id = '109988776655443'
        config.page_name = 'AQAR Test Real Estate'
        config.page_access_token = 'EAAG_MOCK_ACCESS_TOKEN'
        config.verify_token = 'meta_test_verify_token_2026'
        config.is_active = True
        config.auto_distribute = True
        config.save()
        return config

    def test_webhook_challenge_verification(self, client):
        url = reverse('meta_leadgen_webhook')
        # 1. Valid token
        response = client.get(url, {
            'hub.mode': 'subscribe',
            'hub.verify_token': 'meta_test_verify_token_2026',
            'hub.challenge': 'CHALLENGE_LEADGEN_XYZ99'
        })
        assert response.status_code == 200
        assert response.content.decode('utf-8') == 'CHALLENGE_LEADGEN_XYZ99'

        # 2. Invalid token
        response_invalid = client.get(url, {
            'hub.mode': 'subscribe',
            'hub.verify_token': 'INVALID_TOKEN',
            'hub.challenge': 'CHALLENGE_LEADGEN_XYZ99'
        })
        assert response_invalid.status_code == 403

    @patch('apps.meta_leads.services.MetaGraphApiService.get_lead_data')
    def test_incoming_leadgen_webhook_creates_lead_and_auto_assigns(self, mock_get_lead, client, sales_user):
        # Create Project and Form Mapping
        project = Project.objects.create(name='كمبوند اللوتس', location='التجمع الخامس')
        unit_type = UnitType.objects.create(name='Apartment', name_ar='شقة سكنية')
        MetaLeadFormMapping.objects.create(
            form_id='form_lotus_001',
            form_name='استمارة مشروع اللوتس - المرحلة الأولى',
            project=project,
            default_unit_type=unit_type
        )

        mock_get_lead.return_value = {
            'id': 'lead_meta_778899',
            'created_time': timezone.now().isoformat(),
            'form_id': 'form_lotus_001',
            'ad_id': 'ad_112233',
            'ad_name': 'إعلان فيديو شقق اللوتس',
            'campaign_id': 'camp_5566',
            'campaign_name': 'حملة إطلاق كمبوند اللوتس',
            'field_data': [
                {'name': 'full_name', 'values': ['كريم الشريف']},
                {'name': 'phone_number', 'values': ['+201022334455']},
                {'name': 'email', 'values': ['karim.sherif@example.com']},
                {'name': 'budget', 'values': ['مقدم 500,000 ج.م']},
            ]
        }

        webhook_payload = {
            "object": "page",
            "entry": [{
                "id": "109988776655443",
                "time": 1771172000,
                "changes": [{
                    "field": "leadgen",
                    "value": {
                        "ad_id": "ad_112233",
                        "form_id": "form_lotus_001",
                        "leadgen_id": "lead_meta_778899",
                        "created_time": 1771172000,
                        "page_id": "109988776655443"
                    }
                }]
            }]
        }

        response = client.post(
            reverse('meta_leadgen_webhook'),
            data=json.dumps(webhook_payload),
            content_type='application/json'
        )
        assert response.status_code == 200
        assert response.json()['processed'] == 1

        # Check Lead was created
        lead = Lead.objects.filter(phone='01022334455').first()
        assert lead is not None
        assert lead.full_name == 'كريم الشريف'
        assert lead.email == 'karim.sherif@example.com'
        assert lead.preferred_project == project
        assert lead.preferred_unit_type == unit_type
        assert 'كمبوند اللوتس' in lead.notes
        assert 'مقدم 500,000 ج.م' in lead.notes

        # Check Log
        log_entry = MetaLeadGenLog.objects.filter(leadgen_id='lead_meta_778899').first()
        assert log_entry is not None
        assert log_entry.status == 'processed'
        assert log_entry.lead == lead
        assert log_entry.campaign_name == 'حملة إطلاق كمبوند اللوتس'

    @patch('apps.meta_leads.services.MetaGraphApiService.get_lead_data')
    def test_duplicate_phone_updates_existing_lead_without_duplication(self, mock_get_lead, client, sales_user):
        stage = Stage.objects.first()
        existing_lead = Lead.objects.create(
            full_name='عمر مصطفى',
            phone='01099881122',
            current_stage=stage,
            assigned_to=sales_user,
            notes='البيانات الأولى'
        )

        mock_get_lead.return_value = {
            'id': 'lead_meta_duplicate_999',
            'created_time': timezone.now().isoformat(),
            'form_id': 'form_general_01',
            'field_data': [
                {'name': 'full_name', 'values': ['عمر مصطفى']},
                {'name': 'phone_number', 'values': ['01099881122']},
            ]
        }

        webhook_payload = {
            "object": "page",
            "entry": [{
                "changes": [{
                    "field": "leadgen",
                    "value": {
                        "form_id": "form_general_01",
                        "leadgen_id": "lead_meta_duplicate_999",
                    }
                }]
            }]
        }

        response = client.post(
            reverse('meta_leadgen_webhook'),
            data=json.dumps(webhook_payload),
            content_type='application/json'
        )
        assert response.status_code == 200

        # No duplicate lead created
        assert Lead.objects.filter(phone='01099881122').count() == 1

        log_entry = MetaLeadGenLog.objects.filter(leadgen_id='lead_meta_duplicate_999').first()
        assert log_entry is not None
        assert log_entry.status == 'duplicate'
        assert log_entry.lead == existing_lead

    def test_settings_and_dashboard_views(self, auth_manager_client, client, sales_user):
        # Manager can view dashboard
        r_dash = auth_manager_client.get(reverse('meta_leads_dashboard'))
        assert r_dash.status_code == 200

        # Manager can view and post settings
        r_sett = auth_manager_client.get(reverse('meta_leads_settings'))
        assert r_sett.status_code == 200

        post_data = {
            'page_id': '998877665544',
            'page_name': 'New Page Name',
            'page_access_token': 'NEW_TOKEN_XYZ',
            'verify_token': 'custom_verify_token_123',
            'is_active': 'on',
            'auto_distribute': 'on',
        }
        r_save = auth_manager_client.post(reverse('meta_leads_settings'), post_data)
        assert r_save.status_code == 302
        config = MetaLeadGenConfig.get_solo()
        assert config.page_id == '998877665544'
        assert config.page_name == 'New Page Name'

        # Regular sales agent is redirected away from settings
        client.force_login(sales_user)
        r_sales_sett = client.get(reverse('meta_leads_settings'))
        assert r_sales_sett.status_code == 302

    def test_simulation_view(self, auth_manager_client):
        project = Project.objects.create(name='كمبوند النرجس')
        response = auth_manager_client.post(
            reverse('meta_leads_test_simulate'),
            {
                'full_name': 'عميل محاكاة فيسبوك',
                'phone': '01044332211',
                'form_id': 'sim_form_99',
                'project_name': 'كمبوند النرجس'
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True
        assert Lead.objects.filter(phone='01044332211').exists()

    def test_webhook_challenge_rejects_empty_verify_token(self, client):
        config = MetaLeadGenConfig.get_solo()
        config.verify_token = ''
        config.save()

        response = client.get(reverse('meta_leadgen_webhook'), {
            'hub.mode': 'subscribe',
            'hub.verify_token': '',
            'hub.challenge': 'SHOULD_FAIL'
        })
        assert response.status_code == 403

    @patch('apps.meta_leads.services.MetaGraphApiService.get_lead_data')
    def test_webhook_post_enforces_hmac_sha256_signature_when_app_secret_set(self, mock_get_lead, client):
        import hashlib
        import hmac

        config = MetaLeadGenConfig.get_solo()
        config.app_secret = 'meta_leadgen_test_secret_987'
        config.save()

        mock_get_lead.return_value = {
            'id': 'lead_signed_1001',
            'created_time': timezone.now().isoformat(),
            'form_id': 'form_signed_01',
            'field_data': [
                {'name': 'full_name', 'values': ['موقّع آمن']},
                {'name': 'phone_number', 'values': ['01077665544']},
            ]
        }

        payload_bytes = json.dumps({
            "object": "page",
            "entry": [{
                "changes": [{
                    "field": "leadgen",
                    "value": {
                        "form_id": "form_signed_01",
                        "leadgen_id": "lead_signed_1001",
                    }
                }]
            }]
        }).encode('utf-8')

        url = reverse('meta_leadgen_webhook')

        # 1. Missing signature header -> 403
        resp_missing = client.post(url, data=payload_bytes, content_type='application/json')
        assert resp_missing.status_code == 403

        # 2. Invalid signature header -> 403
        resp_invalid = client.post(
            url,
            data=payload_bytes,
            content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256='sha256=deadbeef'
        )
        assert resp_invalid.status_code == 403

        # 3. Valid HMAC-SHA256 signature -> 200
        valid_sig = 'sha256=' + hmac.new(
            config.app_secret.encode('utf-8'),
            payload_bytes,
            hashlib.sha256
        ).hexdigest()
        resp_valid = client.post(
            url,
            data=payload_bytes,
            content_type='application/json',
            HTTP_X_HUB_SIGNATURE_256=valid_sig
        )
        assert resp_valid.status_code == 200
        assert resp_valid.json()['processed'] == 1
