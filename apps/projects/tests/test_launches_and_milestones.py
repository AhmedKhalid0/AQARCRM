"""
Tests for Project Sales Launches and Construction Milestones features.
"""
from datetime import date
from decimal import Decimal
import pytest
from django.urls import reverse

from apps.projects.models import (
    Project, Unit, UnitType, UnitStatus,
    ProjectLaunch, ProjectMilestone, MilestoneProgressUpdate
)
from apps.projects.tests.factories import ProjectFactory, UnitFactory, UnitStatusFactory


@pytest.mark.django_db
class TestProjectLaunches:

    def test_launch_model_and_statistics(self):
        project = ProjectFactory(name="Skyline Tower")
        status_avail = UnitStatusFactory(name="Available", name_ar="متاح")
        status_sold = UnitStatusFactory(name="Sold", name_ar="تم البيع")
        status_res = UnitStatusFactory(name="Reserved", name_ar="محجوز")

        launch = ProjectLaunch.objects.create(
            project=project,
            name="Phase 1 - Early Bird",
            status='active',
            launch_date=date(2026, 1, 1),
            target_sales_revenue=Decimal("50000000.00"),
        )

        unit1 = UnitFactory(project=project, status=status_avail, launch=launch, price=Decimal("2000000"))
        unit2 = UnitFactory(project=project, status=status_sold, launch=launch, price=Decimal("3000000"))
        unit3 = UnitFactory(project=project, status=status_res, launch=launch, price=Decimal("2500000"))
        # Unit outside launch
        unit_other = UnitFactory(project=project, status=status_sold, price=Decimal("4000000"))

        assert str(launch) == "Skyline Tower - Phase 1 - Early Bird"
        assert launch.total_units == 3
        assert launch.available_units == 1
        assert launch.sold_units == 1
        assert launch.reserved_units == 1
        assert round(launch.sold_percentage, 1) == 33.3
        assert launch.total_sales_value == Decimal("3000000")

    def test_launch_create_view_admin(self, auth_client):
        project = ProjectFactory(name="Green Heights")
        url = reverse("project_launch_create", kwargs={"project_pk": project.pk})
        
        post_data = {
            "name": "Phase A",
            "status": "upcoming",
            "launch_date": "2026-06-01",
            "target_sales_revenue": "30000000",
            "pricing_terms": "10% down payment",
            "notes": "First residential launch",
        }
        response = auth_client.post(url, post_data)
        assert response.status_code == 302
        assert ProjectLaunch.objects.filter(project=project, name="Phase A").exists()

    def test_launch_update_view(self, auth_client):
        project = ProjectFactory()
        launch = ProjectLaunch.objects.create(
            project=project,
            name="Old Launch Name",
            status="upcoming",
            launch_date=date(2026, 1, 1),
        )
        url = reverse("project_launch_update", kwargs={"pk": launch.pk})

        post_res = auth_client.post(url, {
            "name": "Updated Launch Name",
            "status": "active",
            "launch_date": "2026-03-01",
        })
        assert post_res.status_code == 302
        launch.refresh_from_db()
        assert launch.name == "Updated Launch Name"
        assert launch.status == "active"

    def test_launch_delete_view(self, auth_client):
        project = ProjectFactory()
        launch = ProjectLaunch.objects.create(
            project=project,
            name="To Delete",
            launch_date=date(2026, 1, 1),
        )
        unit = UnitFactory(project=project, launch=launch)

        url = reverse("project_launch_delete", kwargs={"pk": launch.pk})
        response = auth_client.post(url)
        assert response.status_code == 302
        assert not ProjectLaunch.objects.filter(pk=launch.pk).exists()

        unit.refresh_from_db()
        assert unit.launch is None


@pytest.mark.django_db
class TestProjectMilestones:

    def test_milestone_model_and_progress_calculation(self):
        project = ProjectFactory(name="Palm Oasis")
        m1 = ProjectMilestone.objects.create(
            project=project,
            title="Excavation & Foundations",
            weight_percentage=20,
            progress_percentage=100,
            status='completed',
            order=1,
        )
        m2 = ProjectMilestone.objects.create(
            project=project,
            title="Concrete Structure",
            weight_percentage=40,
            progress_percentage=50,
            status='in_progress',
            order=2,
        )
        m3 = ProjectMilestone.objects.create(
            project=project,
            title="Finishing & Handover",
            weight_percentage=40,
            progress_percentage=0,
            status='not_started',
            order=3,
        )

        assert str(m1) == "Palm Oasis - Excavation & Foundations (100%)"
        assert m1.is_completed is True
        assert m2.is_completed is False

    def test_milestone_create_view(self, auth_client):
        project = ProjectFactory()
        url = reverse("project_milestone_create", kwargs={"project_pk": project.pk})
        
        post_data = {
            "title": "Soil Testing",
            "weight_percentage": 10,
            "progress_percentage": 0,
            "status": "not_started",
            "order": 1,
        }
        response = auth_client.post(url, post_data)
        assert response.status_code == 302
        assert ProjectMilestone.objects.filter(project=project, title="Soil Testing").exists()

    def test_milestone_update_progress_quick_modal(self, auth_client):
        project = ProjectFactory()
        milestone = ProjectMilestone.objects.create(
            project=project,
            title="Core Skeleton",
            weight_percentage=30,
            progress_percentage=20,
            status='in_progress',
        )
        url = reverse("project_milestone_progress_update", kwargs={"pk": milestone.pk})

        post_data = {
            "progress_percentage": 75,
            "status": "in_progress",
            "notes": "Finished 6th floor slabs ahead of schedule.",
        }
        response = auth_client.post(url, post_data)
        assert response.status_code == 302
        
        milestone.refresh_from_db()
        assert milestone.progress_percentage == 75

        # Check logged progress history
        update_log = MilestoneProgressUpdate.objects.filter(milestone=milestone).first()
        assert update_log is not None
        assert update_log.progress_percentage == 75
        assert "6th floor slabs" in update_log.notes

    def test_milestone_delete_view(self, auth_client):
        project = ProjectFactory()
        milestone = ProjectMilestone.objects.create(
            project=project,
            title="Temporary Fence",
            weight_percentage=5,
            progress_percentage=100,
        )
        url = reverse("project_milestone_delete", kwargs={"pk": milestone.pk})
        response = auth_client.post(url)
        assert response.status_code == 302
        assert not ProjectMilestone.objects.filter(pk=milestone.pk).exists()

    def test_project_detail_overall_progress(self, auth_client):
        project = ProjectFactory(name="Grand Heights")
        ProjectMilestone.objects.create(
            project=project,
            title="Phase 1 Foundations",
            weight_percentage=50,
            progress_percentage=100,
            status='completed',
        )
        ProjectMilestone.objects.create(
            project=project,
            title="Phase 2 Superstructure",
            weight_percentage=50,
            progress_percentage=50,
            status='in_progress',
        )
        # Expected overall weighted progress: (50*100 + 50*50) / 100 = 75.0%

        url = reverse("project_detail", kwargs={"pk": project.pk})
        response = auth_client.get(url)
        assert response.status_code == 200
        assert response.context["project"].overall_construction_progress == 75.0
        assert len(response.context["milestones"]) == 2
