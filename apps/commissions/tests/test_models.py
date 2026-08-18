import pytest
from decimal import Decimal
from django.utils import timezone
from django.contrib.auth.models import User
from apps.commissions.models import CommissionPlan, CommissionTier, SalesTarget, DealCommission


@pytest.mark.django_db
class TestCommissionModels:
    def test_commission_plan_creation_and_default(self):
        plan = CommissionPlan.get_default_plan()
        assert plan is not None
        assert plan.default_rate == Decimal('1.50')
        assert plan.is_default is True

        # Create another default plan - should unset previous
        new_plan = CommissionPlan.objects.create(
            name='خطة VIP',
            calculation_type='percentage',
            default_rate=Decimal('2.00'),
            is_default=True
        )
        plan.refresh_from_db()
        assert plan.is_default is False
        assert new_plan.is_default is True

    def test_commission_tier(self):
        plan = CommissionPlan.objects.create(
            name='Tiered Plan',
            calculation_type='tiered',
            default_rate=Decimal('1.00')
        )
        tier = CommissionTier.objects.create(
            plan=plan,
            min_achievement_percent=Decimal('0'),
            max_achievement_percent=Decimal('100'),
            commission_rate=Decimal('1.50')
        )
        assert str(tier) == f'{plan.name}: 0% - 100% ➔ 1.50%'

    def test_sales_target_properties(self):
        user = User.objects.create_user(username='test_agent', password='password')
        now_date = timezone.now().date()
        target = SalesTarget.objects.create(
            user=user,
            period_type='monthly',
            start_date=now_date.replace(day=1),
            end_date=now_date,
            target_amount=Decimal('1000000'),
            target_units_count=2
        )
        assert target.achievement_percentage == Decimal('0')
        assert target.is_target_met is False
        assert 'test_agent' in str(target)
