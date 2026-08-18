import pytest
from decimal import Decimal
from django.urls import reverse
from apps.leads.models import Lead, LeadAuditLog
from apps.brokers.models import BrokerCompany, BrokerCommission
from apps.pipeline.tests.factories import StageFactory
from apps.leads.tests.factories import LeadFactory
from apps.projects.models import Project, Unit, UnitType
from apps.payments.models import Invoice


@pytest.mark.django_db
class TestBrokerAssignment:

    @pytest.fixture
    def broker(self):
        return BrokerCompany.objects.create(
            name="شركة الأهرام للتسويق العقاري",
            contact_person="أحمد محمود",
            phone="01099887766",
            email="ahram@example.com",
            default_commission_rate=Decimal("2.50"),
            is_active=True
        )

    @pytest.fixture
    def project_and_unit(self):
        from apps.projects.models import UnitStatus
        project = Project.objects.create(name="كمبوند اللوتس", location="التجمع الخامس")
        unit_type = UnitType.objects.create(name="Apartment", name_ar="شقة")
        unit_status = UnitStatus.objects.create(name="Available", name_ar="متاح")
        unit = Unit.objects.create(
            project=project,
            unit_type=unit_type,
            unit_number="A-101",
            area=Decimal("150.00"),
            price=Decimal("3000000.00"),
            status=unit_status
        )
        return project, unit

    def test_lead_create_with_manual_broker(self, auth_sales_client, sales_user, broker):
        stage = StageFactory(name='new', name_ar='جديد')
        response = auth_sales_client.post(reverse('lead_create'), {
            'full_name': 'عميل محال من البروكر',
            'phone': '01011122233',
            'broker': broker.pk,
            'current_stage': stage.pk,
            'assigned_to': sales_user.pk
        })
        assert response.status_code == 302
        lead = Lead.objects.get(phone='01011122233')
        assert lead.broker == broker
        assert lead.broker.default_commission_rate == Decimal("2.50")

    def test_assign_broker_view_by_manager(self, auth_manager_client, sales_manager_user, broker):
        stage = StageFactory(name='new', name_ar='جديد')
        lead = Lead.objects.create(
            full_name='عميل مباشر تحول لبروكر',
            phone='01055566677',
            current_stage=stage,
            created_by=sales_manager_user
        )
        assert lead.broker is None

        # Assign broker via view
        response = auth_manager_client.post(
            reverse('assign_broker', kwargs={'pk': lead.pk}),
            {'broker_id': broker.pk}
        )
        assert response.status_code == 302
        lead.refresh_from_db()
        assert lead.broker == broker

        # Check Audit Log
        log = LeadAuditLog.objects.filter(lead=lead).last()
        assert log is not None
        assert 'تغيير وسيط التعاقد' in log.action
        assert broker.name in log.changes

        # Remove broker
        response_remove = auth_manager_client.post(
            reverse('assign_broker', kwargs={'pk': lead.pk}),
            {'broker_id': ''}
        )
        assert response_remove.status_code == 302
        lead.refresh_from_db()
        assert lead.broker is None

    def test_assign_broker_ajax_endpoint(self, auth_manager_client, sales_manager_user, broker):
        stage = StageFactory(name='new', name_ar='جديد')
        lead = Lead.objects.create(
            full_name='عميل أياكس بروكر',
            phone='01044433322',
            current_stage=stage,
            created_by=sales_manager_user
        )

        response = auth_manager_client.post(
            reverse('assign_broker', kwargs={'pk': lead.pk}),
            {'broker_id': broker.pk},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'ok'
        assert data['broker_name'] == broker.name
        assert data['broker_rate'] == '2.50'

    def test_lead_list_filter_by_broker(self, auth_manager_client, sales_manager_user, broker):
        stage = StageFactory(name='new', name_ar='جديد')
        other_broker = BrokerCompany.objects.create(
            name="بروكر آخر",
            default_commission_rate=Decimal("3.00"),
            is_active=True
        )

        lead1 = Lead.objects.create(full_name='عميل الأهرام', phone='01000000001', broker=broker, current_stage=stage, created_by=sales_manager_user)
        lead2 = Lead.objects.create(full_name='عميل آخر', phone='01000000002', broker=other_broker, current_stage=stage, created_by=sales_manager_user)
        lead3 = Lead.objects.create(full_name='عميل بدون وسيط', phone='01000000003', broker=None, current_stage=stage, created_by=sales_manager_user)

        response = auth_manager_client.get(reverse('lead_list') + f'?broker={broker.pk}')
        assert response.status_code == 200
        leads_in_ctx = list(response.context['leads'])
        assert lead1 in leads_in_ctx
        assert lead2 not in leads_in_ctx
        assert lead3 not in leads_in_ctx

    def test_invoice_creation_triggers_broker_commission_for_manually_assigned_lead(
        self, auth_manager_client, sales_manager_user, broker, project_and_unit
    ):
        _, unit = project_and_unit
        stage = StageFactory(name='contracted', name_ar='تعاقد')
        lead = Lead.objects.create(
            full_name='عميل تعاقد عبر البروكر',
            phone='01077788899',
            broker=broker,
            current_stage=stage,
            created_by=sales_manager_user
        )

        # Create active Invoice for this lead
        deal_amount = Decimal("3000000.00")
        invoice = Invoice.objects.create(
            lead=lead,
            unit=unit,
            unit_price=deal_amount,
            total_amount=deal_amount,
            status='active',
            created_by=sales_manager_user
        )

        # Check that BrokerCommission was automatically generated via post_save signal
        commission = BrokerCommission.objects.filter(invoice=invoice, broker=broker).first()
        assert commission is not None
        assert commission.deal_amount == deal_amount
        assert commission.commission_rate == Decimal("2.50")
        expected_commission = deal_amount * Decimal("2.50") / Decimal("100")
        assert commission.commission_amount == expected_commission
        assert commission.status == 'pending'
