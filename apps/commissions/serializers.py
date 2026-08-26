"""
Commissions Serializers.
"""
from rest_framework import serializers
from .models import CommissionPlan, CommissionTier, SalesTarget, DealCommission


class CommissionTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommissionTier
        fields = '__all__'


class CommissionPlanSerializer(serializers.ModelSerializer):
    tiers = CommissionTierSerializer(many=True, read_only=True)

    class Meta:
        model = CommissionPlan
        fields = '__all__'


class DealCommissionSerializer(serializers.ModelSerializer):
    agent_name = serializers.CharField(source='agent.get_full_name', read_only=True)
    manager_name = serializers.CharField(source='manager.get_full_name', read_only=True)
    lead_name = serializers.CharField(source='invoice.lead.full_name', read_only=True)
    invoice_number = serializers.CharField(source='invoice.invoice_number', read_only=True)
    plan_name = serializers.CharField(source='plan.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = DealCommission
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']


class SalesTargetSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)
    period_type_display = serializers.CharField(source='get_period_type_display', read_only=True)
    achieved_amount = serializers.ReadOnlyField()
    achieved_units_count = serializers.ReadOnlyField()
    achievement_percentage = serializers.ReadOnlyField()
    units_achievement_percentage = serializers.ReadOnlyField()
    is_target_met = serializers.ReadOnlyField()

    class Meta:
        model = SalesTarget
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']
