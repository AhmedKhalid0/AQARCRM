from rest_framework import serializers
from .models import Stage, LeadStageHistory

class StageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stage
        fields = ['id', 'name', 'name_ar', 'order', 'color', 'is_default', 'is_won', 'is_lost', 'is_active']

class LeadStageHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadStageHistory
        fields = '__all__'
