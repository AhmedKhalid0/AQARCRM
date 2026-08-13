from rest_framework import serializers
from .models import Lead, LeadDocument

class LeadDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadDocument
        fields = '__all__'

class LeadSerializer(serializers.ModelSerializer):
    documents = LeadDocumentSerializer(many=True, read_only=True)
    
    class Meta:
        model = Lead
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at', 'updated_at']
