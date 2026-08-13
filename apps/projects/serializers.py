"""Projects Serializers"""
from rest_framework import serializers
from .models import Project, ProjectImage, Unit, UnitType, UnitStatus


class UnitTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = UnitType
        fields = ['id', 'name', 'name_ar', 'is_active']


class UnitStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = UnitStatus
        fields = ['id', 'name', 'name_ar', 'color', 'order', 'is_active']


class UnitSerializer(serializers.ModelSerializer):
    unit_type = UnitTypeSerializer(read_only=True)
    unit_type_id = serializers.PrimaryKeyRelatedField(
        queryset=UnitType.objects.all(), source='unit_type', write_only=True)
    status = UnitStatusSerializer(read_only=True)
    status_id = serializers.PrimaryKeyRelatedField(
        queryset=UnitStatus.objects.all(), source='status', write_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)

    class Meta:
        model = Unit
        fields = ['id', 'project', 'project_name', 'unit_number', 'unit_type',
                  'unit_type_id', 'status', 'status_id', 'area', 'price',
                  'bedrooms', 'bathrooms', 'floor', 'view', 'description',
                  'is_active', 'created_at', 'updated_at']


class ProjectImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectImage
        fields = ['id', 'image', 'caption', 'is_primary', 'order']


class ProjectSerializer(serializers.ModelSerializer):
    total_units = serializers.IntegerField(read_only=True)
    available_units = serializers.IntegerField(read_only=True)
    sold_units = serializers.IntegerField(read_only=True)
    images = ProjectImageSerializer(many=True, read_only=True)

    class Meta:
        model = Project
        fields = ['id', 'name', 'location', 'description', 'developer',
                  'is_own_project', 'logo', 'total_units', 'available_units',
                  'sold_units', 'is_active', 'created_at', 'updated_at', 'images']
