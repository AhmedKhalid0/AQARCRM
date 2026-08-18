import pytest
from decimal import Decimal
from django.contrib.auth.models import User
from apps.brokers.models import BrokerCompany, BrokerCommission
from apps.projects.models import Project, UnitType, Unit
from apps.pipeline.models import Stage
from apps.leads.models import Lead, LeadSource
from apps.payments.models import Invoice


@pytest.mark.django_db
class TestBrokerModels:
    def test_broker_company_creation(self):
        broker = BrokerCompany.objects.create(
            name='رواد العقار للاستشارات',
            contact_person='أحمد الشناوي',
            phone='01099887766',
            default_commission_rate=Decimal('2.50')
        )
        assert broker.pk is not None
        assert broker.access_token is not None
        assert str(broker) == 'رواد العقار للاستشارات (أحمد الشناوي)'
        assert broker.total_sales_volume == Decimal('0')
        assert broker.deals_count == 0

    def test_broker_commission_creation(self):
        user = User.objects.create_user(username='admin_test', is_staff=True)
        proj = Project.objects.create(name='ميفيدا', developer='إعمار')
        utype = UnitType.objects.create(name='villa', name_ar='فيلا')
        from apps.projects.models import UnitStatus
        status = UnitStatus.objects.create(name='Available', name_ar='متاحة')
        unit = Unit.objects.create(unit_number='V-10', project=proj, unit_type=utype, status=status, area=Decimal('250.0'), price=Decimal('10000000'))
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        
        broker = BrokerCompany.objects.create(
            name='الصفوة العقارية',
            contact_person='كريم فتحي',
            phone='01122334455',
            default_commission_rate=Decimal('2.00')
        )

        lead = Lead.objects.create(
            full_name='يوسف علي',
            phone='01234567890',
            broker=broker,
            current_stage=stage
        )

        invoice = Invoice.objects.create(
            invoice_number='INV-TEST-001',
            lead=lead,
            unit=unit,
            unit_price=Decimal('10000000'),
            total_amount=Decimal('10000000'),
            status='active'
        )

        comm = BrokerCommission.objects.filter(broker=broker, invoice=invoice).first()
        if not comm:
            comm = BrokerCommission.objects.create(
                broker=broker,
                invoice=invoice,
                deal_amount=Decimal('10000000'),
                commission_rate=Decimal('2.00'),
                commission_amount=Decimal('200000'),
                status='pending'
            )

        assert comm.pk is not None
        assert comm.status == 'pending'
        assert broker.deals_count == 1
        assert broker.total_sales_volume == Decimal('10000000')
