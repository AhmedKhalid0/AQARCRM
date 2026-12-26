import pytest
from decimal import Decimal
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import Role, UserProfile
from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.activities.models import Activity
from apps.sms.models import SMSGatewayConfig, SMSTemplate, SMSMessageLog, SMSCampaign
from apps.sms.services import (
    PhoneNormalizer,
    SMSCharacterCounter,
    SMSTemplateRenderer,
    SMSGatewayFactory,
    MockSimulatorSMSProvider,
    SMSService,
)


@pytest.mark.django_db
class TestSMSGatewayModule:

    @pytest.fixture(autouse=True)
    def setup_data(self):
        self.role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير'})
        self.user = User.objects.create_user(username='sms_admin', password='password123')
        self.profile = UserProfile.objects.create(user=self.user, role=self.role)

        self.stage, _ = Stage.objects.get_or_create(name='new', defaults={'name_ar': 'جديد', 'order': 1})

        self.config = SMSGatewayConfig.get_solo()
        self.config.provider = 'mock'
        self.config.sender_id = 'AQAR-TEST'
        self.config.is_active = True
        self.config.test_recipient = '01011223344'
        self.config.save()

        self.lead1 = Lead.objects.create(
            full_name='أحمد إبراهيم',
            phone='01012345678',
            current_stage=self.stage,
            assigned_to=self.user
        )
        self.lead2 = Lead.objects.create(
            full_name='محمود عبد الله',
            phone='01122334455',
            current_stage=self.stage,
            assigned_to=self.user
        )
        self.lead3 = Lead.objects.create(
            full_name='منى الشريف',
            phone='01234567890',
            current_stage=self.stage,
            assigned_to=self.user
        )

        self.template = SMSTemplate.objects.create(
            title='تذكير عام',
            category='general',
            message_body='عزيزنا {full_name}، نود تذكيركم بموعدكم مع {assigned_agent} من شركة {company_name}.',
            is_active=True,
            created_by=self.user
        )

    def test_phone_normalizer(self):
        """اختبار معالجة وتوحيد أرقام الهواتف"""
        assert PhoneNormalizer.normalize('01012345678') == '+201012345678'
        assert PhoneNormalizer.normalize('201122334455') == '+201122334455'
        assert PhoneNormalizer.normalize('+201234567890') == '+201234567890'
        assert PhoneNormalizer.normalize('015 123 4567') == '+20151234567'
        assert PhoneNormalizer.normalize('+971501234567') == '+971501234567'

    def test_sms_character_counter(self):
        """اختبار عد الحروف وتحديد أجزاء الرسالة والترميز"""
        # English single part
        eng_short = SMSCharacterCounter.analyze("Hello from AQAR CRM!")
        assert eng_short['is_arabic'] is False
        assert eng_short['parts_count'] == 1

        # Arabic single part (<= 70)
        ar_short = SMSCharacterCounter.analyze("مرحباً بك في نظام عقار لإدارة العقارات")
        assert ar_short['is_arabic'] is True
        assert ar_short['parts_count'] == 1

        # Arabic multi-part (> 70)
        ar_long = SMSCharacterCounter.analyze("مرحباً بك في نظام عقار لإدارة العقارات والمشاريع الاستثمارية. يرجى التواصل معنا للاستفسار عن تفاصيل الوحدات المتاحة وطرق السداد.")
        assert ar_long['is_arabic'] is True
        assert ar_long['parts_count'] > 1

    def test_template_renderer(self):
        """اختبار تعويض المتغيرات في نص القالب"""
        context = {
            'full_name': 'عمر خالد',
            'assigned_agent': 'كريم علي',
            'company_name': 'شركة الأهرام'
        }
        rendered = SMSTemplateRenderer.render(self.template.message_body, context)
        assert 'عمر خالد' in rendered
        assert 'كريم علي' in rendered
        assert 'شركة الأهرام' in rendered

    def test_mock_and_gateway_factory(self):
        """اختبار مصنع المزودات وتحديد المزود النشط"""
        provider = SMSGatewayFactory.get_provider()
        assert isinstance(provider, MockSimulatorSMSProvider)

        success, msg_id, err = provider.send_sms('+201012345678', 'Test message', 'AQAR')
        assert success is True
        assert msg_id.startswith('SIM-')
        assert err == ""

    def test_single_sms_send_and_activity_logging(self):
        """اختبار إرسال رسالة فردية وتوثيقها في سجل الرسائل وسجل الأنشطة للعميل"""
        success, log = SMSService.send_single_sms(
            phone=self.lead1.phone,
            message_text='مرحبا بك في عقار',
            lead=self.lead1,
            user=self.user
        )

        assert success is True
        assert log.status == 'sent'
        assert log.lead == self.lead1
        assert log.recipient_phone == '+201012345678'

        # Check Activity logged on Lead
        activity = Activity.objects.filter(lead=self.lead1, activity_type__name='sms').first()
        assert activity is not None
        assert 'مرحبا بك في عقار' in activity.description

    def test_bulk_sms_send_and_campaign(self):
        """اختبار إرسال رسائل جماعية للعملاء المحددين وتخصيص الاسم لكل عميل"""
        lead_ids = [self.lead1.pk, self.lead2.pk, self.lead3.pk]
        result = SMSService.send_bulk_sms(
            lead_ids=lead_ids,
            message_body='عزيزنا {full_name}، نتشرف بدعوتكم لحضور افتتاح المرحلة الجديدة.',
            user=self.user,
            campaign_title='حملة الافتتاح'
        )

        assert result['total'] == 3
        assert result['sent'] == 3
        assert result['failed'] == 0

        campaign = result['campaign']
        assert campaign.total_recipients == 3
        assert campaign.sent_count == 3
        assert campaign.success_rate == 100

        # Check message personalized
        logs = SMSMessageLog.objects.filter(campaign=campaign)
        assert logs.count() == 3

        log_lead1 = logs.filter(lead=self.lead1).first()
        assert 'أحمد إبراهيم' in log_lead1.message_body

        log_lead2 = logs.filter(lead=self.lead2).first()
        assert 'محمود عبد الله' in log_lead2.message_body

    def test_bulk_sms_ajax_endpoint(self, client):
        """اختبار Endpoint إرسال الرسائل الجماعية المباشر من صفحة العملاء"""
        client.force_login(self.user)
        url = reverse('sms_bulk_send_leads_ajax')

        payload = {
            'lead_ids': [self.lead1.pk, self.lead2.pk],
            'message_body': 'مرحبا {full_name} من خلال التحديد المباشر',
            'campaign_title': 'حملة العملاء المحددين'
        }

        resp = client.post(url, payload, content_type='application/json')
        assert resp.status_code == 200
        data = resp.json()
        assert data['ok'] is True
        assert data['total'] == 2
        assert data['sent'] == 2

    def test_test_connection_ajax_endpoint(self, client):
        """اختبار رسالة التجربة من نافذة اختبار البوابة"""
        client.force_login(self.user)
        url = reverse('sms_test_connection_ajax')

        resp = client.post(url, {'test_phone': '01011223344'})
        assert resp.status_code == 200
        data = resp.json()
        assert data['ok'] is True
        assert 'تم إرسال الرسالة التجريبية بنجاح' in data['msg']

    def test_sms_views_status_200(self, client):
        """اختبار فتح كافة واجهات مديول الرسائل"""
        client.force_login(self.user)

        # Dashboard View
        resp = client.get(reverse('sms_dashboard'))
        assert resp.status_code == 200
        assert 'بوابة الرسائل النصية القصيرة' in resp.content.decode('utf-8')

        # Send View
        resp = client.get(reverse('sms_send'))
        assert resp.status_code == 200
        assert 'إرسال رسائل SMS' in resp.content.decode('utf-8')

        # Logs View
        resp = client.get(reverse('sms_logs'))
        assert resp.status_code == 200
        assert 'سجل الرسائل النصية' in resp.content.decode('utf-8')

        # Templates List View
        resp = client.get(reverse('sms_templates_list'))
        assert resp.status_code == 200
        assert 'قوالب رسائل SMS' in resp.content.decode('utf-8')

        # Settings View
        resp = client.get(reverse('sms_settings'))
        assert resp.status_code == 200
        assert 'إعدادات بوابات الرسائل' in resp.content.decode('utf-8')

    def test_egyptian_providers_adapters(self, monkeypatch):
        """اختبار تكامل محولات أشهر 5 مزودي خدمة في مصر"""
        from unittest.mock import MagicMock
        import urllib.request
        from apps.sms.services import (
            VictoryLinkSMSProvider,
            SMSMisrProvider,
            VodafoneEgyptSMSProvider,
            OrangeEgyptSMSProvider,
            CequensSMSProvider,
        )

        mock_response = MagicMock()
        mock_response.read.return_value = b'{"status":"success","code":1901,"message":"Accepted"}'
        mock_response.__enter__.return_value = mock_response
        monkeypatch.setattr(urllib.request, 'urlopen', lambda *args, **kwargs: mock_response)

        # 1. VictoryLink
        self.config.provider = 'victorylink'
        self.config.account_sid = 'vl_user'
        self.config.auth_token = 'vl_pass'
        self.config.sender_id = 'AQAR'
        self.config.save()
        vl_provider = VictoryLinkSMSProvider(self.config)
        ok, msg_id, err = vl_provider.send_sms('+201012345678', 'رسالة فيكتوري لينك')
        assert ok is True
        assert msg_id.startswith('VL-')

        # 2. SMS Misr
        self.config.provider = 'smsmisr'
        self.config.save()
        misr_provider = SMSMisrProvider(self.config)
        ok, msg_id, err = misr_provider.send_sms('+201012345678', 'رسالة إس إم إس مصر')
        assert ok is True
        assert msg_id.startswith('MISR-')

        # 3. Vodafone Egypt
        self.config.provider = 'vodafone'
        self.config.api_key = 'vf_token_123'
        self.config.save()
        vf_provider = VodafoneEgyptSMSProvider(self.config)
        ok, msg_id, err = vf_provider.send_sms('+201012345678', 'رسالة فودافون مصر')
        assert ok is True
        assert msg_id.startswith('VF-')

        # 4. Orange Egypt
        self.config.provider = 'orange'
        self.config.save()
        org_provider = OrangeEgyptSMSProvider(self.config)
        ok, msg_id, err = org_provider.send_sms('+201012345678', 'رسالة أورانج مصر')
        assert ok is True
        assert msg_id.startswith('ORG-')

        # 5. CEQUENS Egypt
        self.config.provider = 'cequens'
        self.config.api_key = 'ceq_api_key_456'
        self.config.save()
        ceq_provider = CequensSMSProvider(self.config)
        ok, msg_id, err = ceq_provider.send_sms('+201012345678', 'رسالة سيكوينز مصر')
        assert ok is True
        assert msg_id.startswith('CEQ-')

    def test_send_single_lead_sms_ajax(self, client):
        """اختبار إرسال رسالة SMS فردية لعميل عبر AJAX وتوثيق النشاط تلقائياً"""
        client.force_login(self.user)
        url = reverse('sms_send_single_lead_ajax', kwargs={'lead_id': self.lead1.pk})

        payload = {
            'message_body': 'مرحباً بك {full_name} في عقار CRM.'
        }
        resp = client.post(
            url,
            data=payload,
            content_type='application/json'
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data['ok'] is True
        assert 'تم إرسال رسالة الـ SMS بنجاح' in data['message']
        assert 'أحمد إبراهيم' in data['log']['message_body']

        # Verify SMSMessageLog was created
        log = SMSMessageLog.objects.filter(lead=self.lead1).first()
        assert log is not None
        assert 'أحمد إبراهيم' in log.message_body
        assert log.status == 'sent'

        # Verify Activity was logged on Lead timeline
        activity = Activity.objects.filter(lead=self.lead1, activity_type__name='sms').first()
        assert activity is not None
        assert 'أحمد إبراهيم' in activity.description

    def test_send_single_lead_sms_validation(self, client):
        """اختبار التحقق من صحة البيانات عند إرسال SMS للعميل"""
        client.force_login(self.user)
        url = reverse('sms_send_single_lead_ajax', kwargs={'lead_id': self.lead1.pk})

        # 1. Empty message text
        resp_empty = client.post(
            url,
            data={'message_body': '   '},
            content_type='application/json'
        )
        assert resp_empty.status_code == 400
        assert resp_empty.json()['ok'] is False

        # 2. Lead without phone
        lead_no_phone = Lead.objects.create(
            full_name='عميل بدون هاتف',
            phone='',
            current_stage=self.stage
        )
        url_no_phone = reverse('sms_send_single_lead_ajax', kwargs={'lead_id': lead_no_phone.pk})
        resp_no_phone = client.post(
            url_no_phone,
            data={'message_body': 'رسالة تجريبية'},
            content_type='application/json'
        )
        assert resp_no_phone.status_code == 400
        assert 'لا يمتلك رقم هاتف' in resp_no_phone.json()['error']

        # 3. Method not allowed
        resp_get = client.get(url)
        assert resp_get.status_code == 405

    def test_send_installment_sms_ajax(self, client):
        """اختبار إرسال تذكير وتأكيد سداد قسط عبر AJAX في صفحة العقد"""
        from apps.projects.models import Project, Unit, UnitType, UnitStatus
        from apps.payments.models import Invoice, Installment

        unit_type, _ = UnitType.objects.get_or_create(name='apartment', defaults={'name_ar': 'شقة'})
        status_avail, _ = UnitStatus.objects.get_or_create(name='available', defaults={'name_ar': 'متاح'})
        project = Project.objects.create(name='كمبوند زهرة العاصمة')
        unit = Unit.objects.create(project=project, unit_type=unit_type, status=status_avail, unit_number='U-504', area=150, price=Decimal('2500000'))
        invoice = Invoice.objects.create(
            invoice_number='INV-2026-991',
            lead=self.lead1,
            unit=unit,
            unit_price=Decimal('2500000'),
            total_amount=Decimal('2500000'),
            paid_amount=Decimal('500000'),
            status='active'
        )
        installment = Installment.objects.create(
            invoice=invoice,
            installment_number=1,
            label='قسط الربع الأول',
            amount=Decimal('200000'),
            paid_amount=Decimal('0'),
            due_date='2026-09-01',
            status='pending'
        )

        client.force_login(self.user)
        url = reverse('sms_send_installment_ajax', kwargs={'installment_id': installment.pk})

        # 1. Send installment reminder
        resp = client.post(
            url,
            data={'message_body': 'عزيزنا {full_name}، نذكركم بموعد قسط {installment_title} بقيمة {remaining_amount} ج.م'},
            content_type='application/json'
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data['ok'] is True
        assert 'أحمد إبراهيم' in data['rendered_message']
        assert 'قسط الربع الأول' in data['rendered_message']

        # Verify log & activity
        log = SMSMessageLog.objects.filter(lead=self.lead1, recipient_phone='+201012345678').first()
        assert log is not None
        assert 'قسط الربع الأول' in log.message_body

        activity = Activity.objects.filter(lead=self.lead1, title__icontains='قسط الربع الأول').first()
        assert activity is not None

    def test_send_contract_sms_ajax(self, client):
        """اختبار إرسال رابط وتفاصيل كشف حساب العقد عبر AJAX"""
        from apps.projects.models import Project, Unit, UnitType, UnitStatus
        from apps.payments.models import Invoice

        unit_type, _ = UnitType.objects.get_or_create(name='apartment', defaults={'name_ar': 'شقة'})
        status_avail, _ = UnitStatus.objects.get_or_create(name='available', defaults={'name_ar': 'متاح'})
        project = Project.objects.create(name='كمبوند اللوتس')
        unit = Unit.objects.create(project=project, unit_type=unit_type, status=status_avail, unit_number='L-101', area=120, price=Decimal('1800000'))
        invoice = Invoice.objects.create(
            invoice_number='INV-2026-777',
            lead=self.lead1,
            unit=unit,
            unit_price=Decimal('1800000'),
            total_amount=Decimal('1800000'),
            paid_amount=Decimal('300000'),
            status='active'
        )

        client.force_login(self.user)
        url = reverse('sms_send_contract_ajax', kwargs={'invoice_id': invoice.pk})

        resp = client.post(
            url,
            data={'message_body': 'عزيزنا {full_name}، كشف حساب عقدكم {invoice_number} بمشروع {project_name}: {public_url}'},
            content_type='application/json'
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data['ok'] is True
        assert 'INV-2026-777' in data['rendered_message']
        assert 'كمبوند اللوتس' in data['rendered_message']
        assert '/contracts/public/' in data['rendered_message']

    def test_invoice_detail_view_contains_sms_elements(self, client):
        """اختبار وجود أزرار ومودال الـ SMS في صفحة تفاصيل العقد"""
        from apps.projects.models import Project, Unit, UnitType, UnitStatus
        from apps.payments.models import Invoice, Installment

        unit_type, _ = UnitType.objects.get_or_create(name='apartment', defaults={'name_ar': 'شقة'})
        status_avail, _ = UnitStatus.objects.get_or_create(name='available', defaults={'name_ar': 'متاح'})
        project = Project.objects.create(name='كمبوند النرجس')
        unit = Unit.objects.create(project=project, unit_type=unit_type, status=status_avail, unit_number='N-202', area=110, price=Decimal('1200000'))
        invoice = Invoice.objects.create(
            invoice_number='INV-2026-888',
            lead=self.lead1,
            unit=unit,
            unit_price=Decimal('1200000'),
            total_amount=Decimal('1200000'),
            paid_amount=Decimal('0'),
            status='active'
        )
        Installment.objects.create(
            invoice=invoice,
            installment_number=1,
            label='دفعة حجز',
            amount=Decimal('120000'),
            paid_amount=Decimal('0'),
            due_date='2026-10-01',
            status='pending'
        )

        client.force_login(self.user)
        url = reverse('invoice_detail', kwargs={'pk': invoice.pk})
        resp = client.get(url)

        assert resp.status_code == 200
        content = resp.content.decode('utf-8')
        assert 'openContractSMSModal' in content
        assert 'openInstallmentSMSModal' in content
        assert 'id="smsModal"' in content
        assert 'إرسال SMS' in content

    @pytest.mark.parametrize("malicious_url", [
        "file:///etc/passwd",
        "file:///C:/Windows/win.ini",
        "ftp://example.com/resource",
        "http://127.0.0.1:6379/",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/internal",
        "http://192.168.1.10/admin",
        "http://172.16.0.5/secret",
        "http://[::1]:8000/",
        "http://0.0.0.0/",
        "http://localhost:8000/api",
        "http://[::ffff:127.0.0.1]/",
    ])
    def test_generic_http_provider_blocks_ssrf_and_file_urls(self, malicious_url, monkeypatch):
        """التحقق من حظر هجمات SSRF وقراءة الملفات عبر file:// أو عناوين داخلية"""
        import urllib.request
        from apps.sms.services import GenericHTTPSMSProvider, _validate_external_http_url

        def _should_not_be_called(*args, **kwargs):
            raise AssertionError(f"urlopen MUST NOT be called for blocked URL: {malicious_url}")

        monkeypatch.setattr(urllib.request, 'urlopen', _should_not_be_called)

        with pytest.raises(ValueError):
            _validate_external_http_url(malicious_url)

        self.config.provider = 'generic_http'
        self.config.custom_api_url = malicious_url
        self.config.save()

        provider = GenericHTTPSMSProvider(self.config)
        ok, msg_id, err = provider.send_sms('+201012345678', 'SSRF probe')
        assert ok is False
        assert msg_id == ""
        assert err != ""

    def test_generic_http_provider_blocks_dns_rebinding_to_private_ip(self, monkeypatch):
        """التحقق من حظر النطاقات التي تحل إلى عنوان IP داخلي أو ميتاداتا سحابية"""
        import socket
        import urllib.request
        from apps.sms.services import GenericHTTPSMSProvider

        monkeypatch.setattr(
            socket,
            'getaddrinfo',
            lambda host, port, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('169.254.169.254', 80))]
        )
        monkeypatch.setattr(
            urllib.request,
            'urlopen',
            lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("urlopen must not run"))
        )

        self.config.provider = 'generic_http'
        self.config.custom_api_url = 'https://metadata-alias.attacker.test/send'
        self.config.save()

        provider = GenericHTTPSMSProvider(self.config)
        ok, msg_id, err = provider.send_sms('+201012345678', 'DNS rebinding probe')
        assert ok is False
        assert msg_id == ""
        assert "SSRF" in err or "غير آمن" in err

    def test_generic_http_provider_allows_valid_public_external_url(self, monkeypatch):
        """التحقق من سماح البوابة المخصصة للروابط الخارجية العامة السليمة"""
        import socket
        import urllib.request
        from unittest.mock import MagicMock
        from apps.sms.services import GenericHTTPSMSProvider

        monkeypatch.setattr(
            socket,
            'getaddrinfo',
            lambda host, port, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34', 443))]
        )
        mock_resp = MagicMock()
        mock_resp.read.return_value = b'{"status":"ok"}'
        mock_resp.__enter__.return_value = mock_resp
        monkeypatch.setattr(urllib.request, 'urlopen', lambda *args, **kwargs: mock_resp)

        self.config.provider = 'generic_http'
        self.config.custom_api_url = 'https://api.external-sms.example/v1/send'
        self.config.save()

        provider = GenericHTTPSMSProvider(self.config)
        ok, msg_id, err = provider.send_sms('+201012345678', 'Hello external SMS')
        assert ok is True
        assert msg_id.startswith('GEN-')
        assert err == ""



