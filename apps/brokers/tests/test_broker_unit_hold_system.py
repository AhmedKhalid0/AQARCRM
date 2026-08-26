import pytest
from decimal import Decimal
from django.utils import timezone
from django.contrib.auth.models import User
from django.urls import reverse
from apps.brokers.models import BrokerCompany, BrokerEmployee, BrokerUnitHold
from apps.brokers.services import create_broker_unit_hold, check_and_expire_broker_holds
from apps.projects.models import Project, UnitType, Unit, UnitStatus
from apps.leads.models import Lead


@pytest.fixture
def hold_setup(db):
    project = Project.objects.create(name='مشروع الياسمين سيتي', developer='شركة التطوير')
    broker = BrokerCompany.objects.create(
        name='شركة سيتي بروكرز',
        contact_person='عمرو دياب',
        phone='01055556666',
        can_hold_units=True,
        default_hold_duration_hours=48,
        max_active_holds_per_agent=2
    )

    user = User.objects.create_user(username='broker_agent_mostafa', password='password123')
    agent = BrokerEmployee.objects.create(
        broker=broker,
        user=user,
        full_name='مصطفى قمر',
        phone='01199887766',
        role='broker_agent',
        is_active=True
    )

    utype = UnitType.objects.create(name='Penthouse', name_ar='بنتهاوس')
    avail_status = UnitStatus.objects.create(name='Available', name_ar='متاحة')
    res_status = UnitStatus.objects.create(name='Reserved', name_ar='محجوزة')

    unit1 = Unit.objects.create(unit_number='P-301', project=project, unit_type=utype, status=avail_status, price=Decimal('7000000'), area=220)
    unit2 = Unit.objects.create(unit_number='P-302', project=project, unit_type=utype, status=avail_status, price=Decimal('7500000'), area=230)
    unit3 = Unit.objects.create(unit_number='P-303', project=project, unit_type=utype, status=avail_status, price=Decimal('8000000'), area=240)

    return {
        'broker': broker,
        'agent': agent,
        'unit1': unit1,
        'unit2': unit2,
        'unit3': unit3,
    }


@pytest.mark.django_db
class TestBrokerUnitHoldSystem:
    def test_unit_hold_creation_and_lock(self, hold_setup):
        unit1 = hold_setup['unit1']
        agent = hold_setup['agent']

        hold, error = create_broker_unit_hold(
            unit=unit1,
            broker_employee=agent,
            client_name='أشرف عبد الباقي',
            client_phone='01222223333',
            client_national_id='29001010101010',
            notes='حجز مؤقت لمدة 48 ساعة حتى معاينة الموقع'
        )

        assert error is None
        assert hold is not None
        assert hold.status == 'active'
        assert hold.is_active is True
        assert hold.hold_duration_hours == 48
        assert hold.remaining_seconds > 0

        # Verify unit status is now Reserved and locked
        unit1.refresh_from_db()
        assert unit1.status.name == 'Reserved'
        assert unit1.client is not None
        assert unit1.client.phone == '01222223333'
        assert unit1.reserved_by == agent.user

    def test_max_active_holds_limit(self, hold_setup):
        agent = hold_setup['agent']
        unit1 = hold_setup['unit1']
        unit2 = hold_setup['unit2']
        unit3 = hold_setup['unit3']

        # Hold 1
        h1, err1 = create_broker_unit_hold(unit1, agent, 'عميل 1', '0101010101')
        assert err1 is None

        # Hold 2 (Limit is 2)
        h2, err2 = create_broker_unit_hold(unit2, agent, 'عميل 2', '0102020202')
        assert err2 is None

        # Hold 3 (Should fail because max limit is reached)
        h3, err3 = create_broker_unit_hold(unit3, agent, 'عميل 3', '0103030303')
        assert h3 is None
        assert 'تجاوزت الحد الأقصى' in err3

    def test_manual_release_and_auto_expiry(self, hold_setup):
        agent = hold_setup['agent']
        unit1 = hold_setup['unit1']

        hold, err = create_broker_unit_hold(unit1, agent, 'عميل للتجربة', '01099998888')
        assert hold is not None

        # Simulate expiration
        hold.hold_expires_at = timezone.now() - timezone.timedelta(minutes=5)
        hold.save(update_fields=['hold_expires_at'])

        # Run expiry service
        expired_count = check_and_expire_broker_holds()
        assert expired_count == 1

        hold.refresh_from_db()
        assert hold.status == 'expired'

        unit1.refresh_from_db()
        assert unit1.status.name == 'Available'
        assert unit1.client is None

    def test_portal_hold_and_release_views(self, client, hold_setup):
        agent = hold_setup['agent']
        unit1 = hold_setup['unit1']
        client.force_login(agent.user)

        # Hold unit via Portal Post
        hold_res = client.post(reverse('broker_portal_unit_hold', args=[unit1.pk]), {
            'client_name': 'سيد زيان',
            'client_phone': '01144332211',
            'notes': 'تجميد فوري'
        })
        assert hold_res.status_code == 302
        assert hold_res.url == reverse('broker_portal_holds')

        hold = BrokerUnitHold.objects.filter(client_phone='01144332211').first()
        assert hold is not None
        assert hold.is_active is True

        # Release unit via Portal Post
        rel_res = client.post(reverse('broker_portal_hold_release', args=[hold.pk]))
        assert rel_res.status_code == 302
        hold.refresh_from_db()
        assert hold.status == 'cancelled_by_broker'

        unit1.refresh_from_db()
        assert unit1.status.name == 'Available'
