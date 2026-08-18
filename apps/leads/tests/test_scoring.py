import pytest
from decimal import Decimal
from django.urls import reverse
from django.utils import timezone
from apps.leads.models import Lead, LeadSource
from apps.leads.scoring import calculate_lead_score, recalculate_all_leads
from apps.pipeline.models import Stage, LeadStageHistory
from apps.activities.models import Activity, ActivityType
from apps.client_requests.models import ClientRequest, RequestStatus
from apps.projects.models import Project, Unit, UnitType, UnitStatus


@pytest.mark.django_db
class TestLeadScoringEngine:
    """Comprehensive tests for Lead Quality Scoring & Tiers (عميل جاد، عميل مهتم، استفسار عام)."""

    def test_basic_inquiry_lead_score(self, admin_user):
        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        lead = Lead.objects.create(
            full_name='عميل استفسار',
            phone='01011110000',
            current_stage=stage,
            created_by=admin_user
        )
        score, tier, breakdown = calculate_lead_score(lead, save=True)
        assert score < 40
        assert tier == 'inquiry'
        assert lead.score_tier_display_ar == 'استفسار عام'
        assert lead.score_badge_icon == 'bi-chat-dots'

    def test_interested_lead_score(self, admin_user):
        stage = Stage.objects.create(name='Contacted', name_ar='تم التواصل والاهتمام', order=2)
        source = LeadSource.objects.create(name='Facebook', name_ar='فيسبوك')
        project = Project.objects.create(name='مشروع الياسمين', location='القاهرة الجديدة')
        ut = UnitType.objects.create(name='Apartment', name_ar='شقة')
        us = UnitStatus.objects.create(name='available', name_ar='متاح')
        Unit.objects.create(project=project, unit_number='U-1', unit_type=ut, status=us, area=150, price=3000000)

        lead = Lead.objects.create(
            full_name='عميل مهتم بالمشروع',
            phone='01022220000',
            email='interested@example.com',
            current_stage=stage,
            source=source,
            preferred_project=project,
            budget_max=Decimal('3500000'),
            created_by=admin_user
        )

        score, tier, breakdown = calculate_lead_score(lead, save=True)
        assert 40 <= score < 70
        assert tier == 'interested'
        assert lead.score_tier_display_ar == 'عميل مهتم'
        assert lead.score_badge_icon == 'bi-hourglass-split'

    def test_ready_high_potential_lead_score(self, admin_user):
        stage = Stage.objects.create(name='Negotiation', name_ar='مرحلة التفاوض', order=5)
        source = LeadSource.objects.create(name='Referral', name_ar='إحالة عميل سابق')
        project = Project.objects.create(name='كمبوند اللوتس', location='التجمع')
        ut = UnitType.objects.create(name='Villa', name_ar='فيلا')
        us = UnitStatus.objects.create(name='available', name_ar='متاح')
        Unit.objects.create(project=project, unit_number='V-10', unit_type=ut, status=us, area=300, price=8000000)

        lead = Lead.objects.create(
            full_name='عميل جاد للشراء',
            phone='01033330000',
            phone_alt='01133330000',
            email='ready@example.com',
            current_stage=stage,
            source=source,
            preferred_project=project,
            budget_min=Decimal('6000000'),
            budget_max=Decimal('9000000'),
            created_by=admin_user
        )

        # Add Site Visit activity
        act_type_visit = ActivityType.objects.create(name='Site Visit', name_ar='معاينة ميدانية')
        Activity.objects.create(
            lead=lead,
            activity_type=act_type_visit,
            title='معاينة الفيلا غداً',
            scheduled_at=timezone.now(),
            is_completed=True,
            outcome='العميل مهتم جداً ويرغب في التعاقد',
            created_by=admin_user
        )

        # Add Client Request
        req_status = RequestStatus.objects.create(name='negotiation', name_ar='تفاوض')
        ClientRequest.objects.create(lead=lead, status=req_status, preferred_project=project, created_by=admin_user)

        score, tier, breakdown = calculate_lead_score(lead, save=True)
        assert score >= 70
        assert tier == 'ready'
        assert lead.score_tier_display_ar == 'عميل جاد'
        assert lead.score_badge_icon == 'bi-bullseye'

    def test_signals_auto_recalculate(self, admin_user):
        stage1 = Stage.objects.create(name='S1', name_ar='جديد', order=1)
        stage2 = Stage.objects.create(name='S2', name_ar='تفاوض وحجز', order=5)
        lead = Lead.objects.create(full_name='عميل التحديث الآلي', phone='01044440000', current_stage=stage1, created_by=admin_user)
        initial_score = lead.score

        # Trigger stage change signal
        LeadStageHistory.objects.create(lead=lead, from_stage=stage1, to_stage=stage2, changed_by=admin_user)
        lead.current_stage = stage2
        lead.save()

        lead.refresh_from_db()
        assert lead.score >= initial_score

    def test_lead_list_tier_filters(self, auth_client, admin_user):
        stage = Stage.objects.create(name='St', name_ar='مرحلة', order=1)
        now = timezone.now()
        Lead.objects.create(full_name='L_Ready', phone='0101', current_stage=stage, score_tier='ready', score=85, last_scored_at=now, created_by=admin_user)
        Lead.objects.create(full_name='L_Interested', phone='0102', current_stage=stage, score_tier='interested', score=55, last_scored_at=now, created_by=admin_user)
        Lead.objects.create(full_name='L_Inquiry', phone='0103', current_stage=stage, score_tier='inquiry', score=20, last_scored_at=now, created_by=admin_user)

        # Filter: ready
        r_ready = auth_client.get(f"{reverse('lead_list')}?tier=ready")
        assert r_ready.status_code == 200
        assert len(r_ready.context['leads']) == 1
        assert r_ready.context['leads'][0].full_name == 'L_Ready'

        # Filter: interested
        r_int = auth_client.get(f"{reverse('lead_list')}?tier=interested")
        assert r_int.status_code == 200
        assert len(r_int.context['leads']) == 1
        assert r_int.context['leads'][0].full_name == 'L_Interested'

        # Filter: inquiry
        r_inq = auth_client.get(f"{reverse('lead_list')}?tier=inquiry")
        assert r_inq.status_code == 200
        assert len(r_inq.context['leads']) == 1
        assert r_inq.context['leads'][0].full_name == 'L_Inquiry'

    def test_recalculate_lead_score_endpoint(self, auth_client, admin_user):
        stage = Stage.objects.create(name='Stg', name_ar='مرحلة', order=1)
        lead = Lead.objects.create(full_name='L_Recalc', phone='01099990000', current_stage=stage, created_by=admin_user)

        # POST AJAX
        r_ajax = auth_client.post(
            reverse('lead_recalculate_score', kwargs={'pk': lead.pk}),
            HTTP_X_REQUESTED_WITH='XMLHttpRequest'
        )
        assert r_ajax.status_code == 200
        data = r_ajax.json()
        assert data['status'] == 'ok'
        assert 'score' in data
        assert 'tier' in data
        assert 'tier_ar' in data

    def test_recalculate_all_leads_helper(self, admin_user):
        stage = Stage.objects.create(name='StgAll', name_ar='مرحلة', order=1)
        Lead.objects.create(full_name='L1', phone='0101', current_stage=stage, created_by=admin_user)
        Lead.objects.create(full_name='L2', phone='0102', current_stage=stage, created_by=admin_user)

        count = recalculate_all_leads()
        assert count >= 2
