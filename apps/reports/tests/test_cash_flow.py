import pytest
from datetime import timedelta
from decimal import Decimal
from django.urls import reverse
from django.utils import timezone
from apps.payments.models import Invoice, Installment, InstallmentPayment, PaymentPlanTemplate
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.cheques.models import Cheque, ChequePortfolio


@pytest.mark.django_db
class TestCashFlowReport:

    @pytest.fixture
    def setup_cash_flow_data(self, admin_user):
        today = timezone.now().date()
        
        # Project & Unit
        project = Project.objects.create(name="مشروع تاج سلطان", created_by=admin_user)
        unit_type = UnitType.objects.create(name="Apartment", name_ar="شقة")
        unit_status = UnitStatus.objects.create(name="Sold", name_ar="مباع")
        unit = Unit.objects.create(
            project=project, unit_number="A-101", unit_type=unit_type,
            status=unit_status, area=150, price=2000000
        )
        
        # Lead
        stage = Stage.objects.create(name="Won", name_ar="تم التعاقد", order=1, is_won=True)
        source = LeadSource.objects.create(name="Facebook", name_ar="فيسبوك")
        lead = Lead.objects.create(
            full_name="عميل تجريبي للتدفقات",
            phone="01012345678",
            current_stage=stage,
            source=source,
            assigned_to=admin_user
        )
        
        # Plan & Invoice
        plan = PaymentPlanTemplate.objects.create(
            project=project, name="خطة 3 سنوات", name_ar="خطة 3 سنوات",
            down_payment_type="percentage", down_payment_value=20,
            num_installments=4, installment_interval_months=3
        )
        
        invoice = Invoice.objects.create(
            invoice_number="CON-99001",
            lead=lead,
            unit=unit,
            unit_price=2000000,
            total_amount=2000000,
            paid_amount=400000,
            payment_plan=plan,
            status="active",
            created_by=admin_user
        )
        
        # Installments
        # 1. Overdue installment
        inst_overdue = Installment.objects.create(
            invoice=invoice,
            installment_number=1,
            label="مقدم حجز متأخر",
            amount=400000,
            paid_amount=0,
            due_date=today - timedelta(days=15),
            status="overdue"
        )
        
        # 2. Upcoming installment in 30 days
        inst_upcoming = Installment.objects.create(
            invoice=invoice,
            installment_number=2,
            label="قسط ربع سنوي 1",
            amount=400000,
            paid_amount=0,
            due_date=today + timedelta(days=20),
            status="pending"
        )
        
        # 3. Upcoming installment in 90 days
        inst_future = Installment.objects.create(
            invoice=invoice,
            installment_number=3,
            label="قسط ربع سنوي 2",
            amount=400000,
            paid_amount=0,
            due_date=today + timedelta(days=80),
            status="pending"
        )
        
        # 4. Cheque for upcoming installment
        cheque = Cheque.objects.create(
            cheque_number="CHQ-12345",
            invoice=invoice,
            installment=inst_upcoming,
            lead=lead,
            bank_name="البنك الأهلي المصري",
            drawer_name="عميل تجريبي للتدفقات",
            amount=400000,
            due_date=today + timedelta(days=20),
            status="in_safe",
            created_by=admin_user
        )
        
        return {
            'project': project,
            'lead': lead,
            'invoice': invoice,
            'inst_overdue': inst_overdue,
            'inst_upcoming': inst_upcoming,
            'inst_future': inst_future,
            'cheque': cheque,
        }

    def test_cash_flow_view_access_admin(self, auth_client, setup_cash_flow_data):
        response = auth_client.get(reverse('reports_cash_flow'))
        assert response.status_code == 200
        assert 'total_expected_inflow' in response.context
        assert 'monthly_projections' in response.context
        assert 'projects_breakdown' in response.context
        assert 'upcoming_cheques_list' in response.context
        assert response.context['total_expected_inflow'] > 0
        assert response.context['cheques_inflow'] == Decimal('400000')
        assert response.context['overdue_amount'] == Decimal('400000')

    def test_cash_flow_view_sales_denied(self, auth_sales_client):
        response = auth_sales_client.get(reverse('reports_cash_flow'))
        assert response.status_code == 200
        assert 'reports/unauthorized.html' in [t.name for t in response.templates]

    def test_cash_flow_horizon_filtering(self, auth_client, setup_cash_flow_data):
        # 30 days horizon should include installment 2 (in 20 days) but NOT installment 3 (in 80 days)
        response_1m = auth_client.get(reverse('reports_cash_flow') + '?horizon=1m')
        assert response_1m.status_code == 200
        assert response_1m.context['total_expected_inflow'] == Decimal('400000')

        # 90 days horizon should include both installment 2 and 3 (total 800,000)
        response_3m = auth_client.get(reverse('reports_cash_flow') + '?horizon=3m')
        assert response_3m.status_code == 200
        assert response_3m.context['total_expected_inflow'] == Decimal('800000')

        # Multi-year horizons (2y, 3y, 4y, 5y, 6y)
        for h in ['2y', '3y', '4y', '5y', '6y']:
            resp = auth_client.get(reverse('reports_cash_flow') + f'?horizon={h}')
            assert resp.status_code == 200
            assert resp.context['horizon'] == h

        # Custom date range
        today = timezone.now().date()
        date_from = today.strftime('%Y-%m-%d')
        date_to = (today + timedelta(days=45)).strftime('%Y-%m-%d')
        resp_custom = auth_client.get(reverse('reports_cash_flow') + f'?period=custom&date_from={date_from}&date_to={date_to}')
        assert resp_custom.status_code == 200
        assert resp_custom.context['horizon'] == 'custom'

    def test_cash_flow_project_and_agent_filter(self, auth_client, setup_cash_flow_data):
        data = setup_cash_flow_data
        # Filter by project ID
        resp = auth_client.get(reverse('reports_cash_flow') + f'?project={data["project"].pk}')
        assert resp.status_code == 200
        assert len(resp.context['projects_breakdown']) >= 1
        assert resp.context['projects_breakdown'][0]['project'] == data['project']

    def test_cash_flow_excel_export_admin(self, auth_client, setup_cash_flow_data):
        response = auth_client.get(reverse('export_cash_flow') + '?horizon=6m')
        assert response.status_code == 200
        assert response['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        assert 'cash_flow_forecast_' in response['Content-Disposition']

    def test_cash_flow_excel_export_sales_denied(self, auth_sales_client):
        response = auth_sales_client.get(reverse('export_cash_flow'))
        assert response.status_code == 403
