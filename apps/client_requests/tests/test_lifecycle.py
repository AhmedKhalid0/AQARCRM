import pytest
from decimal import Decimal
from django.urls import reverse
from django.contrib.auth.models import User
from apps.accounts.models import UserProfile, Role
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.projects.models import Project, Unit, UnitType, UnitStatus
from apps.client_requests.models import ClientRequest, RequestStatus, RequestUnitProposal
from apps.client_requests.services import (
    match_units_for_request,
    propose_unit,
    record_proposal_feedback,
    close_request_won,
    close_request_lost,
    generate_whatsapp_share_text,
)


@pytest.fixture
def setup_data(db):
    admin_role = Role.objects.create(name='admin', name_ar='مدير النظام')
    user = User.objects.create_user(username='agent1', password='password123', first_name='أحمد', last_name='خالد')
    UserProfile.objects.create(user=user, role=admin_role)

    stage_new = Stage.objects.create(name='New', name_ar='جديد', order=1, is_default=True)
    stage_won = Stage.objects.create(name='Won', name_ar='تعاقد', order=10, is_won=True)
    source = LeadSource.objects.create(name='facebook', name_ar='فيسبوك')

    lead = Lead.objects.create(
        full_name='محمد علي',
        phone='01012345678',
        assigned_to=user,
        current_stage=stage_new,
        source=source,
        budget_min=2000000,
        budget_max=4000000,
        preferred_bedrooms=3,
        preferred_area_min=120,
        preferred_area_max=180,
    )

    # Statuses
    st_new = RequestStatus.objects.create(name='new', name_ar='طلب جديد', color='#0d6efd', order=1)
    st_matched = RequestStatus.objects.create(name='matched', name_ar='تمت المطابقة', color='#0dcaf0', order=2)
    st_offered = RequestStatus.objects.create(name='offered', name_ar='تم تقديم العروض', color='#6f42c1', order=3)
    st_viewing = RequestStatus.objects.create(name='viewing', name_ar='معاينة مجدولة', color='#ffc107', order=4)
    st_neg = RequestStatus.objects.create(name='negotiation', name_ar='قيد التفاوض / حجز', color='#6610f2', order=5)
    st_won = RequestStatus.objects.create(name='won', name_ar='مكتمل - تم التعاقد', color='#198754', order=6)
    st_lost = RequestStatus.objects.create(name='lost', name_ar='مغلق - لم يتم الاتفاق', color='#6c757d', order=7)

    # Project & Units
    project = Project.objects.create(name='كمبوند النرجس', location='التجمع الخامس')
    status_avail = UnitStatus.objects.create(name='Available', name_ar='متاح', color='#198754')
    type_apt = UnitType.objects.create(name='Apartment', name_ar='شقة')

    unit_perfect = Unit.objects.create(
        project=project,
        unit_number='A-101',
        unit_type=type_apt,
        status=status_avail,
        price=Decimal('3000000'),
        area=150,
        bedrooms=3,
        is_active=True,
    )

    unit_other = Unit.objects.create(
        project=project,
        unit_number='B-202',
        unit_type=type_apt,
        status=status_avail,
        price=Decimal('9000000'),  # High budget
        area=300,
        bedrooms=5,
        is_active=True,
    )

    req = ClientRequest.objects.create(
        lead=lead,
        description='مطلوب شقة 3 غرف في التجمع ميزانية 2 إلى 4 مليون',
        preferred_unit_type=type_apt,
        budget_min=Decimal('2000000'),
        budget_max=Decimal('4000000'),
        preferred_area_min=Decimal('120'),
        preferred_area_max=Decimal('180'),
        preferred_bedrooms=3,
        preferred_location='التجمع',
        status=st_new,
        created_by=user,
    )

    return {
        'user': user,
        'lead': lead,
        'stage_new': stage_new,
        'stage_won': stage_won,
        'req': req,
        'unit_perfect': unit_perfect,
        'unit_other': unit_other,
        'st_new': st_new,
        'st_offered': st_offered,
        'st_viewing': st_viewing,
        'st_won': st_won,
        'st_lost': st_lost,
    }


@pytest.mark.django_db
def test_smart_matching_algorithm(setup_data):
    """Test smart matching calculates high score for matching units."""
    req = setup_data['req']
    unit_perfect = setup_data['unit_perfect']

    matches = match_units_for_request(req)
    assert len(matches) >= 1
    assert matches[0].pk == unit_perfect.pk
    assert matches[0].match_score >= 80
    assert len(matches[0].match_reasons) >= 3


@pytest.mark.django_db
def test_propose_unit_advances_status_to_offered(setup_data):
    """Proposing a unit should advance a new request to offered."""
    req = setup_data['req']
    unit = setup_data['unit_perfect']
    user = setup_data['user']

    proposal = propose_unit(req, unit, user, notes='وحدة مناسبة جداً للعميل')
    req.refresh_from_db()

    assert proposal.status == 'proposed'
    assert req.status.name == 'offered'
    assert req.proposals.count() == 1


@pytest.mark.django_db
def test_proposal_feedback_advances_status_to_viewing(setup_data):
    """When client feedback marks unit as viewed, request status advances to viewing."""
    req = setup_data['req']
    unit = setup_data['unit_perfect']
    user = setup_data['user']

    proposal = propose_unit(req, unit, user)
    record_proposal_feedback(proposal, 'viewed', 'العميل عاين الوحدة وأبدى إعجابه', user)

    req.refresh_from_db()
    proposal.refresh_from_db()

    assert proposal.status == 'viewed'
    assert req.status.name == 'viewing'


@pytest.mark.django_db
def test_close_request_won(setup_data):
    """Closing request as won updates request status, selected unit, and lead stage."""
    req = setup_data['req']
    unit = setup_data['unit_perfect']
    user = setup_data['user']
    lead = setup_data['lead']
    stage_won = setup_data['stage_won']

    close_request_won(req, unit, user, notes='تم الاتفاق والتعاقد')

    req.refresh_from_db()
    lead.refresh_from_db()

    assert req.is_closed_won is True
    assert req.status.name == 'won'
    assert req.selected_unit == unit
    assert req.closed_by == user
    assert req.closed_at is not None
    assert lead.current_stage == stage_won


@pytest.mark.django_db
def test_close_request_lost(setup_data):
    """Closing request as lost updates cancellation reason and status."""
    req = setup_data['req']
    user = setup_data['user']

    close_request_lost(req, 'عدم توفر ميزانية مناسبة', 'العميل قرر تأجيل الشراء', user)

    req.refresh_from_db()

    assert req.is_closed_lost is True
    assert req.status.name == 'lost'
    assert req.cancellation_reason == 'عدم توفر ميزانية مناسبة'
    assert req.closed_by == user
    assert req.closed_at is not None


@pytest.mark.django_db
def test_whatsapp_share_text_generation(setup_data):
    """Verify WhatsApp text is properly formatted with unit details."""
    req = setup_data['req']
    unit = setup_data['unit_perfect']

    text = generate_whatsapp_share_text(req, unit)
    assert req.lead.full_name in text
    assert unit.project.name in text
    assert unit.unit_number in text
