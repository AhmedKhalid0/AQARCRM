import pytest
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.cache import cache
from django.urls import reverse

from apps.projects.models import Project, UnitType, UnitStatus, Unit
from apps.leads.models import Lead, LeadSource
from apps.pipeline.models import Stage
from apps.ai_assistant.services.recommendation_engine import (
    calculate_lead_unit_match_score,
    recommend_units_for_lead,
    recommend_leads_for_unit,
    generate_ai_whatsapp_pitch,
    _format_phone_for_whatsapp,
)


@pytest.fixture(autouse=True)
def clear_test_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def test_setup(db):
    user = User.objects.create_user(username='sales_rep', password='password123', is_staff=True)
    stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
    source = LeadSource.objects.create(name='FB', name_ar='فيسبوك')

    project = Project.objects.create(name='Compound Lotus', location='التجمع الخامس')
    unit_type_apt = UnitType.objects.create(name='Apartment', name_ar='شقة سكنية')
    unit_type_villa = UnitType.objects.create(name='Villa', name_ar='فيلا مستقلة')
    
    status_avail = UnitStatus.objects.create(name='Available', name_ar='متاح', color='#10b981')
    status_sold = UnitStatus.objects.create(name='Sold', name_ar='مباع', color='#ef4444')

    # Units
    unit1 = Unit.objects.create(
        project=project,
        unit_number='U-101',
        unit_type=unit_type_apt,
        status=status_avail,
        area=Decimal('150.00'),
        price=Decimal('3000000'),
        bedrooms=3,
        bathrooms=2,
        floor='2',
        view='حديقة لاندسكيب',
        is_active=True
    )

    unit2 = Unit.objects.create(
        project=project,
        unit_number='V-201',
        unit_type=unit_type_villa,
        status=status_avail,
        area=Decimal('350.00'),
        price=Decimal('8500000'),
        bedrooms=5,
        bathrooms=4,
        floor='أرضي وأول',
        view='بحيرات',
        is_resale=True,
        over_price=Decimal('50000'),
        is_active=True
    )

    unit_sold = Unit.objects.create(
        project=project,
        unit_number='U-999',
        unit_type=unit_type_apt,
        status=status_sold,
        area=Decimal('120.00'),
        price=Decimal('2500000'),
        is_active=True
    )

    # Leads
    lead_apt = Lead.objects.create(
        full_name='أحمد المنشاوي',
        phone='01012345678',
        assigned_to=user,
        current_stage=stage,
        source=source,
        budget_min=Decimal('2500000'),
        budget_max=Decimal('3500000'),
        preferred_project=project,
        preferred_unit_type=unit_type_apt,
        preferred_area_min=Decimal('130'),
        preferred_area_max=Decimal('170'),
        preferred_bedrooms=3,
        preferred_location='التجمع الخامس',
        notes='مهتم جداً بشقة 3 غرف في اللوتس'
    )

    lead_villa = Lead.objects.create(
        full_name='طارق الشناوي',
        phone='01198765432',
        assigned_to=user,
        current_stage=stage,
        source=source,
        budget_min=Decimal('7000000'),
        budget_max=Decimal('9000000'),
        preferred_project=project,
        preferred_unit_type=unit_type_villa,
        preferred_bedrooms=5,
        notes='يبحث عن فيلا ريسيل فورية'
    )

    return {
        'user': user,
        'project': project,
        'unit_type_apt': unit_type_apt,
        'unit_type_villa': unit_type_villa,
        'unit1': unit1,
        'unit2': unit2,
        'unit_sold': unit_sold,
        'lead_apt': lead_apt,
        'lead_villa': lead_villa,
    }


def test_format_phone_for_whatsapp():
    assert _format_phone_for_whatsapp('01012345678') == '201012345678'
    assert _format_phone_for_whatsapp('+201012345678') == '201012345678'
    assert _format_phone_for_whatsapp('') == ''


def test_calculate_lead_unit_match_score_high_match(test_setup):
    lead = test_setup['lead_apt']
    unit = test_setup['unit1']

    match_info = calculate_lead_unit_match_score(lead, unit)
    assert match_info['score'] >= 85
    assert match_info['is_high_match'] is True
    assert any('المشروع' in r or 'اللوتس' in r for r in match_info['reasons'])
    assert any('شقة سكنية' in r for r in match_info['reasons'])


def test_calculate_lead_unit_match_score_mismatch(test_setup):
    lead = test_setup['lead_apt']
    unit_villa = test_setup['unit2']

    match_info = calculate_lead_unit_match_score(lead, unit_villa)
    # Apartment lead looking at 8.5M villa
    assert match_info['score'] < 70
    assert match_info['is_high_match'] is False


def test_recommend_units_for_lead(test_setup):
    lead = test_setup['lead_apt']
    recs = recommend_units_for_lead(lead, limit=5)

    assert len(recs) >= 1
    # Top recommended unit should be unit1 (Apartment in Lotus matching budget)
    top_rec = recs[0]
    assert top_rec['unit'].id == test_setup['unit1'].id
    assert top_rec['score'] >= 80

    # Test cache hit
    cached_recs = recommend_units_for_lead(lead, limit=5)
    assert len(cached_recs) == len(recs)


def test_recommend_leads_for_unit_reverse_match(test_setup):
    unit_villa = test_setup['unit2']
    matched = recommend_leads_for_unit(unit_villa, limit=5)

    assert len(matched) >= 1
    # Top lead for the villa should be lead_villa
    top_lead_match = matched[0]
    assert top_lead_match['lead'].id == test_setup['lead_villa'].id
    assert top_lead_match['score'] >= 80


def test_generate_ai_whatsapp_pitch(test_setup):
    lead = test_setup['lead_apt']
    unit = test_setup['unit1']

    pitch = generate_ai_whatsapp_pitch(lead, unit)
    assert 'pitch_text' in pitch
    assert 'whatsapp_url' in pitch
    assert '201012345678' in pitch['whatsapp_url']
    assert lead.full_name in pitch['pitch_text'] or 'أحمد' in pitch['pitch_text']


def test_ai_lead_recommendations_view(client, test_setup):
    client.force_login(test_setup['user'])
    url = reverse('ai_assistant:lead_recommendations', kwargs={'lead_id': test_setup['lead_apt'].id})

    response = client.get(url)
    assert response.status_code == 200
    assert 'ترشيحات الوحدات المتوافقة ذكياً' in response.content.decode('utf-8')
    assert 'U-101' in response.content.decode('utf-8')


def test_ai_unit_buyers_match_view(client, test_setup):
    client.force_login(test_setup['user'])
    url = reverse('ai_assistant:unit_buyers_match', kwargs={'unit_id': test_setup['unit2'].id})

    response = client.get(url)
    assert response.status_code == 200
    assert 'المشترون والعملاء المحتملون لهذه الوحدة' in response.content.decode('utf-8')
    assert 'طارق الشناوي' in response.content.decode('utf-8')


def test_ai_generate_pitch_view(client, test_setup):
    client.force_login(test_setup['user'])
    url = reverse('ai_assistant:generate_pitch')

    # Test modal HTML response
    response = client.get(f"{url}?lead_id={test_setup['lead_apt'].id}&unit_id={test_setup['unit1'].id}&modal=1")
    assert response.status_code == 200
    assert 'aiPitchTextarea' in response.content.decode('utf-8')
    assert 'إرسال عبر WhatsApp' in response.content.decode('utf-8')

    # Test JSON response
    res_json = client.get(f"{url}?lead_id={test_setup['lead_apt'].id}&unit_id={test_setup['unit1'].id}")
    assert res_json.status_code == 200
    data = res_json.json()
    assert 'pitch_text' in data
    assert 'whatsapp_url' in data
