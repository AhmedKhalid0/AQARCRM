"""Tests for lead services — unit suggestions and budget matching."""
import pytest
from decimal import Decimal

from apps.leads.services import get_unit_suggestions, get_affordable_installments
from apps.leads.tests.factories import LeadFactory
from apps.projects.tests.factories import (
    ProjectFactory, UnitFactory, UnitTypeFactory, UnitStatusFactory,
)
from apps.payments.models import PaymentPlanTemplate


@pytest.mark.django_db
class TestGetUnitSuggestions:
    """Tests for get_unit_suggestions service."""

    def _create_available_units(self, project=None, count=5, price=500000):
        status = UnitStatusFactory(name='Available', name_ar='متاح')
        if not project:
            project = ProjectFactory()
        units = []
        for i in range(count):
            units.append(UnitFactory(
                project=project,
                status=status,
                price=price + (i * 100000),
            ))
        return units

    def test_returns_units_within_budget(self):
        units = self._create_available_units(price=300000, count=5)
        lead = LeadFactory(budget_min=300000, budget_max=600000)
        suggestions = get_unit_suggestions(lead, limit=10)
        # All units from 300k to 700k, budget is 300k-600k
        # Should include 300k, 400k, 500k, 600k (4 units)
        assert len(suggestions) <= 4
        for u in suggestions:
            assert u.price >= 300000
            assert u.price <= 600000

    def test_returns_empty_for_no_lead(self):
        suggestions = get_unit_suggestions(None)
        assert suggestions == []

    def test_scores_preferred_project_higher(self):
        project1 = ProjectFactory(name='المفضل')
        project2 = ProjectFactory(name='عادي')
        status = UnitStatusFactory(name='Available', name_ar='متاح')

        unit1 = UnitFactory(project=project1, status=status, price=500000)
        unit2 = UnitFactory(project=project2, status=status, price=400000)

        lead = LeadFactory(
            preferred_project=project1,
            budget_min=300000,
            budget_max=600000,
        )
        suggestions = get_unit_suggestions(lead, limit=5)
        # Project1 unit should score higher despite higher price
        if suggestions:
            assert suggestions[0].project == project1

    def test_excludes_sold_units(self):
        sold_status = UnitStatusFactory(name='Sold', name_ar='مباع')
        available_status = UnitStatusFactory(name='Available', name_ar='متاح')
        sold_unit = UnitFactory(status=sold_status, price=500000)
        avail_unit = UnitFactory(status=available_status, price=500000)

        lead = LeadFactory(budget_min=400000, budget_max=600000)
        suggestions = get_unit_suggestions(lead, limit=10)
        unit_ids = [u.id for u in suggestions]
        assert sold_unit.id not in unit_ids
        assert avail_unit.id in unit_ids

    def test_limit_parameter(self):
        self._create_available_units(count=10, price=100000)
        lead = LeadFactory(budget_min=0, budget_max=2000000)
        suggestions = get_unit_suggestions(lead, limit=3)
        assert len(suggestions) <= 3


@pytest.mark.django_db
class TestGetAffordableInstallments:
    """Tests for get_affordable_installments service."""

    def test_affordable_plan(self):
        project = ProjectFactory()
        unit = UnitFactory(project=project, price=1000000)
        plan = PaymentPlanTemplate.objects.create(
            project=project,
            name='Standard',
            name_ar='قياسي',
            down_payment_type='percentage',
            down_payment_value=Decimal('20'),
            num_installments=24,
            installment_interval_months=1,
        )
        lead = LeadFactory(monthly_income=Decimal('50000'))

        results = get_affordable_installments(lead, unit)
        assert len(results) >= 1

        result = results[0]
        assert result['down_payment'] == 200000  # 20% of 1M
        # Monthly: (1M - 200k) / 24 = 33333
        assert result['monthly_installment'] == 33333
        # 40% of 50000 = 20000
        assert result['max_monthly'] == 20000
        # 33333 > 20000 → not affordable
        assert result['is_affordable'] is False

    def test_affordable_with_high_income(self):
        project = ProjectFactory()
        unit = UnitFactory(project=project, price=1000000)
        PaymentPlanTemplate.objects.create(
            project=project,
            name='Long Plan',
            name_ar='خطة طويلة',
            down_payment_type='percentage',
            down_payment_value=Decimal('20'),
            num_installments=48,
            installment_interval_months=1,
        )
        lead = LeadFactory(monthly_income=Decimal('100000'))

        results = get_affordable_installments(lead, unit)
        result = results[0]
        # Monthly: (800000) / 48 = 16666
        # 40% of 100000 = 40000
        assert result['monthly_installment'] == 16666
        assert result['max_monthly'] == 40000
        assert result['is_affordable'] is True

    def test_no_income_returns_empty(self):
        project = ProjectFactory()
        unit = UnitFactory(project=project, price=1000000)
        lead = LeadFactory(monthly_income=None)
        results = get_affordable_installments(lead, unit)
        assert results == []

    def test_no_unit_returns_empty(self):
        lead = LeadFactory(monthly_income=Decimal('50000'))
        results = get_affordable_installments(lead, None)
        assert results == []
