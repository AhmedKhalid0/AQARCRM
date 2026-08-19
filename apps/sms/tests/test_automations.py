import pytest
from datetime import date, timedelta
from decimal import Decimal
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.management import call_command
from apps.accounts.models import Role, UserProfile
from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.payments.models import Invoice, Installment
from apps.sms.models import (
    SMSGatewayConfig,
    SMSAutomationRule,
    SMSAutomationExecutionLog,
    SMSMessageLog
)
from apps.sms.automation_services import SMSAutomationService


@pytest.mark.django_db
class TestSMSAutomations:

    def setup_method(self):
        self.role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير'})
        self.user = User.objects.create_user(username='admin_sms', password='password123', is_staff=True)
        self.profile = UserProfile.objects.create(user=self.user, role=self.role)

        self.stage, _ = Stage.objects.get_or_create(name='new', defaults={'name_ar': 'جديد', 'order': 1})

        self.config = SMSGatewayConfig.get_solo()
        self.config.provider = 'mock'
        self.config.is_active = True
        self.config.sender_id = 'AQAR'
        self.config.save()

        # Seed default automation rules
        SMSAutomationRule.seed_default_rules()

        # Create sample Project and Unit
        self.project = Project.objects.create(name='كمبوند النرجس')
        self.u_type = UnitType.objects.create(name='Apartment', name_ar='شقة')
        self.u_status = UnitStatus.objects.create(name='Available', name_ar='متاح')

        self.unit = Unit.objects.create(
            project=self.project,
            unit_number='U-205',
            unit_type=self.u_type,
            status=self.u_status,
            area=Decimal('150'),
            price=Decimal('1500000')
        )

        # Create sample Lead
        self.lead = Lead.objects.create(
            full_name='كريم عادل',
            phone='01099887766',
            current_stage=self.stage,
            assigned_to=self.user
        )

    def test_seed_default_rules(self):
        """التحقق من إنشاء القواعد الافتراضية بنجاح"""
        rules = SMSAutomationRule.objects.all()
        assert rules.count() >= 6
        assert rules.filter(trigger_type='installment_reminder').exists()
        assert rules.filter(trigger_type='contract_welcome').exists()
        assert rules.filter(trigger_type='payment_received').exists()

    def test_automation_toggle_ajax(self, client):
        """اختبار تبديل حالة تفعيل القاعدة عبر AJAX"""
        client.force_login(self.user)
        rule = SMSAutomationRule.objects.get(trigger_type='installment_reminder')
        original_state = rule.is_active

        url = reverse('sms_automation_toggle_ajax', kwargs={'rule_id': rule.id})
        resp = client.post(
            url,
            {'is_active': not original_state},
            content_type='application/json'
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data['ok'] is True
        assert data['is_active'] == (not original_state)

        rule.refresh_from_db()
        assert rule.is_active == (not original_state)

    def test_due_installment_reminder_service(self):
        """اختبار خدمة تذكير الأقساط المستحقة قبل 3 أيام ومنع التكرار"""
        rule = SMSAutomationRule.objects.get(trigger_type='installment_reminder')
        rule.is_active = True
        rule.days_offset = 3
        rule.save()

        # Create invoice and installment due in 3 days
        invoice = Invoice.objects.create(
            invoice_number='CON-99001',
            lead=self.lead,
            unit=self.unit,
            unit_price=Decimal('1500000'),
            total_amount=Decimal('1500000'),
            status='active'
        )
        target_due = timezone.now().date() + timedelta(days=3)
        inst = Installment.objects.create(
            invoice=invoice,
            installment_number=1,
            label='قسط الربع الأول',
            amount=Decimal('50000'),
            due_date=target_due,
            status='pending'
        )

        # Run service
        result = SMSAutomationService.run_due_installments_reminders()
        assert result['sent'] == 1

        # Verify log and message created
        assert SMSAutomationExecutionLog.objects.filter(rule=rule).count() == 1
        log = SMSMessageLog.objects.latest('sent_at')
        assert 'كريم عادل' in log.message_body
        assert '50,000' in log.message_body
        assert 'U-205' in log.message_body

        # Verify deduplication on 2nd run
        result2 = SMSAutomationService.run_due_installments_reminders()
        assert result2['sent'] == 0

    def test_contract_welcome_signal(self):
        """اختبار إطلاق ترحيب التعاقد تلقائياً عند إنشاء عقد جديد"""
        rule = SMSAutomationRule.objects.get(trigger_type='contract_welcome')
        rule.is_active = True
        rule.save()

        lead2 = Lead.objects.create(
            full_name='سامح فوزي',
            phone='01122334455',
            current_stage=self.stage
        )

        unit2 = Unit.objects.create(
            project=self.project,
            unit_number='B-301',
            unit_type=self.u_type,
            status=self.u_status,
            area=Decimal('180'),
            price=Decimal('2000000')
        )

        # Creating invoice should trigger contract welcome
        invoice = Invoice.objects.create(
            invoice_number='CON-99002',
            lead=lead2,
            unit=unit2,
            unit_price=Decimal('2000000'),
            total_amount=Decimal('2000000'),
            status='active'
        )

        assert SMSAutomationExecutionLog.objects.filter(rule=rule, lead=lead2).exists()
        log = SMSMessageLog.objects.filter(recipient_phone='+201122334455').first()
        assert log is not None
        assert 'سامح فوزي' in log.message_body
        assert 'B-301' in log.message_body
        assert 'كمبوند النرجس' in log.message_body

    def test_payment_received_signal(self):
        """اختبار إطلاق رسالة تأكيد واستلام السداد فور تغيير حالة القسط إلى مدفوع"""
        rule = SMSAutomationRule.objects.get(trigger_type='payment_received')
        rule.is_active = True
        rule.save()

        invoice = Invoice.objects.create(
            invoice_number='CON-99003',
            lead=self.lead,
            unit=self.unit,
            unit_price=Decimal('1500000'),
            total_amount=Decimal('1500000'),
            status='active'
        )

        inst = Installment.objects.create(
            invoice=invoice,
            installment_number=1,
            label='دفعة الصيانة',
            amount=Decimal('35000'),
            paid_amount=Decimal('35000'),
            due_date=timezone.now().date(),
            status='paid',
            receipt_number='REC-7712'
        )

        assert SMSAutomationExecutionLog.objects.filter(rule=rule, lead=self.lead).exists()
        log = SMSMessageLog.objects.latest('sent_at')
        assert '35,000' in log.message_body
        assert 'REC-7712' in log.message_body

    def test_disabled_rule_does_not_send(self):
        """التحقق من عدم إرسال الرسالة إذا كانت القاعدة معطلة"""
        rule = SMSAutomationRule.objects.get(trigger_type='contract_welcome')
        rule.is_active = False
        rule.save()

        lead_test = Lead.objects.create(
            full_name='أيمن شكري',
            phone='01234567890',
            current_stage=self.stage
        )
        Invoice.objects.create(
            invoice_number='CON-99004',
            lead=lead_test,
            unit=self.unit,
            unit_price=Decimal('1000000'),
            total_amount=Decimal('1000000'),
            status='active'
        )

        assert not SMSAutomationExecutionLog.objects.filter(rule=rule, lead=lead_test).exists()

    def test_management_command(self):
        """اختبار أمر الإدارة run_sms_automations"""
        call_command('run_sms_automations')

    def test_automation_views_and_test_ajax(self, client):
        """اختبار فتح شاشات الأتمتة وإرسال نموذج تجريبي"""
        client.force_login(self.user)
        rule = SMSAutomationRule.objects.first()

        # Automations list view
        resp = client.get(reverse('sms_automations'))
        assert resp.status_code == 200
        assert 'قواعد الرسائل المؤتمتة' in resp.content.decode('utf-8')

        # Edit view GET
        resp_edit = client.get(reverse('sms_automation_edit', kwargs={'rule_id': rule.id}))
        assert resp_edit.status_code == 200

        # Edit view POST
        resp_post = client.post(reverse('sms_automation_edit', kwargs={'rule_id': rule.id}), {
            'title': rule.title,
            'is_active': True,
            'days_offset': 5,
            'message_template': 'رسالة تجريبية معدلة {full_name}',
            'sender_id': 'CUSTOM',
            'description': 'وصف محدث'
        })
        assert resp_post.status_code == 302
        rule.refresh_from_db()
        assert rule.days_offset == 5

        # Test sample AJAX
        resp_test = client.post(
            reverse('sms_automation_test_ajax', kwargs={'rule_id': rule.id}),
            {'test_phone': '01012345678'}
        )
        assert resp_test.status_code == 200
        data = resp_test.json()
        assert data['ok'] is True

        # Run now AJAX
        resp_run = client.post(reverse('sms_automations_run_now_ajax'))
        assert resp_run.status_code == 200
        data_run = resp_run.json()
        assert data_run['ok'] is True
