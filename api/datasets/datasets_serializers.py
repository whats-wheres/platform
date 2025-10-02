<<<<<<< HEAD
from rest_framework import serializers
from rest_framework_gis import serializers as gis_serializers
from .datasets_models import Dataset, DatasetAsset, DatasetCollection
=======
from decimal import Decimal
from rest_framework import serializers
from rest_framework_gis import serializers as gis_serializers
from .datasets_models import DatasetAsset, DatasetCollection
from .models.normalized_schema import (
    Dataset, DatasetEndpoint, DatasetUsage, DatasetMetadata, DatasetCoverage,
    DatasetClassification, DatasetCountry, Classification, Country
)
>>>>>>> origin/main
from core.models import DataSource

class DataSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = DataSource
        fields = ['id', 'name', 'source_type', 'description']

<<<<<<< HEAD
=======
class DatasetEndpointSerializer(serializers.ModelSerializer):
    class Meta:
        model = DatasetEndpoint
        fields = ['id', 'method', 'url', 'formats_available', 'layer_name', 'is_primary']

class DatasetUsageSerializer(serializers.ModelSerializer):
    class Meta:
        model = DatasetUsage
        fields = ['usage_type', 'count', 'period_start', 'period_end']

class DatasetCoverageSerializer(serializers.ModelSerializer):
    """GeoJSON-compatible serializer for coverage data"""
    geometry = serializers.SerializerMethodField()
    bbox = serializers.SerializerMethodField()
    
    class Meta:
        model = DatasetCoverage
        fields = ['geometry', 'bbox', 'area_sqkm']
        
    def get_geometry(self, obj):
        """Convert geometry to GeoJSON format for frontend compatibility"""
        if obj.geometry:
            return {
                'type': obj.geometry.geom_type,
                'coordinates': obj.geometry.coords
            }
        return None
        
    def get_bbox(self, obj):
        """Convert bbox to GeoJSON format"""  
        if obj.bbox:
            return {
                'type': obj.bbox.geom_type,
                'coordinates': obj.bbox.coords
            }
        return None  # geometry handled by geo_field, not in fields

class DatasetCoverageBasicSerializer(serializers.ModelSerializer):
    """Basic non-GeoFeature serializer for coverage data when geometry is needed as regular field"""
    geometry = serializers.SerializerMethodField()
    bbox = serializers.SerializerMethodField()
    
    class Meta:
        model = DatasetCoverage
        fields = ['geometry', 'bbox', 'area_sqkm']
        
    def get_geometry(self, obj):
        """Convert geometry to GeoJSON format"""
        if obj.geometry:
            return {
                'type': obj.geometry.geom_type,
                'coordinates': obj.geometry.coords
            }
        return None
        
    def get_bbox(self, obj):
        """Convert bbox to GeoJSON format"""  
        if obj.bbox:
            return {
                'type': obj.bbox.geom_type,
                'coordinates': obj.bbox.coords
            }
        return None

class ClassificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Classification
        fields = ['code', 'label', 'scheme', 'description']

class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = ['code', 'alpha2', 'name', 'continent', 'bbox']

class DatasetNormalizedMixin:
    """Mixin providing computed fields for normalized dataset schema"""
    
    def get_quality_score(self, obj):
        """Calculate quality score as average of dimensions (0-100 scale)"""
        try:
            # Check if we have all three quality dimensions
            completeness = getattr(obj, 'quality_completeness', None)
            accuracy = getattr(obj, 'quality_accuracy', None)
            currentness = getattr(obj, 'quality_currentness', None)

            # Count available metrics for averaging
            valid_metrics = []
            if completeness is not None:
                valid_metrics.append(float(completeness))
            if accuracy is not None:
                valid_metrics.append(float(accuracy))
            if currentness is not None:
                valid_metrics.append(float(currentness))

            if valid_metrics:
                # Calculate average and convert to percentage (0-100)
                average_score = sum(valid_metrics) / len(valid_metrics)
                return round(average_score * 100, 1)  # Convert to 0-100 scale and round to 1 decimal

        except (AttributeError, TypeError, ValueError) as e:
            # Log the error but don't crash the API
            import logging
            logging.getLogger(__name__).warning(f"Error calculating quality score for dataset {getattr(obj, 'id', 'unknown')}: {e}")

        return None
    
    def get_download_count(self, obj):
        """Get download count from usage OneToOne relationship"""
        return getattr(obj.usage, 'download_count', 0) if hasattr(obj, 'usage') and obj.usage else 0
    
    def get_view_count(self, obj):
        """Get view count from usage OneToOne relationship"""
        return getattr(obj.usage, 'view_count', 0) if hasattr(obj, 'usage') and obj.usage else 0
    
    def get_formats_available(self, obj):
        """Get unique formats from all endpoints, normalized to human-readable names"""
        from datasets.utils.format_normalizer import normalize_format_list

        formats_list = []
        for endpoint in obj.endpoints.all():
            if endpoint.formats_available:
                formats_list.extend(endpoint.formats_available)

        # Normalize formats and remove duplicates
        return normalize_format_list(formats_list)
    
    def get_access_methods(self, obj):
        """Get unique access methods from endpoints"""
        return list(set(obj.endpoints.values_list('method', flat=True)))
    
    def get_keywords(self, obj):
        """Get keywords from classification labels"""
        keywords = obj.classification_links.values_list('classification__label', flat=True)
        return list(set(keywords))  # Remove duplicates
    
    def get_themes(self, obj):
        """Get themes from classification system"""
        return list(obj.classification_links.filter(
            classification__scheme='theme'
        ).values_list('classification__label', flat=True))
    
    def get_countries_covered(self, obj):
        """Get countries from country relationships"""
        return list(obj.country_links.values_list('country__name', flat=True))
    
    def get_primary_access_method(self, obj):
        """Get the primary access method for this dataset"""
        endpoint_methods = list(obj.endpoints.values_list('method', flat=True))
        if endpoint_methods:
            priority_order = ['download', 'api', 'ogcapi', 'wfs', 'wcs', 'wms', 'wmts', 'ftp']
            for method in priority_order:
                if method in endpoint_methods:
                    return method
            return endpoint_methods[0]
        return None

    def get_geojson_footprint(self, obj):
        """Get geojson footprint for map display"""
        return obj.geojson_footprint

>>>>>>> origin/main
class DatasetAssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = DatasetAsset
        fields = ['id', 'key', 'title', 'description', 'href', 'media_type', 'file_size']

<<<<<<< HEAD
class DatasetListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for dataset lists"""
    data_source = DataSourceSerializer(read_only=True)
    bbox = serializers.ReadOnlyField()
=======
class DatasetMinimalSerializer(DatasetNormalizedMixin, serializers.ModelSerializer):
    """
    FREE TIER: Minimal serializer for high-density searches (postcodes, addresses)
    Includes basic quality indicators, usage metrics, and essential technical specs
    """
    data_source = DataSourceSerializer(read_only=True)
    coverage = DatasetCoverageBasicSerializer(read_only=True)
    quality_score = serializers.SerializerMethodField()
    download_count = serializers.SerializerMethodField()
    view_count = serializers.SerializerMethodField()
    formats_available = serializers.SerializerMethodField()
    access_methods = serializers.SerializerMethodField()
    keywords = serializers.SerializerMethodField()
    geojson_footprint = serializers.SerializerMethodField()
    coverage_area = serializers.SerializerMethodField()
    endpoints = DatasetEndpointSerializer(many=True, read_only=True)
    
    def get_coverage_area(self, obj):
        """Get coverage area in square kilometers for frontend display"""
        if hasattr(obj, 'coverage') and obj.coverage and obj.coverage.area_sqkm:
            # Convert to appropriate unit based on size
            area = float(obj.coverage.area_sqkm)
            if area < 1:
                return f"{area * 1000000:.0f} sq m"  # Convert to square meters for very small areas
            elif area < 1000:
                return f"{area:.1f} sq km"
            elif area < 1000000:
                return f"{area/1000:.0f}k sq km"
            else:
                return f"{area/1000000:.1f}M sq km"
        return None
>>>>>>> origin/main
    
    class Meta:
        model = Dataset
        fields = [
<<<<<<< HEAD
            'id', 'title', 'description', 'keywords', 'data_source',
            'temporal_start', 'temporal_end', 'bbox', 'format',
            'file_size', 'resolution', 'created_at', 'updated_at'
        ]

class DatasetDetailSerializer(gis_serializers.GeoFeatureModelSerializer):
    """Full serializer with geometry for dataset details"""
    data_source = DataSourceSerializer(read_only=True)
    assets = DatasetAssetSerializer(many=True, read_only=True)
    bbox = serializers.ReadOnlyField()
    
    class Meta:
        model = Dataset
        geo_field = 'geometry'
        fields = [
            'id', 'title', 'description', 'keywords', 'data_source',
            'external_id', 'source_url', 'temporal_start', 'temporal_end',
            'bbox', 'format', 'file_size', 'resolution', 'metadata',
            'assets', 'is_public', 'is_available', 'created_at', 'updated_at'
        ]

=======
            # Core Information
            'id', 'title', 'description', 'data_source',
            'data_type', 'licensing', 'pricing', 'access_requirements', 'registration_required',
            'access_methods', 'formats_available',

            # FREE TIER: Basic Quality Indicators
            'quality_score', 'updated_at',
            'quality_completeness', 'quality_accuracy', 'quality_currentness',

            # FREE TIER: Usage Metrics (Social Proof)
            'download_count', 'view_count',

            # FREE TIER: Essential Technical Specs
            'coordinate_system', 'resolution',

            # FREE TIER: Temporal Info
            'temporal_start', 'temporal_end',

            # FREE TIER: Discovery & Classification
            'keywords',

            # FREE TIER: Spatial Coverage
            'coverage', 'coverage_area',

            # FREE TIER: Map Display
            'geojson_footprint',

            # FREE TIER: Preview Images
            'preview_thumbnail', 'preview_small', 'preview_medium',

            # FREE TIER: Endpoints for thumbnails
            'endpoints',

            # Status
            'is_public', 'is_active', 'created_at'
        ]

class DatasetListSerializer(DatasetNormalizedMixin, serializers.ModelSerializer):
    """
    PAID TIER: Standard serializer for dataset lists (medium-density searches)
    Includes enhanced metadata, quality metrics, and advanced technical specifications
    """
    data_source = DataSourceSerializer(read_only=True)
    coverage = DatasetCoverageBasicSerializer(read_only=True)
    primary_access_method = serializers.SerializerMethodField()
    quality_score = serializers.SerializerMethodField()
    download_count = serializers.SerializerMethodField()
    view_count = serializers.SerializerMethodField()
    formats_available = serializers.SerializerMethodField()
    access_methods = serializers.SerializerMethodField()
    keywords = serializers.SerializerMethodField()
    themes = serializers.SerializerMethodField()
    countries_covered = serializers.SerializerMethodField()
    geojson_footprint = serializers.SerializerMethodField()
    coverage_area = serializers.SerializerMethodField()
    endpoints = DatasetEndpointSerializer(many=True, read_only=True)
    
    def get_coverage_area(self, obj):
        """Get coverage area in square kilometers for frontend display"""
        if hasattr(obj, 'coverage') and obj.coverage and obj.coverage.area_sqkm:
            # Convert to appropriate unit based on size
            area = float(obj.coverage.area_sqkm)
            if area < 1:
                return f"{area * 1000000:.0f} sq m"  # Convert to square meters for very small areas
            elif area < 1000:
                return f"{area:.1f} sq km"
            elif area < 1000000:
                return f"{area/1000:.0f}k sq km"
            else:
                return f"{area/1000000:.1f}M sq km"
        return None
    
    class Meta:
        model = Dataset
        fields = [
            # Core Information (from Free Tier)
            'id', 'title', 'description', 'keywords', 'data_source',
            'data_type', 'licensing', 'pricing', 'access_requirements', 'registration_required', 'access_methods', 'formats_available',
            'quality_score', 'updated_at', 'download_count', 'view_count',
            'coordinate_system', 'resolution',
            'quality_completeness', 'quality_accuracy', 'quality_currentness',
            
            # PAID TIER: Temporal Coverage
            'temporal_start', 'temporal_end',
            
            # PAID TIER: Advanced Technical Specs
            'scale_denominator', 'vector_type',
            
            # PAID TIER: Thematic Classification
            'themes', 'countries_covered',

            # PAID TIER: Preview Images
            'preview_thumbnail', 'preview_small', 'preview_medium',

            # PAID TIER: Endpoints detail
            'endpoints',

            # PAID TIER: Spatial Coverage
            'coverage', 'coverage_area',

            # Computed Fields
            'primary_access_method',

            # PAID TIER: Map Display
            'geojson_footprint',

            # Status & Timestamps
            'created_at', 'updated_at', 'is_public', 'is_active'
        ]

class DatasetEnhancedListSerializer(DatasetNormalizedMixin, serializers.ModelSerializer):
    """
    ENTERPRISE TIER: Enhanced serializer for low-density searches with geometry support
    Includes complete dataset metadata, full provenance, and operational intelligence
    """
    data_source = DataSourceSerializer(read_only=True)
    primary_access_method = serializers.SerializerMethodField()
    quality_score = serializers.SerializerMethodField()
    download_count = serializers.SerializerMethodField()
    view_count = serializers.SerializerMethodField()
    formats_available = serializers.SerializerMethodField()
    access_methods = serializers.SerializerMethodField()
    keywords = serializers.SerializerMethodField()
    themes = serializers.SerializerMethodField()
    countries_covered = serializers.SerializerMethodField()
    spatial_precision = serializers.SerializerMethodField()
    thematic_tags = serializers.SerializerMethodField()
    geometry = serializers.SerializerMethodField()
    geojson_footprint = serializers.SerializerMethodField()
    coverage_area = serializers.SerializerMethodField()
    endpoints = DatasetEndpointSerializer(many=True, read_only=True)
    coverage = DatasetCoverageSerializer(read_only=True)

    def get_coverage_area(self, obj):
        """Get coverage area in square kilometers for frontend display"""
        if hasattr(obj, 'coverage') and obj.coverage and obj.coverage.area_sqkm:
            # Convert to appropriate unit based on size
            area = float(obj.coverage.area_sqkm)
            if area < 1:
                return f"{area * 1000000:.0f} sq m"  # Convert to square meters for very small areas
            elif area < 1000:
                return f"{area:.1f} sq km"
            elif area < 1000000:
                return f"{area/1000:.0f}k sq km"
            else:
                return f"{area/1000000:.1f}M sq km"
        return None

    class Meta:
        model = Dataset
        fields = [
            # Core Dataset Fields (from normalized schema)
            'id', 'title', 'description', 'data_source', 'external_id',
            'data_type', 'licensing', 'pricing', 'access_requirements', 'temporal_start', 'temporal_end',
            'coordinate_system', 'resolution',

            # Quality Fields
            'quality_completeness', 'quality_accuracy', 'quality_currentness', 'quality_score',

            # Usage Metrics (via computed fields)
            'download_count', 'view_count',

            # Access & Classification (via computed fields)
            'access_methods', 'formats_available', 'keywords', 'themes', 'countries_covered',

            # Computed Fields
            'primary_access_method', 'spatial_precision', 'thematic_tags', 'geometry', 'geojson_footprint', 'coverage_area',

            # Related Data
            'endpoints', 'coverage',
            
            # Status & Timestamps
            'is_active', 'is_public', 'created_at', 'updated_at'
        ]
    
    def get_geometry(self, obj):
        """Return geometry from coverage model"""
        if hasattr(obj, 'coverage') and obj.coverage and obj.coverage.geometry:
            import json
            return json.loads(obj.coverage.geometry.geojson)
        return None
    
    def get_spatial_precision(self, obj):
        """Calculate spatial precision indicator based on available resolution field"""
        precision_info = {}
        
        if obj.resolution:
            precision_info['level'] = 'specified'
            precision_info['description'] = obj.resolution
        else:
            precision_info['level'] = 'unknown'
            precision_info['description'] = 'Precision not specified'
        
        return precision_info
    
    def get_thematic_tags(self, obj):
        """Generate thematic tags from classification relationships"""
        tags = []
        
        # Add classification labels as tags
        if hasattr(obj, 'classification_links'):
            tags.extend(obj.classification_links.values_list('classification__label', flat=True))
        
        return list(set(tags))  # Remove duplicates  # Remove duplicates

class DatasetDetailSerializer(DatasetNormalizedMixin, serializers.ModelSerializer):
    """
    DETAIL VIEW: Full serializer with geometry for individual dataset details
    Equivalent to Enterprise Tier with all available fields
    """
    data_source = DataSourceSerializer(read_only=True)
    quality_score = serializers.SerializerMethodField()
    download_count = serializers.SerializerMethodField()
    view_count = serializers.SerializerMethodField()
    formats_available = serializers.SerializerMethodField()
    access_methods = serializers.SerializerMethodField()
    keywords = serializers.SerializerMethodField()
    themes = serializers.SerializerMethodField()
    countries_covered = serializers.SerializerMethodField()
    primary_access_method = serializers.SerializerMethodField()
    spatial_precision = serializers.SerializerMethodField()
    thematic_tags = serializers.SerializerMethodField()
    geometry = serializers.SerializerMethodField()
    endpoints = DatasetEndpointSerializer(many=True, read_only=True)
    coverage = DatasetCoverageSerializer(read_only=True)
    
    class Meta:
        model = Dataset
        fields = [
            # Core Dataset Fields (from normalized schema)
            'id', 'title', 'description', 'data_source', 'external_id',
            'data_type', 'licensing', 'pricing', 'access_requirements', 'registration_required', 'temporal_start', 'temporal_end',
            'coordinate_system', 'resolution',
            
            # Quality Fields
            'quality_completeness', 'quality_accuracy', 'quality_currentness', 'quality_score',
            
            # Usage Metrics (via computed fields)
            'download_count', 'view_count',
            
            # Access & Classification (via computed fields)
            'access_methods', 'formats_available', 'keywords', 'themes', 'countries_covered',
            
            # Preview Images
            'preview_thumbnail', 'preview_small', 'preview_medium',
            
            # Computed Fields
            'primary_access_method', 'spatial_precision', 'thematic_tags', 'geometry',
            
            # Related Data
            'endpoints', 'coverage',
            
            # Status & Timestamps
            'is_active', 'is_public', 'created_at', 'updated_at'
        ]
    
    def get_geometry(self, obj):
        """Return geometry from coverage model"""
        if hasattr(obj, 'coverage') and obj.coverage and obj.coverage.geometry:
            import json
            return json.loads(obj.coverage.geometry.geojson)
        return None

    def get_spatial_precision(self, obj):
        """Calculate spatial precision indicator based on available resolution field"""
        precision_info = {}

        if obj.resolution:
            precision_info['level'] = 'specified'
            precision_info['description'] = obj.resolution
        else:
            precision_info['level'] = 'unknown'
            precision_info['description'] = 'Precision not specified'

        return precision_info

    def get_thematic_tags(self, obj):
        """Generate thematic tags from classification relationships"""
        tags = []

        # Add classification labels as tags
        if hasattr(obj, 'classification_links'):
            tags.extend(obj.classification_links.values_list('classification__label', flat=True))

        return list(set(tags))  # Remove duplicates

>>>>>>> origin/main
class DatasetCollectionSerializer(serializers.ModelSerializer):
    datasets = DatasetListSerializer(many=True, read_only=True)
    dataset_count = serializers.SerializerMethodField()
    
    class Meta:
        model = DatasetCollection
        fields = ['id', 'name', 'description', 'dataset_count', 'datasets']
    
    def get_dataset_count(self, obj):
<<<<<<< HEAD
        return obj.datasets.count()
=======
        return obj.datasets.count()


# STAC API Serializers (re-exported from stac.serializers)
from stac.serializers import (
    STACCatalogSerializer,
    STACItemSerializer,
    STACItemCollectionSerializer,
    STACCollectionSerializer,
)
>>>>>>> origin/main
