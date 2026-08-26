"""
SMS Serializers.
"""
from rest_framework import serializers
from .models import SMSTemplate, SMSCampaign, SMSMessageLog


class SMSTemplateSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source='get_category_display', read_only=True)

    class Meta:
        model = SMSTemplate
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at', 'updated_at']


class SMSCampaignSerializer(serializers.ModelSerializer):
    success_rate = serializers.ReadOnlyField()
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)

    class Meta:
        model = SMSCampaign
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at']


class SMSMessageLogSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    sent_by_name = serializers.CharField(source='sent_by.get_full_name', read_only=True)
    lead_name = serializers.CharField(source='lead.full_name', read_only=True)

    class Meta:
        model = SMSMessageLog
        fields = '__all__'
        read_only_fields = ['created_at', 'sent_at']
