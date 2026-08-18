import pytest
from decimal import Decimal
from django.contrib.auth.models import User
from apps.brokers.models import BrokerCompany, BrokerCommission
from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.payments.models import Invoice
from apps.settings_app.models import SystemSettings


@pytest.mark.django_db
class TestBrokerCommissionPolicy:
    @pytest.fixture(autouse=True)
    def setup_data(self):
        self.admin_user = User.objects.create_superuser('admin_pol', 'admin@example.com', 'pass123')
        self.stage = Stage.objects.create(name='Won', name_ar='تم التعاقد', order=1)
        self.project = Project.objects.create(name='مشروع النرجس')
        self.unit_type = UnitType.objects.create(name='Apartment', name_ar='شقة')
        self.unit_status = UnitStatus.objects.create(name='Available', name_ar='متاح')
        
        self.unit1 = Unit.objects.create(
            project=self.project, unit_number='101', unit_type=self.unit_type,
            status=self.unit_status, price=Decimal('1000000'), floor=1, area=120
        )
        self.unit2 = Unit.objects.create(
            project=self.project, unit_number='102', unit_type=self.unit_type,
            status=self.unit_status, price=Decimal('2000000'), floor=2, area=150
        )

    def test_first_deal_only_policy(self):
        """Test that first_deal_only grants commission only on the first invoice."""
        broker = BrokerCompany.objects.create(
            name='بروكر التجربة الأولى',
            contact_person='أحمد توفيق',
            phone='01011112222',
            default_commission_rate=Decimal('2.50'),
            commission_policy='first_deal_only'
        )
        lead = Lead.objects.create(
            full_name='عميل تجريبي 1',
            phone='01234567890',
            current_stage=self.stage,
            broker=broker,
            created_by=self.admin_user
        )

        # 1. First Invoice -> Commission Created
        inv1 = Invoice.objects.create(
            invoice_number='INV-B1-001',
            lead=lead,
            unit=self.unit1,
            unit_price=Decimal('1000000'),
            total_amount=Decimal('1000000'),
            status='active',
            created_by=self.admin_user
        )
        comm1 = BrokerCommission.objects.filter(broker=broker, invoice=inv1).first()
        assert comm1 is not None
        assert comm1.commission_amount == Decimal('25000')

        # 2. Second Invoice for same client (Lead 1) -> No commission created under first_deal_only!
        inv2 = Invoice.objects.create(
            invoice_number='INV-B1-002',
            lead=lead,
            unit=self.unit2,
            unit_price=Decimal('2000000'),
            total_amount=Decimal('2000000'),
            status='active',
            created_by=self.admin_user
        )
        comm2 = BrokerCommission.objects.filter(broker=broker, invoice=inv2).first()
        assert comm2 is None

        # 3. New Client (Lead 2) brought by the same broker -> Gets commission on their first deal!
        lead2 = Lead.objects.create(
            full_name='عميل جديد من نفس البروكر',
            phone='01122334455',
            current_stage=self.stage,
            broker=broker,
            created_by=self.admin_user
        )
        inv3 = Invoice.objects.create(
            invoice_number='INV-B1-003',
            lead=lead2,
            unit=self.unit1,
            unit_price=Decimal('1000000'),
            total_amount=Decimal('1000000'),
            status='active',
            created_by=self.admin_user
        )
        comm3 = BrokerCommission.objects.filter(broker=broker, invoice=inv3).first()
        assert comm3 is not None
        assert comm3.commission_amount == Decimal('25000')


    def test_all_deals_lifetime_policy(self):
        """Test that all_deals grants commission on all future invoices for the client."""
        broker = BrokerCompany.objects.create(
            name='بروكر الشراكة الذهبية',
            contact_person='محمود سامي',
            phone='01033334444',
            default_commission_rate=Decimal('3.00'),
            commission_policy='all_deals'
        )
        lead = Lead.objects.create(
            full_name='عميل تجريبي 2',
            phone='01299887766',
            current_stage=self.stage,
            broker=broker,
            created_by=self.admin_user
        )

        # 1. First Invoice
        inv1 = Invoice.objects.create(
            invoice_number='INV-B2-001',
            lead=lead,
            unit=self.unit1,
            unit_price=Decimal('1000000'),
            total_amount=Decimal('1000000'),
            status='active',
            created_by=self.admin_user
        )
        comm1 = BrokerCommission.objects.filter(broker=broker, invoice=inv1).first()
        assert comm1 is not None
        assert comm1.commission_amount == Decimal('30000')

        # 2. Second Invoice for same client -> Commission created as well!
        inv2 = Invoice.objects.create(
            invoice_number='INV-B2-002',
            lead=lead,
            unit=self.unit2,
            unit_price=Decimal('2000000'),
            total_amount=Decimal('2000000'),
            status='active',
            created_by=self.admin_user
        )
        comm2 = BrokerCommission.objects.filter(broker=broker, invoice=inv2).first()
        assert comm2 is not None
        assert comm2.commission_amount == Decimal('60000')

    def test_system_default_fallback_policy(self):
        """Test system default policy resolution and dynamic updates."""
        settings = SystemSettings.get_settings()
        settings.broker_commission_policy = 'first_deal_only'
        settings.save()

        broker = BrokerCompany.objects.create(
            name='بروكر افتراضي',
            contact_person='عادل إمام',
            phone='01055556666',
            commission_policy='system_default'
        )
        assert broker.get_effective_policy() == 'first_deal_only'
        assert broker.effective_policy_display_ar == 'البيعة الأولى فقط لكل عميل'

        # Update system default to all_deals
        settings.broker_commission_policy = 'all_deals'
        settings.save()
        assert broker.get_effective_policy() == 'all_deals'
        assert broker.effective_policy_display_ar == 'كافة بيعات العميل (مدى الحياة)'
