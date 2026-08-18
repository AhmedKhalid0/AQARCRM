import pytest
from decimal import Decimal
from django.contrib.auth.models import User
from django.urls import reverse
from apps.accounts.models import UserProfile, Role
from apps.brokers.models import BrokerCompany, BrokerCommission
from apps.projects.models import Project, UnitType, Unit, UnitStatus
from apps.pipeline.models import Stage
from apps.leads.models import Lead
from apps.payments.models import Invoice


@pytest.fixture
def admin_user(db):
    admin_role, _ = Role.objects.get_or_create(name='admin', defaults={'name_ar': 'مدير النظام'})
    user = User.objects.create_superuser(username='admin_user', password='password', is_staff=True)
    admin_profile, _ = UserProfile.objects.get_or_create(user=user, defaults={'role': admin_role})
    admin_profile.role = admin_role
    admin_profile.save()
    return user


@pytest.fixture
def broker(db):
    return BrokerCompany.objects.create(
        name='شركة النخبة للوساطة',
        contact_person='م. هاني شاكر',
        phone='01011223344',
        default_commission_rate=Decimal('2.50')
    )


@pytest.mark.django_db
class TestBrokerViews:
    def test_broker_list_view_as_admin(self, client, admin_user, broker):
        client.force_login(admin_user)
        response = client.get(reverse('broker_list'))
        assert response.status_code == 200
        assert 'شركة النخبة للوساطة' in response.content.decode('utf-8')

    def test_broker_create_view(self, client, admin_user):
        client.force_login(admin_user)
        response = client.post(reverse('broker_create'), {
            'name': 'شركة الأهرام للتسويق العقاري',
            'contact_person': 'طارق شوقي',
            'phone': '01055554444',
            'default_commission_rate': '3.00',
            'is_active': True,
        })
        assert response.status_code == 302
        assert BrokerCompany.objects.filter(name='شركة الأهرام للتسويق العقاري').exists()

    def test_broker_detail_view(self, client, admin_user, broker):
        client.force_login(admin_user)
        response = client.get(reverse('broker_detail', args=[broker.pk]))
        assert response.status_code == 200
        assert broker.name in response.content.decode('utf-8')

    def test_broker_public_portal_view(self, client, broker):
        # Create available and unavailable units
        proj = Project.objects.create(name='بادية', developer='بالم هيلز')
        utype = UnitType.objects.create(name='apartment', name_ar='شقة')
        avail_status = UnitStatus.objects.create(name='Available', name_ar='متاحة')
        sold_status = UnitStatus.objects.create(name='Sold', name_ar='مباعة')

        Unit.objects.create(unit_number='A-101', project=proj, unit_type=utype, area=Decimal('120.0'), price=Decimal('4500000'), status=avail_status)
        Unit.objects.create(unit_number='B-202', project=proj, unit_type=utype, area=Decimal('180.0'), price=Decimal('6000000'), status=sold_status)

        # Public access with broker token without login
        url = reverse('broker_public_portal', args=[broker.access_token])
        response = client.get(url)
        assert response.status_code == 200
        content = response.content.decode('utf-8')
        assert 'A-101' in content
        assert 'B-202' not in content
        assert broker.name in content

    def test_broker_submit_lead_view(self, client, broker):
        Stage.objects.create(name='New', name_ar='جديد', order=1)
        url = reverse('broker_submit_lead', args=[broker.access_token])
        response = client.post(url, {
            'full_name': 'عميل محال جديد',
            'phone': '01009900990',
            'email': 'referral@example.com',
            'notes': 'مهتم بدفع 20% كاش',
        })
        assert response.status_code == 302
        new_lead = Lead.objects.filter(phone='01009900990').first()
        assert new_lead is not None
        assert new_lead.broker == broker
        assert new_lead.full_name == 'عميل محال جديد'

    def test_broker_commission_approval_and_payment(self, client, admin_user, broker):
        proj = Project.objects.create(name='فيليت', developer='سوديك')
        utype = UnitType.objects.create(name='twinhouse', name_ar='توين هاوس')
        status = UnitStatus.objects.create(name='Sold_BRK', name_ar='مباعة')
        unit = Unit.objects.create(unit_number='TH-05', project=proj, unit_type=utype, status=status, area=Decimal('220.0'), price=Decimal('12000000'))
        stage = Stage.objects.create(name='Closed Won', name_ar='مغلقة بنجاح', order=10)
        
        lead = Lead.objects.create(full_name='طارق الشريف', phone='01155443322', broker=broker, current_stage=stage)
        invoice = Invoice.objects.create(invoice_number='INV-COMM-BRK', lead=lead, unit=unit, unit_price=Decimal('12000000'), total_amount=Decimal('12000000'), status='active')

        # Check signal generated broker commission
        comm = BrokerCommission.objects.filter(broker=broker, invoice=invoice).first()
        assert comm is not None
        assert comm.status == 'pending'
        assert comm.commission_amount == Decimal('300000') # 2.5% of 12M

        # Approve
        client.force_login(admin_user)
        app_res = client.post(reverse('approve_broker_commission', args=[comm.pk]))
        assert app_res.status_code == 302
        comm.refresh_from_db()
        assert comm.status == 'approved'

        # Pay
        pay_res = client.post(reverse('pay_broker_commission', args=[comm.pk]), {
            'payment_reference': 'CHQ-889977',
            'notes': 'تم التحويل لحساب الشركة بالبنك التجاري الدولي'
        })
        assert pay_res.status_code == 302
        comm.refresh_from_db()
        assert comm.status == 'paid'
        assert comm.payment_reference == 'CHQ-889977'
