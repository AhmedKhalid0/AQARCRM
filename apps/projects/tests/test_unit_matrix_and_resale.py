"""
Tests for Interactive Unit Matrix and Resale System.
"""
import pytest
from decimal import Decimal
from django.urls import reverse
from django.contrib.auth.models import User
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.accounts.models import Role, UserProfile


@pytest.fixture
def test_setup(db):
    role_agent, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})
    role_mgr, _ = Role.objects.get_or_create(name='sales_manager', defaults={'name_ar': 'مدير مبيعات'})

    user = User.objects.create_user(username='sales_rep', password='password123')
    UserProfile.objects.create(user=user, role=role_agent)

    manager = User.objects.create_user(username='sales_mgr', password='password123')
    UserProfile.objects.create(user=manager, role=role_mgr)

    status_avail = UnitStatus.objects.create(name='Available', name_ar='متاح', color='#10b981', order=1)
    status_res = UnitStatus.objects.create(name='Reserved', name_ar='محجوز', color='#f59e0b', order=2)
    status_sold = UnitStatus.objects.create(name='Sold', name_ar='مباع', color='#ef4444', order=3)

    unit_type = UnitType.objects.create(name='Apartment', name_ar='شقة')

    project = Project.objects.create(
        name='كمبوند زهرة التجمع',
        location='القاهرة الجديدة',
        created_by=manager
    )

    stage = Stage.objects.create(name='متابعة أولية', order=1)
    client = Lead.objects.create(
        full_name='أحمد المنشاوي',
        phone='01011223344',
        current_stage=stage,
        assigned_to=user
    )

    unit1 = Unit.objects.create(
        project=project,
        unit_number='A-101',
        building='عمارة A1',
        floor='الطابق الأول',
        unit_type=unit_type,
        status=status_avail,
        area=Decimal('150.00'),
        price=Decimal('3000000')
    )

    unit2 = Unit.objects.create(
        project=project,
        unit_number='A-201',
        building='عمارة A1',
        floor='الطابق الثاني',
        unit_type=unit_type,
        status=status_sold,
        area=Decimal('180.00'),
        price=Decimal('3800000'),
        client=client
    )

    return {
        'user': user,
        'manager': manager,
        'project': project,
        'client': client,
        'unit1': unit1,
        'unit2': unit2,
        'status_avail': status_avail,
        'status_res': status_res,
        'status_sold': status_sold,
        'unit_type': unit_type,
    }


@pytest.mark.django_db
class TestUnitMatrixAndResale:
    def test_unit_resale_computed_properties(self, test_setup):
        """Test computed financial fields and auto contract extraction for Resale units."""
        unit = test_setup['unit2']
        client_lead = test_setup['client']

        # 1. From linked client
        data = unit.auto_resale_data
        assert data['owner_name'] == client_lead.full_name
        assert data['owner_phone'] == client_lead.phone
        assert data['orig_price'] == Decimal('3800000')

        # 2. From contract (Invoice)
        from apps.payments.models import Invoice
        invoice = Invoice.objects.create(
            invoice_number='INV-2026-99',
            lead=client_lead,
            unit=unit,
            unit_price=Decimal('3800000'),
            total_amount=Decimal('4000000'),
            paid_amount=Decimal('1500000'),
            status='active'
        )
        data = unit.auto_resale_data
        assert data['owner_name'] == client_lead.full_name
        assert data['orig_price'] == Decimal('4000000')
        assert data['paid'] == Decimal('1500000')
        assert data['remaining'] == Decimal('2500000')

        unit.is_resale = True
        unit.paid_amount_to_developer = Decimal('1200000')
        unit.over_price = Decimal('300000')
        unit.remaining_installments_amount = Decimal('2000000')
        unit.save()

        assert unit.total_resale_required_cash == Decimal('1500000')
        assert unit.total_resale_price == Decimal('3500000')

    def test_unit_convert_to_resale_view(self, client, test_setup):
        """Test converting a sold unit into a Resale listing."""
        client.login(username='sales_rep', password='password123')
        unit = test_setup['unit2']

        resale_data = {
            'resale_owner_name': 'محمد عبد العزيز',
            'resale_owner_phone': '01234567890',
            'original_contract_price': '3800000',
            'paid_amount_to_developer': '1500000',
            'over_price': '400000',
            'remaining_installments_amount': '2300000',
            'maintenance_deposit_status': 'paid',
            'commission_amount': '90000',
        }

        url = reverse('unit_convert_to_resale', kwargs={'pk': unit.pk})
        response = client.post(url, data=resale_data, follow=True)
        assert response.status_code == 200

        unit.refresh_from_db()
        assert unit.is_resale is True
        assert unit.resale_owner_name == 'محمد عبد العزيز'
        assert unit.status.name == 'Available'
        assert unit.over_price == Decimal('400000')
        assert unit.price == Decimal('4200000')  # 1.5M paid + 400k over + 2.3M rem

    def test_quick_reserve_unit_view(self, client, test_setup):
        """Test quick reservation of a unit for a lead."""
        client.login(username='sales_rep', password='password123')
        unit = test_setup['unit1']
        lead = test_setup['client']

        reserve_data = {
            'client': lead.pk,
            'reservation_deposit': '50000',
            'reservation_days': '10',
            'notes': 'تم دفع جدية الحجز بشيك رقم 1024',
        }

        url = reverse('quick_reserve_unit', kwargs={'pk': unit.pk})
        response = client.post(url, data=reserve_data, follow=True)
        assert response.status_code == 200

        unit.refresh_from_db()
        assert unit.status.name == 'Reserved'
        assert unit.client == lead
        assert unit.reservation_deposit == Decimal('50000')
        assert unit.reservation_expires_at is not None
        assert unit.reserved_by == test_setup['user']

    def test_cancel_reservation_view(self, client, test_setup):
        """Test cancelling a unit reservation."""
        client.login(username='sales_rep', password='password123')
        unit = test_setup['unit1']
        unit.status = test_setup['status_res']
        unit.client = test_setup['client']
        unit.reservation_deposit = Decimal('50000')
        unit.save()

        url = reverse('unit_cancel_reservation', kwargs={'pk': unit.pk})
        response = client.post(url, follow=True)
        assert response.status_code == 200

        unit.refresh_from_db()
        assert unit.status.name == 'Available'
        assert unit.client is None
        assert unit.reservation_deposit is None

    def test_project_detail_matrix_grouping(self, client, test_setup):
        """Test that project_detail_view renders buildings matrix correctly."""
        client.login(username='sales_rep', password='password123')
        project = test_setup['project']

        url = reverse('project_detail', kwargs={'pk': project.pk})
        response = client.get(url)
        assert response.status_code == 200

        matrix = response.context['buildings_matrix']
        assert 'عمارة A1' in matrix
        assert 'الطابق الأول' in matrix['عمارة A1']
        assert 'الطابق الثاني' in matrix['عمارة A1']
        assert len(matrix['عمارة A1']['الطابق الأول']) == 1

    def test_unit_list_resale_filtering(self, client, test_setup):
        """Test filtering units by is_resale in unit_list_view."""
        client.login(username='sales_rep', password='password123')
        unit2 = test_setup['unit2']
        unit2.is_resale = True
        unit2.save()

        url = reverse('unit_list') + '?is_resale=1'
        response = client.get(url)
        assert response.status_code == 200
        assert len(response.context['units']) == 1
        assert response.context['resale_count'] == 1

    def test_unit_sync_resale_from_contract(self, client, test_setup):
        """Test syncing paid and remaining amounts from updated contract."""
        client.login(username='sales_rep', password='password123')
        unit = test_setup['unit2']
        unit.is_resale = True
        unit.over_price = Decimal('200000')
        unit.save()

        from apps.payments.models import Invoice
        invoice = Invoice.objects.create(
            invoice_number='INV-SYNC-01',
            lead=test_setup['client'],
            unit=unit,
            unit_price=Decimal('3800000'),
            total_amount=Decimal('3800000'),
            paid_amount=Decimal('2000000'),
            status='active'
        )

        url = reverse('unit_sync_resale_from_contract', kwargs={'pk': unit.pk})
        response = client.get(url, follow=True)
        assert response.status_code == 200

        unit.refresh_from_db()
        assert unit.paid_amount_to_developer == Decimal('2000000')
        assert unit.remaining_installments_amount == Decimal('1800000')
        assert unit.price == Decimal('4000000')  # 2M + 200k over + 1.8M rem

    def test_unit_cancel_resale_view(self, client, test_setup):
        """Test cancelling resale listing and returning unit to Sold."""
        client.login(username='sales_rep', password='password123')
        unit = test_setup['unit2']
        unit.is_resale = True
        unit.save()

        url = reverse('unit_cancel_resale', kwargs={'pk': unit.pk})
        response = client.post(url, follow=True)
        assert response.status_code == 200

        unit.refresh_from_db()
        assert unit.is_resale is False
        assert unit.status.name == 'Sold'
