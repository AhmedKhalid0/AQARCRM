"""
Cheques Serializers — Cheques, Portfolios and Action Logs.
"""
from rest_framework import serializers
from .models import ChequePortfolio, Cheque, ChequeActionLog


class ChequeActionLogSerializer(serializers.ModelSerializer):
    performed_by_name = serializers.CharField(source='performed_by.get_full_name', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = ChequeActionLog
        fields = '__all__'


class ChequeSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source='lead.full_name', read_only=True)
    lead_phone = serializers.CharField(source='lead.phone', read_only=True)
    unit_number = serializers.CharField(source='invoice.unit.unit_number', read_only=True)
    project_name = serializers.CharField(source='invoice.unit.project.name', read_only=True)
    portfolio_number = serializers.CharField(source='portfolio.portfolio_number', read_only=True)
    action_logs = ChequeActionLogSerializer(many=True, read_only=True)
    is_due_soon = serializers.ReadOnlyField()
    is_overdue_uncollected = serializers.ReadOnlyField()

    class Meta:
        model = Cheque
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at', 'updated_at']


class ChequePortfolioSerializer(serializers.ModelSerializer):
    cheques = ChequeSerializer(many=True, read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)

    class Meta:
        model = ChequePortfolio
        fields = '__all__'
        read_only_fields = ['portfolio_number', 'created_by', 'created_at', 'updated_at', 'total_amount', 'cheques_count']
