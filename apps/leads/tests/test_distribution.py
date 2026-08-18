import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from apps.accounts.models import Role, UserProfile
from apps.leads.models import Lead
from apps.pipeline.models import Stage
from apps.projects.models import Project
from apps.settings_app.models import SystemSettings
from apps.leads.distribution import (
    auto_assign_lead,
    distribute_unassigned_leads,
    _pick_by_round_robin,
    _pick_by_workload,
    _pick_by_project_match,
    _pick_by_score_tier,
)


@pytest.fixture
def sales_team(db):
    """Create 3 active sales agents with UserProfile and sales_agent role."""
    role, _ = Role.objects.get_or_create(name='sales_agent', defaults={'name_ar': 'مسؤول مبيعات'})
    agents = []
    for i in range(1, 4):
        user, _ = User.objects.get_or_create(
            username=f'agent_{i}',
            defaults={'first_name': f'بائع {i}', 'is_active': True}
        )
        UserProfile.objects.update_or_create(user=user, defaults={'role': role})
        agents.append(user)
    return agents


@pytest.mark.django_db
class TestLeadDistributionEngine:
    """Comprehensive tests for all lead distribution strategies & daily caps."""

    def test_workload_balancing_strategy(self, sales_team, admin_user):
        settings = SystemSettings.get_settings()
        settings.auto_distribute_leads = True
        settings.distribution_strategy = 'workload'
        settings.save()

        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        agent1, agent2, agent3 = sales_team

        # Give agent1 2 leads, agent2 1 lead, agent3 0 leads
        Lead.objects.create(full_name='L1', phone='1', current_stage=stage, assigned_to=agent1, created_by=admin_user)
        Lead.objects.create(full_name='L2', phone='2', current_stage=stage, assigned_to=agent1, created_by=admin_user)
        Lead.objects.create(full_name='L3', phone='3', current_stage=stage, assigned_to=agent2, created_by=admin_user)

        # New lead should go to agent3 (least busy)
        new_lead = Lead.objects.create(full_name='New_Lead', phone='4', current_stage=stage, created_by=admin_user)
        assigned = auto_assign_lead(new_lead)
        assert assigned == agent3
        new_lead.refresh_from_db()
        assert new_lead.assigned_to == agent3

    def test_round_robin_strategy(self, sales_team, admin_user):
        settings = SystemSettings.get_settings()
        settings.auto_distribute_leads = True
        settings.distribution_strategy = 'round_robin'
        settings.save()

        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        agent1, agent2, agent3 = sales_team

        l1 = Lead.objects.create(full_name='RR1', phone='101', current_stage=stage, created_by=admin_user)
        l2 = Lead.objects.create(full_name='RR2', phone='102', current_stage=stage, created_by=admin_user)
        l3 = Lead.objects.create(full_name='RR3', phone='103', current_stage=stage, created_by=admin_user)
        l4 = Lead.objects.create(full_name='RR4', phone='104', current_stage=stage, created_by=admin_user)

        a1 = auto_assign_lead(l1)
        a2 = auto_assign_lead(l2)
        a3 = auto_assign_lead(l3)
        a4 = auto_assign_lead(l4)

        assert a1 == agent1
        assert a2 == agent2
        assert a3 == agent3
        assert a4 == agent1  # Rotates back to first agent

    def test_project_match_strategy(self, sales_team, admin_user):
        settings = SystemSettings.get_settings()
        settings.auto_distribute_leads = True
        settings.distribution_strategy = 'project_match'
        settings.save()

        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        proj_lotus = Project.objects.create(name='كمبوند اللوتس')
        agent1, agent2, agent3 = sales_team

        # Make agent2 the specialist of Lotus project
        Lead.objects.create(full_name='OldL', phone='201', current_stage=stage, assigned_to=agent2, preferred_project=proj_lotus, created_by=admin_user)

        new_lead = Lead.objects.create(full_name='Lotus_Lead', phone='202', current_stage=stage, preferred_project=proj_lotus, created_by=admin_user)
        assigned = auto_assign_lead(new_lead)
        assert assigned == agent2

    def test_score_tier_strategy(self, sales_team, admin_user):
        settings = SystemSettings.get_settings()
        settings.auto_distribute_leads = True
        settings.distribution_strategy = 'score_tier'
        settings.save()

        won_stage = Stage.objects.create(name='Won', name_ar='تم التعاقد', is_won=True, order=10)
        new_stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        agent1, agent2, agent3 = sales_team

        # Make agent3 top performer with won deals
        Lead.objects.create(full_name='W1', phone='301', current_stage=won_stage, assigned_to=agent3, created_by=admin_user)
        Lead.objects.create(full_name='W2', phone='302', current_stage=won_stage, assigned_to=agent3, created_by=admin_user)

        from django.utils import timezone
        now = timezone.now()
        ready_lead = Lead.objects.create(
            full_name='Ready_Lead',
            phone='303',
            current_stage=new_stage,
            score_tier='ready',
            score=85,
            last_scored_at=now,
            created_by=admin_user
        )
        assigned = auto_assign_lead(ready_lead)
        assert assigned == agent3

    def test_daily_cap_limit(self, sales_team, admin_user):
        settings = SystemSettings.get_settings()
        settings.auto_distribute_leads = True
        settings.distribution_strategy = 'workload'
        settings.max_daily_leads_per_agent = 1  # max 1 lead per agent today
        settings.save()

        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        agent1, agent2, agent3 = sales_team

        # Give agent1 a lead created today
        Lead.objects.create(full_name='Cap1', phone='401', current_stage=stage, assigned_to=agent1, created_by=admin_user)

        # Next lead should skip agent1 and go to agent2 or agent3
        new_lead = Lead.objects.create(full_name='Cap2', phone='402', current_stage=stage, created_by=admin_user)
        assigned = auto_assign_lead(new_lead)
        assert assigned in [agent2, agent3]
        assert assigned != agent1

    def test_disabled_auto_distribute(self, sales_team, admin_user):
        settings = SystemSettings.get_settings()
        settings.auto_distribute_leads = False
        settings.save()

        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        lead = Lead.objects.create(full_name='No_Dist', phone='501', current_stage=stage, created_by=admin_user)
        assigned = auto_assign_lead(lead)
        assert assigned is None
        lead.refresh_from_db()
        assert lead.assigned_to is None

    def test_distribute_unassigned_leads_action(self, sales_team, admin_user):
        settings = SystemSettings.get_settings()
        settings.auto_distribute_leads = True
        settings.distribution_strategy = 'round_robin'
        settings.save()

        stage = Stage.objects.create(name='New', name_ar='جديد', order=1)
        Lead.objects.create(full_name='U1', phone='601', current_stage=stage, created_by=admin_user)
        Lead.objects.create(full_name='U2', phone='602', current_stage=stage, created_by=admin_user)
        Lead.objects.create(full_name='U3', phone='603', current_stage=stage, created_by=admin_user)

        assert Lead.objects.filter(assigned_to__isnull=True).count() == 3
        count = distribute_unassigned_leads()
        assert count == 3
        assert Lead.objects.filter(assigned_to__isnull=True).count() == 0

    def test_settings_distribution_views(self, auth_client, sales_team):
        # Save distribution settings POST
        r = auth_client.post(reverse('settings_distribution_save'), {
            'auto_distribute_leads': 'on',
            'distribution_strategy': 'round_robin',
            'max_daily_leads_per_agent': '5',
            'auto_distribute_on_import': 'on',
        })
        assert r.status_code == 302
        settings = SystemSettings.get_settings()
        assert settings.distribution_strategy == 'round_robin'
        assert settings.max_daily_leads_per_agent == 5

        # Trigger distribute unassigned POST
        r_dist = auth_client.post(reverse('settings_distribute_unassigned'))
        assert r_dist.status_code == 302
