"""
Serializers for Global Gazetteer API responses with backward compatibility.
"""

from rest_framework import serializers
from .datasets_models import GlobalGazetteer


class UKGazetteerSerializer(serializers.ModelSerializer):
    """
    Serializer for GlobalGazetteer model with all global fields as optional.
    Ensures backward compatibility with existing clients.
    """
    
    # Coordinate fields as individual lat/lon for API compatibility
    lat = serializers.SerializerMethodField()
    lon = serializers.SerializerMethodField()
    
    # Optional global fields with sensible defaults
    country_code = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    country_name = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    admin_level_1 = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    admin_level_2 = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    admin_level_3 = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    alternate_names = serializers.JSONField(required=False, allow_null=True, default=list)
    language_codes = serializers.JSONField(required=False, allow_null=True, default=list)
    external_id = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    confidence_score = serializers.FloatField(required=False, allow_null=True)
    feature_class = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    feature_code = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    search_tier = serializers.IntegerField(required=False, default=3)
    elevation = serializers.IntegerField(required=False, allow_null=True)
    timezone = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    modification_date = serializers.DateField(required=False, allow_null=True)
    
    # Admin hierarchy computed field for structured access
    admin_hierarchy = serializers.SerializerMethodField()
    
    class Meta:
        model = GlobalGazetteer
        fields = [
            'id', 'name', 'display_name', 'place_type', 'place_class',
            'lat', 'lon', 'buffer_km', 'importance', 'population',
            'postcode_area', 'country', 'region', 'county', 'local_authority',
            # Global fields - all optional for backward compatibility
            'country_code', 'country_name', 'admin_level_1', 'admin_level_2', 'admin_level_3',
            'alternate_names', 'language_codes', 'external_id', 'confidence_score',
            'feature_class', 'feature_code', 'search_tier', 'elevation', 'timezone', 
            'modification_date', 'admin_hierarchy', 'is_active'
        ]
    
    def get_lat(self, obj):
        """Extract latitude from coordinates field."""
        return obj.lat if hasattr(obj, 'lat') else (obj.coordinates.y if obj.coordinates else None)
    
    def get_lon(self, obj):
        """Extract longitude from coordinates field.""" 
        return obj.lon if hasattr(obj, 'lon') else (obj.coordinates.x if obj.coordinates else None)
    
    def get_admin_hierarchy(self, obj):
        """Get administrative hierarchy in structured format."""
        if hasattr(obj, 'get_admin_hierarchy'):
            return obj.get_admin_hierarchy()
        
        # Fallback to manual construction if method not available
        hierarchy = {}
        if getattr(obj, 'admin_level_1', None):
            hierarchy['level_1'] = obj.admin_level_1
        if getattr(obj, 'admin_level_2', None):
            hierarchy['level_2'] = obj.admin_level_2
        if getattr(obj, 'admin_level_3', None):
            hierarchy['level_3'] = obj.admin_level_3
        
        return hierarchy


class GazetteerResponseSerializer(serializers.Serializer):
    """
    Serializer for geocoding API responses with enhanced global support.
    Maintains backward compatibility while adding optional global fields.
    """
    
    # Core fields - always present for backward compatibility
    lat = serializers.FloatField()
    lon = serializers.FloatField()
    display_name = serializers.CharField()
    buffer_km = serializers.FloatField(default=5.0)
    type = serializers.CharField(source='place_type')
    importance = serializers.FloatField(default=0.5)
    source = serializers.CharField()
    provider = serializers.CharField()
    
    # Legacy field mapping for existing clients
    class_field = serializers.CharField(source='feature_class', required=False, allow_null=True)
    
    # Enhanced global fields - optional for backward compatibility
    country_code = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    country_name = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    admin_hierarchy = serializers.DictField(required=False, default=dict)
    confidence_score = serializers.FloatField(required=False, allow_null=True)
    search_tier = serializers.IntegerField(required=False, default=3)
    
    # Additional global fields - only included when available
    alternate_names = serializers.ListField(
        child=serializers.CharField(),
        required=False, 
        allow_null=True,
        default=list
    )
    language_codes = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_null=True, 
        default=list
    )
    feature_code = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    elevation = serializers.IntegerField(required=False, allow_null=True)
    timezone = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    modification_date = serializers.DateField(required=False, allow_null=True)
    external_id = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    
    def to_representation(self, instance):
        """
        Customize representation based on API version and field availability.
        Ensures backward compatibility by excluding None values for optional fields.
        """
        data = super().to_representation(instance)
        
        # Get API version from context (if available)
        api_version = self.context.get('api_version', '1.0')
        include_enhanced_fields = api_version >= '2.0'
        
        # Always include core fields with backward-compatible names
        result = {
            'lat': data['lat'],
            'lon': data['lon'], 
            'display_name': data['display_name'],
            'buffer_km': data['buffer_km'],
            'type': data['type'],
            'importance': data['importance'],
            'source': data['source'],
            'provider': data['provider']
        }
        
        # Add 'class' field for backward compatibility (maps to feature_class)
        if data.get('class_field'):
            result['class'] = data['class_field']
        
        # Include global fields based on API version and availability
        optional_fields = [
            'country_code', 'country_name', 'admin_hierarchy', 'confidence_score', 'search_tier'
        ]
        
        enhanced_fields = [
            'alternate_names', 'language_codes', 'feature_code', 'elevation', 
            'timezone', 'modification_date', 'external_id'
        ]
        
        # Always include optional fields if they have meaningful values
        for field in optional_fields:
            value = data.get(field)
            if value is not None and value != '' and value != [] and value != {}:
                result[field] = value
        
        # Include enhanced fields only for API version 2.0+ or when explicitly requested
        if include_enhanced_fields or self.context.get('include_all_fields', False):
            for field in enhanced_fields:
                value = data.get(field)
                if value is not None and value != '' and value != []:
                    result[field] = value
        
        return result


class GazetteerMinimalSerializer(serializers.ModelSerializer):
    """
    Minimal serializer for performance-critical geocoding responses.
    Only includes essential fields for backward compatibility.
    """
    
    lat = serializers.SerializerMethodField()
    lon = serializers.SerializerMethodField()
    
    class Meta:
        model = GlobalGazetteer
        fields = [
            'name', 'display_name', 'place_type', 
            'lat', 'lon', 'buffer_km', 'importance'
        ]
    
    def get_lat(self, obj):
        return obj.lat if hasattr(obj, 'lat') else (obj.coordinates.y if obj.coordinates else None)
    
    def get_lon(self, obj):
        return obj.lon if hasattr(obj, 'lon') else (obj.coordinates.x if obj.coordinates else None)