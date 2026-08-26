import pytest
from unittest.mock import patch, MagicMock
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.urls import reverse
from django.test import Client
from django.contrib.auth.models import User

from apps.automation.models import AutomationRule, AutomationLog
from apps.automation.services.template_renderer import TemplateRenderer
from apps.automation.services.dispatcher import NotificationDispatcher
from apps.automation.services.engine import AutomationEngine
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType
from apps.payments.models import Invoice, Installment, Payment


@pytest.fixture
def auth_user(db):
    user = User.objects.create_user(
        username='automator_admin',
        email='admin@automation.com',
        password='password123',
        is_staff=True,
        is_superuser=True
    )
    return user


@pytest.fixture
def test_lead(db, auth_user):
    stage, _ = Stage.objects.get_or_create(name='جديد', defaults={'name_ar': 'جديد', 'order': 1})
    source, _ = LeadSource.objects.get_or_create(name='facebook', defaults={'name_ar': 'فيسبوك'})
    lead = Lead.objects.create(
        full_name='كريم محمود',
        phone='01099887766',
        email='karim@test.com',
        source=source,
        current_stage=stage,
        assigned_to=auth_user
    )
    return lead


@pytest.mark.django_db
class TestTemplateRenderer:
    def test_variable_extraction_and_rendering(self, test_lead):
        ctx = TemplateRenderer.extract_context_from_object(test_lead)
        assert ctx['client_name'] == 'كريم محمود'
        assert ctx['client_phone'] == '01099887766'
        assert ctx['agent_name'] == 'automator_admin'

        template = "مرحباً {{ client_name }}، رقمك {{ client_phone }} تم تسجيلك بنجاح في {{ company_name }}."
        rendered = TemplateRenderer.render(template, ctx)
        assert 'كريم محمود' in rendered
        assert '01099887766' in rendered


@pytest.mark.django_db
class TestConditionEvaluator:
    def test_string_and_numeric_comparisons(self):
        rule = AutomationRule(
            name='شرط تجريبي',
            conditions=[
                {"field": "lead_source", "operator": "eq", "value": "facebook"},
                {"field": "contract_amount", "operator": "gte", "value": "5000000"}
            ]
        )

        ctx_match = {"lead_source": "facebook", "contract_amount": "6,000,000.00"}
        assert AutomationEngine.evaluate_conditions(rule, None, ctx_match) is True

        ctx_fail_source = {"lead_source": "google", "contract_amount": "6,000,000.00"}
        assert AutomationEngine.evaluate_conditions(rule, None, ctx_fail_source) is False

        ctx_fail_amount = {"lead_source": "facebook", "contract_amount": "4,000,000.00"}
        assert AutomationEngine.evaluate_conditions(rule, None, ctx_fail_amount) is False


@pytest.mark.django_db
class TestNotificationDispatcher:
    @patch('apps.automation.services.dispatcher.send_mail')
    @patch('apps.automation.services.dispatcher.create_notification')
    def test_multi_channel_dispatch(self, mock_notif, mock_mail, auth_user, test_lead):
        rule = AutomationRule.objects.create(
            name='قاعدة متعددة القنوات',
            module='leads',
            trigger_type='lead_created',
            channel_email=True,
            channel_in_app=True,
            notify_agent=True,
            notify_client=True,
            notify_accountant=True,
            custom_emails='ceo@aqarcrm.com',
            email_subject='عميل جديد: {{ client_name }}',
            message_template='تم تسجيل العميل {{ client_name }} برقم {{ client_phone }}.'
        )
        rule.specific_users.add(auth_user)

        ctx = TemplateRenderer.extract_context_from_object(test_lead)
        result = NotificationDispatcher.dispatch(rule, ctx, test_lead)

        assert result['success'] is True
        assert mock_mail.called
        assert mock_notif.called

        # Verify AutomationLog created
        log = AutomationLog.objects.filter(rule=rule).first()
        assert log is not None
        assert log.status == 'success'
        assert 'كريم محمود' in log.rendered_message
        assert 'automator_admin' in log.recipients_summary


@pytest.mark.django_db
class TestSignalTriggering:
    @patch('apps.automation.services.dispatcher.NotificationDispatcher.dispatch')
    def test_lead_created_signal_triggers_rule(self, mock_dispatch, auth_user):
        rule = AutomationRule.objects.create(
            name='قاعدة ليد جديد',
            module='leads',
            trigger_type='lead_created',
            is_active=True,
            channel_email=True,
            notify_admins=True,
            message_template='عميل جديد: {{ client_name }}'
        )

        stage, _ = Stage.objects.get_or_create(name='جديد', defaults={'name_ar': 'جديد', 'order': 1})
        lead = Lead.objects.create(
            full_name='هاني شاكر',
            phone='01234567890',
            current_stage=stage
        )

        assert mock_dispatch.called


@pytest.mark.django_db
class TestScheduledAutomations:
    @patch('apps.automation.services.dispatcher.NotificationDispatcher.dispatch')
    def test_relative_installment_due_and_overdue(self, mock_dispatch, auth_user, test_lead):
        from apps.projects.models import UnitStatus
        # Create Project, UnitType, UnitStatus, Unit
        project, _ = Project.objects.get_or_create(name='مشروع النخيل')
        unit_type, _ = UnitType.objects.get_or_create(name='apartment', defaults={'name_ar': 'شقة'})
        unit_status, _ = UnitStatus.objects.get_or_create(name='available', defaults={'name_ar': 'متاحة'})
        unit = Unit.objects.create(project=project, unit_number='U-101', unit_type=unit_type, status=unit_status, area=150, price=Decimal('2000000.00'))

        # Create Invoice (Contract)
        invoice = Invoice.objects.create(
            lead=test_lead,
            unit=unit,
            invoice_number='INV-1001',
            unit_price=Decimal('2000000.00'),
            total_amount=Decimal('2000000.00'),
            paid_amount=Decimal('500000.00'),
            contract_date=timezone.now().date(),
            status='active'
        )

        today = timezone.now().date()
        due_in_10_days = today + timedelta(days=10)

        # Create Installment
        inst = Installment.objects.create(
            invoice=invoice,
            installment_number=1,
            amount=Decimal('100000.00'),
            due_date=due_in_10_days,
            status='pending'
        )

        # Create Rule for 10 days before due
        rule = AutomationRule.objects.create(
            name='تذكير قبل 10 أيام',
            module='installments',
            trigger_type='installment_due_relative',
            relative_days=10,
            is_active=True,
            channel_email=True,
            notify_client=True,
            message_template='قسطك مستحق بتاريخ {{ due_date }} بقيمة {{ installment_amount }}'
        )

        summary = AutomationEngine.run_scheduled_rules()
        assert summary['due_installments_rules'] >= 1
        assert mock_dispatch.called


@pytest.mark.django_db
class TestAutomationViews:
    def test_rule_list_view_and_toggle(self, auth_user):
        client = Client()
        client.force_login(auth_user)

        rule = AutomationRule.objects.create(
            name='قاعدة للعرض',
            module='leads',
            trigger_type='lead_created',
            is_active=True,
            message_template='رسالة تجريبية'
        )

        # Test list view
        url = reverse('automation:rule_list')
        resp = client.get(url)
        assert resp.status_code == 200
        assert "الأتمتة وسير العمل" in resp.content.decode('utf-8')

        # Test HTMX toggle
        toggle_url = reverse('automation:rule_toggle', args=[rule.id])
        toggle_resp = client.post(toggle_url, HTTP_HX_REQUEST='true')
        assert toggle_resp.status_code == 200
        rule.refresh_from_db()
        assert rule.is_active is False

    def test_rule_create_and_test_trigger_views(self, auth_user):
        client = Client()
        client.force_login(auth_user)

        # Create Rule
        create_url = reverse('automation:rule_create')
        data = {
            'name': 'قاعدة مضافة عبر النموذج',
            'module': 'contracts',
            'trigger_type': 'contract_created',
            'relative_days': 0,
            'periodic_interval': 'none',
            'channel_email': True,
            'channel_in_app': True,
            'notify_manager': True,
            'email_subject': 'عقد جديد',
            'message_template': 'عقد بمبلغ {{ contract_amount }}',
            'is_active': True,
        }
        resp = client.post(create_url, data)
        assert resp.status_code == 302
        assert AutomationRule.objects.filter(name='قاعدة مضافة عبر النموذج').exists()

        created_rule = AutomationRule.objects.get(name='قاعدة مضافة عبر النموذج')

        # Test trigger view
        test_url = reverse('automation:rule_test', args=[created_rule.id])
        test_resp = client.get(test_url)
        assert test_resp.status_code == 302

    def test_template_library_and_favorites(self, auth_user):
        from apps.automation.models import AutomationTemplate
        client = Client()
        client.force_login(auth_user)

        tmpl = AutomationTemplate.objects.create(
            name='قالب تجريبي',
            description='وصف القالب',
            category='leads',
            module='leads',
            trigger_type='lead_created',
            channel_email=True,
            channel_whatsapp=True,
            message_template='مرحباً {{ client_name }}'
        )

        # 1. Test Library View
        lib_url = reverse('automation:template_library')
        resp = client.get(lib_url)
        assert resp.status_code == 200
        assert "مكتبة قوالب الأتمتة" in resp.content.decode('utf-8')
        assert "قالب تجريبي" in resp.content.decode('utf-8')

        # 2. Test Category & Search Filter
        resp_filter = client.get(f"{lib_url}?category=leads&q=تجريبي")
        assert resp_filter.status_code == 200
        assert "قالب تجريبي" in resp_filter.content.decode('utf-8')

        # 3. Test Favorite Toggle via HTMX
        fav_url = reverse('automation:template_toggle_favorite', args=[tmpl.id])
        fav_resp = client.post(fav_url, HTTP_HX_REQUEST='true')
        assert fav_resp.status_code == 200
        assert tmpl in auth_user.favorite_automation_templates.all()

        # 4. Test Create Rule with Template ID Pre-fill
        create_with_tmpl_url = f"{reverse('automation:rule_create')}?template_id={tmpl.id}"
        form_resp = client.get(create_with_tmpl_url)
        assert form_resp.status_code == 200
        tmpl.refresh_from_db()
        assert tmpl.usage_count >= 1

