"""
Comprehensive Test Suite for Complete REST APIs & Swagger Documentation (API-01 & API-02).
"""
import pytest
from decimal import Decimal
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework import status

from apps.accounts.models import Role, UserProfile
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.payments.models import Invoice, Installment, PaymentPlanTemplate
from apps.cheques.models import Cheque, ChequePortfolio
from apps.client_requests.models import ClientRequest, RequestStatus
from apps.commissions.models import CommissionPlan, DealCommission, SalesTarget
from apps.brokers.models import BrokerCompany, BrokerCommission
from apps.notifications.models import Notification
from apps.sms.models import SMSTemplate


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def test_users(db):
    admin_role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير النظام'})
    agent_role, _ = Role.objects.get_or_create(name='agent', defaults={'name_ar': 'مسؤول مبيعات'})

    admin_user = User.objects.create_superuser(
        username='admin_api_user',
        email='admin@aqarcrm.local',
        password='AdminPassword123!'
    )
    UserProfile.objects.create(user=admin_user, role=admin_role)

    agent_user = User.objects.create_user(
        username='agent_api_user',
        email='agent@aqarcrm.local',
        password='AgentPassword123!'
    )
    UserProfile.objects.create(user=agent_user, role=agent_role)

    return admin_user, agent_user


@pytest.fixture
def auth_client(api_client, test_users):
    admin_user, _ = test_users
    api_client.force_authenticate(user=admin_user)
    return api_client, admin_user


@pytest.fixture
def sample_crm_data(db, test_users):
    admin_user, agent_user = test_users
    
    stage = Stage.objects.create(name='Won', name_ar='مغلق ناجح', order=1, is_won=True)
    source = LeadSource.objects.create(name='Direct', name_ar='مباشر')
    lead = Lead.objects.create(
        full_name='عميل تجربة الـ API',
        phone='01011112222',
        current_stage=stage,
        source=source,
        assigned_to=agent_user,
        created_by=admin_user
    )

    proj = Project.objects.create(name='مشروع النرجس API', is_own_project=True)
    utype = UnitType.objects.create(name='Villa', name_ar='فيلا')
    ustatus = UnitStatus.objects.create(name='Sold', name_ar='مباع')
    unit = Unit.objects.create(
        project=proj,
        unit_number='V-200',
        area=300,
        price=1500000,
        unit_type=utype,
        status=ustatus
    )

    plan = PaymentPlanTemplate.objects.create(
        project=proj,
        name='خطة 3 سنوات',
        name_ar='خطة 3 سنوات',
        down_payment_value=300000,
        down_payment_type='fixed',
        num_installments=12
    )

    invoice = Invoice.objects.create(
        invoice_number='CON-TEST-001',
        lead=lead,
        unit=unit,
        unit_price=1500000,
        total_amount=1500000,
        paid_amount=300000,
        status='active',
        payment_plan=plan,
        created_by=admin_user
    )

    installment = Installment.objects.create(
        invoice=invoice,
        installment_number=1,
        label='القسط الأول',
        amount=100000,
        due_date=timezone.now().date(),
        status='pending'
    )

    cheque = Cheque.objects.create(
        cheque_number='CHQ-99001',
        invoice=invoice,
        installment=installment,
        lead=lead,
        bank_name='البنك الأهلي المصري',
        drawer_name='عميل تجربة الـ API',
        amount=100000,
        due_date=timezone.now().date(),
        status='in_safe',
        created_by=admin_user
    )

    req_status = RequestStatus.objects.create(name='Open', name_ar='مفتوح')
    client_req = ClientRequest.objects.create(
        lead=lead,
        description='طلب فيلا للبيع في النرجس',
        preferred_project=proj,
        preferred_unit_type=utype,
        budget_min=1000000,
        budget_max=2000000,
        status=req_status,
        created_by=admin_user
    )

    comm_plan = CommissionPlan.objects.create(
        name='خطة عمولة البائعين',
        default_rate=Decimal('1.50'),
        is_default=True
    )
    deal_comm = DealCommission.objects.create(
        invoice=invoice,
        agent=agent_user,
        plan=comm_plan,
        deal_amount=1500000,
        agent_commission_rate=Decimal('1.50'),
        agent_commission_amount=Decimal('22500'),
        total_commission=Decimal('22500'),
        status='pending'
    )

    broker = BrokerCompany.objects.create(
        name='شركة تسويق القمة العقارية',
        contact_person='أحمد المسوق',
        phone='01022223333',
        default_commission_rate=Decimal('2.50'),
        created_by=admin_user
    )

    notification = Notification.objects.create(
        user=admin_user,
        notification_type='system',
        title='تنبيه اختبار API',
        message='محتوى الإشعار'
    )

    sms_tpl = SMSTemplate.objects.create(
        title='قالب تجريبي',
        category='general',
        message_body='مرحبا {full_name}'
    )

    return {
        'lead': lead,
        'project': proj,
        'unit': unit,
        'invoice': invoice,
        'installment': installment,
        'cheque': cheque,
        'client_req': client_req,
        'comm_plan': comm_plan,
        'deal_comm': deal_comm,
        'broker': broker,
        'notification': notification,
        'sms_tpl': sms_tpl,
    }


@pytest.mark.django_db
class TestOpenAPISwaggerAndDocs:
    """اختبار صفحات ومسارات توثيق Swagger & OpenAPI Schema"""

    def test_anonymous_user_forbidden_on_docs(self, api_client):
        """التحقق من أن الزائر غير المسجل محظور تماماً من رؤية التوثيق"""
        resp = api_client.get('/api/docs/')
        assert resp.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]

        schema_resp = api_client.get('/api/schema/')
        assert schema_resp.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]

    def test_openapi_schema_endpoint_for_admin(self, auth_client):
        client, _ = auth_client
        resp = client.get('/api/schema/')
        assert resp.status_code == status.HTTP_200_OK

    def test_swagger_ui_endpoint_for_admin(self, auth_client):
        client, _ = auth_client
        resp = client.get('/api/docs/')
        assert resp.status_code == status.HTTP_200_OK
        assert b'swagger-ui' in resp.content.lower()

    def test_redoc_endpoint_for_admin(self, auth_client):
        client, _ = auth_client
        resp = client.get('/api/redoc/')
        assert resp.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestAuthenticationAndUserAPIs:
    """اختبار المصادقة بـ JWT واسترجاع بيانات المستخدم الحالي"""

    def test_jwt_token_obtain_pair(self, api_client, test_users):
        admin_user, _ = test_users
        resp = api_client.post('/api/v1/auth/login/', {
            'username': 'admin_api_user',
            'password': 'AdminPassword123!'
        })
        assert resp.status_code == status.HTTP_200_OK
        assert 'access' in resp.data
        assert 'refresh' in resp.data

    def test_me_endpoint_with_bearer_token(self, api_client, test_users):
        admin_user, _ = test_users
        # Obtain token
        login_resp = api_client.post('/api/v1/auth/login/', {
            'username': 'admin_api_user',
            'password': 'AdminPassword123!'
        })
        token = login_resp.data['access']

        api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        resp = api_client.get('/api/v1/auth/me/')
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data['data']['user']['username'] == 'admin_api_user'


@pytest.mark.django_db
class TestContractsAndPaymentsAPIs:
    """اختبار APIs العقود والأقساط والدفعات"""

    def test_invoices_list_and_statement(self, auth_client, sample_crm_data):
        client, _ = auth_client
        inv = sample_crm_data['invoice']

        # List invoices
        resp = client.get('/api/v1/contracts/invoices/')
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.data['results']) >= 1

        # Invoice Statement
        stmt_resp = client.get(f'/api/v1/contracts/invoices/{inv.id}/statement/')
        assert stmt_resp.status_code == status.HTTP_200_OK
        assert stmt_resp.data['invoice_number'] == 'CON-TEST-001'
        assert len(stmt_resp.data['installments']) >= 1

    def test_installment_payment_action(self, auth_client, sample_crm_data):
        client, _ = auth_client
        inst = sample_crm_data['installment']

        pay_resp = client.post(f'/api/v1/contracts/installments/{inst.id}/pay/', {
            'amount': 50000,
            'payment_method': 'bank_transfer',
            'notes': 'تحويل بنكي'
        })
        assert pay_resp.status_code == status.HTTP_200_OK
        assert pay_resp.data['installment_status'] == 'partial'
        assert float(pay_resp.data['remaining_installment']) == 50000


@pytest.mark.django_db
class TestChequesAPIs:
    """اختبار APIs الشيكات البنكية وحركاتها"""

    def test_cheques_list_and_actions(self, auth_client, sample_crm_data):
        client, _ = auth_client
        chq = sample_crm_data['cheque']

        # List cheques
        resp = client.get('/api/v1/cheques/cheques/')
        assert resp.status_code == status.HTTP_200_OK

        # Collect cheque action
        collect_resp = client.post(f'/api/v1/cheques/cheques/{chq.id}/collect/', {'notes': 'تم الصرف بنجاح'})
        assert collect_resp.status_code == status.HTTP_200_OK
        assert collect_resp.data['cheque']['status'] == 'collected'

        # Bounce cheque action
        bounce_resp = client.post(f'/api/v1/cheques/cheques/{chq.id}/bounce/', {'bounce_reason': 'عدم كفاية الرصيد'})
        assert bounce_resp.status_code == status.HTTP_200_OK
        assert bounce_resp.data['cheque']['status'] == 'bounced'


@pytest.mark.django_db
class TestClientRequestsAndMatchingAPIs:
    """اختبار APIs طلبات العملاء ومطابقة الوحدات"""

    def test_client_requests_and_matching_units(self, auth_client, sample_crm_data):
        client, _ = auth_client
        req = sample_crm_data['client_req']

        # List
        resp = client.get('/api/v1/requests/requests/')
        assert resp.status_code == status.HTTP_200_OK

        # Matching units action
        match_resp = client.get(f'/api/v1/requests/requests/{req.id}/matching_units/')
        assert match_resp.status_code == status.HTTP_200_OK
        assert 'matching_units' in match_resp.data


@pytest.mark.django_db
class TestCommissionsAndBrokersAPIs:
    """اختبار APIs العمولات والوسطاء العقاريين"""

    def test_commissions_approval_and_payment(self, auth_client, sample_crm_data):
        client, _ = auth_client
        comm = sample_crm_data['deal_comm']

        # Approve commission
        app_resp = client.post(f'/api/v1/commissions/deals/{comm.id}/approve/')
        assert app_resp.status_code == status.HTTP_200_OK
        assert app_resp.data['commission']['status'] == 'approved'

        # Pay commission
        pay_resp = client.post(f'/api/v1/commissions/deals/{comm.id}/pay/', {'payment_reference': 'TRX-9988'})
        assert pay_resp.status_code == status.HTTP_200_OK
        assert pay_resp.data['commission']['status'] == 'paid'

    def test_brokers_list(self, auth_client, sample_crm_data):
        client, _ = auth_client
        resp = client.get('/api/v1/brokers/companies/')
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.data['results']) >= 1


@pytest.mark.django_db
class TestNotificationsReportsSMSAndAIAPIs:
    """اختبار APIs الإشعارات، التقارير، الرسائل القصيرة، والمساعد الذكي AI"""

    def test_notifications_lifecycle(self, auth_client, sample_crm_data):
        client, _ = auth_client
        notif = sample_crm_data['notification']

        # Unread count
        count_resp = client.get('/api/v1/notifications/notifications/unread_count/')
        assert count_resp.status_code == status.HTTP_200_OK
        assert count_resp.data['unread_count'] >= 1

        # Mark read
        mark_resp = client.post(f'/api/v1/notifications/notifications/{notif.id}/mark_read/')
        assert mark_resp.status_code == status.HTTP_200_OK

        # Mark all read
        mark_all_resp = client.post('/api/v1/notifications/notifications/mark_all_read/')
        assert mark_all_resp.status_code == status.HTTP_200_OK

    def test_executive_kpis_and_cash_flow_apis(self, auth_client):
        client, _ = auth_client

        kpi_resp = client.get('/api/v1/reports/kpis/')
        assert kpi_resp.status_code == status.HTTP_200_OK
        assert 'leads' in kpi_resp.data
        assert 'sales' in kpi_resp.data

        cf_resp = client.get('/api/v1/reports/cash-flow-summary/')
        assert cf_resp.status_code == status.HTTP_200_OK
        assert len(cf_resp.data['projections']) == 12

    def test_send_sms_api(self, auth_client, sample_crm_data):
        client, _ = auth_client
        lead = sample_crm_data['lead']

        resp = client.post('/api/v1/sms/send/', {
            'phone': '01011112222',
            'message': 'رسالة تجريبية من الـ API',
            'lead_id': lead.id
        })
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data['message'] == 'تم إرسال الرسالة بنجاح.'

    def test_ai_chat_and_lead_summary_apis(self, auth_client, sample_crm_data):
        client, _ = auth_client
        lead = sample_crm_data['lead']

        # AI Lead Summary
        summary_resp = client.get(f'/api/v1/ai/leads/{lead.id}/summary/')
        assert summary_resp.status_code == status.HTTP_200_OK
        assert 'ai_insights' in summary_resp.data

        # AI Chat API
        chat_resp = client.post('/api/v1/ai/chat/', {
            'question': 'كم عدد الوحدات المتاحة للبيع حاليا؟'
        })
        assert chat_resp.status_code == status.HTTP_200_OK
        assert 'answer' in chat_resp.data
