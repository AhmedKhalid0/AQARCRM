"""
Client Requests Serializers.
"""
from rest_framework import serializers
from .models import RequestStatus, ClientRequest


class RequestStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = RequestStatus
        fields = '__all__'


class ClientRequestSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source='lead.full_name', read_only=True)
    lead_phone = serializers.CharField(source='lead.phone', read_only=True)
    preferred_project_name = serializers.CharField(source='preferred_project.name', read_only=True)
    preferred_unit_type_name = serializers.CharField(source='preferred_unit_type.name_ar', read_only=True)
    status_name = serializers.CharField(source='status.name_ar', read_only=True)
    status_color = serializers.CharField(source='status.color', read_only=True)

    class Meta:
        model = ClientRequest
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at', 'updated_at']
