"""
Brokers Serializers.
"""
from rest_framework import serializers
from .models import BrokerCompany, BrokerCommission


class BrokerCommissionSerializer(serializers.ModelSerializer):
    broker_name = serializers.CharField(source='broker.name', read_only=True)
    invoice_number = serializers.CharField(source='invoice.invoice_number', read_only=True)
    lead_name = serializers.CharField(source='invoice.lead.full_name', read_only=True)

    class Meta:
        model = BrokerCommission
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']


class BrokerCompanySerializer(serializers.ModelSerializer):
    commissions = BrokerCommissionSerializer(many=True, read_only=True)
    total_sales_volume = serializers.ReadOnlyField()
    deals_count = serializers.ReadOnlyField()
    total_earned_commissions = serializers.ReadOnlyField()
    total_leads_count = serializers.ReadOnlyField()
    effective_policy_display = serializers.CharField(source='effective_policy_display_ar', read_only=True)

    class Meta:
        model = BrokerCompany
        fields = '__all__'
        read_only_fields = ['access_token', 'created_by', 'created_at', 'updated_at']
