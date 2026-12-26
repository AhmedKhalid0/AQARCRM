"""
Client Portal & Post-Sales Test Suite
Comprehensive testing for client authentication, financial ledger,
construction progress, digital snagging, and customer service ticketing.
"""
import pytest
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth import get_user_model
from apps.accounts.models import Role, UserProfile
from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.payments.models import Invoice, Installment, PaymentPlanTemplate
from apps.client_portal.models import (
    ClientAccount, ClientOTP, ConstructionMilestone, HandoverSession, SnagItem, PostSaleTicket, TicketComment
)
from apps.client_portal.services import (
    ClientAuthService, HandoverService, PostSaleTicketService, ConstructionService
)

User = get_user_model()


@pytest.fixture(autouse=True)
def clear_otp_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def test_setup(db):
    """Sets up realistic database fixtures for client portal testing"""
    cs_role, _ = Role.objects.get_or_create(
        name='customer_service',
        defaults={'name_ar': 'خدمة عملاء وكول سنتر'}
    )
    staff_user = User.objects.create_user(
        username='engineer_ahmed',
        email='ahmed@aqar.com',
        password='Password123!',
        first_name='Ahmed',
        last_name='Hassan',
        is_staff=True,
    )
    UserProfile.objects.get_or_create(user=staff_user, defaults={'role': cs_role})

    stage = Stage.objects.create(
        name='Contract Signed',
        name_ar='تم التعاقد',
        order=1,
        is_won=True
    )

    project = Project.objects.create(
        name='برج النيل الفاخر',
        location='القاهرة الجديدة',
        developer='شركة النيل العقارية'
    )
    unit_type = UnitType.objects.create(name_ar='شقة سكنية', name='Apartment')
    unit_status = UnitStatus.objects.create(name_ar='مباعة', name='Sold')
    unit = Unit.objects.create(
        project=project,
        unit_number='A-101',
        unit_type=unit_type,
        status=unit_status,
        area=185,
        price=3500000
    )

    lead_a = Lead.objects.create(
        full_name='محمود المهدي',
        phone='01099887766',
        email='mahmoud@test.com',
        current_stage=stage
    )

    lead_b = Lead.objects.create(
        full_name='سارة خالد',
        phone='01011223344',
        email='sara@test.com',
        current_stage=stage
    )

    plan = PaymentPlanTemplate.objects.create(
        project=project,
        name='خطة 5 سنوات',
        name_ar='خطة 5 سنوات',
        down_payment_value=700000,
        num_installments=20
    )

    invoice_a = Invoice.objects.create(
        invoice_number='INV-2026-001',
        lead=lead_a,
        unit=unit,
        unit_price=3500000,
        total_amount=3500000,
        paid_amount=700000,
        payment_plan=plan,
        contract_date=timezone.now().date(),
        status='active'
    )

    # Add installments
    inst1 = Installment.objects.create(
        invoice=invoice_a,
        installment_number=1,
        label='مقدم حجز',
        due_date=timezone.now().date() - timezone.timedelta(days=30),
        amount=140000,
        paid_amount=140000,
        status='paid'
    )
    inst2 = Installment.objects.create(
        invoice=invoice_a,
        installment_number=2,
        label='قسط 1',
        due_date=timezone.now().date() + timezone.timedelta(days=60),
        amount=140000,
        paid_amount=0,
        status='pending'
    )

    # Client account for Lead A
    client_a = ClientAccount.objects.create(
        lead=lead_a,
        phone=lead_a.phone,
        email=lead_a.email,
        is_active=True
    )

    return {
        'staff_user': staff_user,
        'project': project,
        'unit': unit,
        'lead_a': lead_a,
        'lead_b': lead_b,
        'invoice_a': invoice_a,
        'client_a': client_a,
    }


@pytest.mark.django_db
class TestClientAuth:
    """Test OTP Generation, Verification and Session Login"""

    def test_send_and_verify_otp(self, test_setup):
        lead = test_setup['lead_a']
        
        # 1. Send OTP
        otp, error = ClientAuthService.send_login_otp(lead.phone)
        assert error is None
        assert otp is not None
        assert len(otp.code) == 6
        assert otp.is_valid is True

        # 2. Invalid code verification
        acc, error = ClientAuthService.verify_otp(lead.phone, '000000')
        assert acc is None
        assert "غير صحيح" in error

        # 3. Valid code verification
        acc, error = ClientAuthService.verify_otp(lead.phone, otp.code)
        assert error is None
        assert acc is not None
        assert acc.lead == lead
        assert acc.last_login is not None

    def test_unregistered_phone(self):
        otp, error = ClientAuthService.send_login_otp('01000000000')
        assert otp is None
        assert "غير مسجل" in error


@pytest.mark.django_db
class TestClientPortalViews:
    """Test Client-Facing Portal Views & Access Control"""

    def test_unauthenticated_redirect(self, client):
        url = reverse('client_portal:portal_dashboard')
        resp = client.get(url)
        assert resp.status_code == 302
        assert '/portal/login/' in resp.url

    def test_portal_dashboard(self, client, test_setup):
        client_a = test_setup['client_a']
        
        # Set session
        session = client.session
        session['client_account_id'] = client_a.id
        session.save()

        url = reverse('client_portal:portal_dashboard')
        resp = client.get(url)
        assert resp.status_code == 200
        assert test_setup['lead_a'].full_name in resp.content.decode('utf-8')
        assert test_setup['invoice_a'].invoice_number in resp.content.decode('utf-8')

    def test_invoice_detail_view(self, client, test_setup):
        client_a = test_setup['client_a']
        session = client.session
        session['client_account_id'] = client_a.id
        session.save()

        url = reverse('client_portal:portal_invoice_detail', kwargs={'invoice_number': test_setup['invoice_a'].invoice_number})
        resp = client.get(url)
        assert resp.status_code == 200
        assert "INV-2026-001" in resp.content.decode('utf-8')

    def test_construction_milestones_view(self, client, test_setup):
        project = test_setup['project']
        client_a = test_setup['client_a']
        
        # Create published milestone
        ConstructionMilestone.objects.create(
            project=project,
            title='انتهاء الأساسات الخرسانية',
            description='تم الانتهاء بنجاح من صب القواعد المسلحة',
            completion_percentage=25,
            is_published=True
        )

        session = client.session
        session['client_account_id'] = client_a.id
        session.save()

        url = reverse('client_portal:portal_construction', kwargs={'project_id': project.id})
        resp = client.get(url)
        assert resp.status_code == 200
        assert "انتهاء الأساسات الخرسانية" in resp.content.decode('utf-8')

    def test_handover_and_snagging_flow(self, client, test_setup):
        client_a = test_setup['client_a']
        invoice = test_setup['invoice_a']

        session = client.session
        session['client_account_id'] = client_a.id
        session.save()

        url = reverse('client_portal:portal_handover', kwargs={'invoice_number': invoice.invoice_number})
        resp = client.get(url)
        assert resp.status_code == 200

        # Post new snag item
        post_data = {
            'add_snag': '1',
            'category': 'paint',
            'location': 'غرفة النوم الرئيسية',
            'description': 'معالجة دهان الحائط الشرقي',
        }
        resp = client.post(url, post_data)
        assert resp.status_code == 302

        handover = HandoverSession.objects.get(invoice=invoice)
        assert handover.snag_items.count() == 1
        snag = handover.snag_items.first()
        assert snag.location == 'غرفة النوم الرئيسية'
        assert snag.status == 'open'

    def test_post_sale_ticket_creation_and_comment(self, client, test_setup):
        client_a = test_setup['client_a']
        session = client.session
        session['client_account_id'] = client_a.id
        session.save()

        # 1. Create Ticket
        url = reverse('client_portal:portal_tickets')
        post_data = {
            'ticket_type': 'clearance',
            'subject': 'طلب شهادة مخالصة مالية',
            'description': 'يرجى إصدار شهادة سداد عن الدفعة المقدمة',
            'priority': 'medium'
        }
        resp = client.post(url, post_data)
        assert resp.status_code == 302

        ticket = PostSaleTicket.objects.filter(client_account=client_a).first()
        assert ticket is not None
        assert ticket.ticket_type == 'clearance'
        assert ticket.status == 'open'

        # 2. Add Comment from Client
        detail_url = reverse('client_portal:portal_ticket_detail', kwargs={'ticket_number': ticket.ticket_number})
        comment_resp = client.post(detail_url, {'message': 'أرجو سرعة الرد وشكراً'})
        assert comment_resp.status_code == 302
        assert ticket.comments.count() == 1


@pytest.mark.django_db
class TestCRMStaffViews:
    """Test Internal CRM Staff Views for Milestones, Handovers, and Tickets"""

    def test_crm_milestone_create(self, client, test_setup):
        staff = test_setup['staff_user']
        client.force_login(staff)

        url = reverse('client_portal:crm_milestone_create')
        post_data = {
            'project': test_setup['project'].id,
            'title': 'أعمال الواجهات الخارجية',
            'description': 'بدء تركيب واجهات الألوميتال والزجاج',
            'completion_percentage': 60,
            'milestone_date': timezone.now().date(),
            'is_published': True
        }
        resp = client.post(url, post_data)
        assert resp.status_code == 302
        assert ConstructionMilestone.objects.filter(title='أعمال الواجهات الخارجية').exists()

    def test_crm_snag_resolve(self, client, test_setup):
        staff = test_setup['staff_user']
        client.force_login(staff)

        invoice = test_setup['invoice_a']
        session = HandoverService.get_or_create_session(invoice)
        snag = HandoverService.add_snag_item(
            session=session,
            category='plumbing',
            location='الحمام',
            description='تسريب خفيف في الصنبور'
        )

        resolve_url = reverse('client_portal:crm_snag_resolve', kwargs={'snag_id': snag.id})
        resp = client.post(resolve_url, {
            'status': 'resolved',
            'resolution_notes': 'تم تغيير قلب الصنبور واختبار الضغط بنجاح'
        })
        assert resp.status_code == 302

        snag.refresh_from_db()
        assert snag.status == 'resolved'
        assert "تغيير قلب الصنبور" in snag.resolution_notes

    def test_crm_ticket_reply(self, client, test_setup):
        staff = test_setup['staff_user']
        client.force_login(staff)

        client_a = test_setup['client_a']
        ticket = PostSaleTicketService.create_ticket(
            client_account=client_a,
            ticket_type='inquiry',
            subject='استفسار عن موعد المعاينة',
            description='متى موعد المعاينة المتوقع؟'
        )

        detail_url = reverse('client_portal:crm_ticket_detail', kwargs={'ticket_id': ticket.id})
        resp = client.post(detail_url, {
            'add_comment': '1',
            'message': 'أهلاً بك، الموعد المتوقع هو الأسبوع القادم.',
            'is_internal_note': ''
        })
        assert resp.status_code == 302

        ticket.refresh_from_db()
        assert ticket.status == 'waiting_client'
        assert ticket.comments.count() == 1
