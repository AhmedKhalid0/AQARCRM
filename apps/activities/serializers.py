from rest_framework import serializers
from .models import Activity, ActivityType

class ActivityTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ActivityType
        fields = '__all__'

class ActivitySerializer(serializers.ModelSerializer):
    activity_type_name = serializers.CharField(source='activity_type.name_ar', read_only=True)
    
    class Meta:
        model = Activity
        fields = ['id', 'lead', 'activity_type', 'activity_type_name', 'title', 'description', 'scheduled_at', 'is_completed', 'completed_at', 'outcome']
