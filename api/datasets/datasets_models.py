from django.contrib.gis.db import models
<<<<<<< HEAD
from django.contrib.postgres.fields import ArrayField
from core.models import BaseModel, DataSource
import json

class Dataset(BaseModel):
    """Enhanced dataset model for multi-source geospatial metadata discovery"""
=======
from django.contrib.gis.db.models.functions import Distance as DistanceFunc
from django.contrib.postgres.fields import ArrayField
from core.models import BaseModel, DataSource
from datasets.models.gazetteer_extensions import GazetteerManager, CachedGazetteerManager

# Note: Dataset import removed to avoid circular import risk
# All foreign key references use string notation 'datasets.Dataset'
# If Dataset class is needed, import from datasets.models instead

import json
import hashlib
import uuid

# =====================================================================================
# WARNING: DO NOT USE LegacyDataset IN RUNTIME CODE
# =====================================================================================
# LegacyDataset is preserved ONLY for migration purposes and data transition.
# It will be REMOVED in a future version.
#
# For all new development, use: from datasets.models import Dataset
# The normalized Dataset model provides better performance and maintainability.
# 
# If you are seeing this import in your code, please migrate to the new schema:
#   - Replace LegacyDataset with Dataset
#   - Update queries to use normalized related models
#   - Review the migration guide in docs/
# =====================================================================================

class LegacyDataset(BaseModel):
    """
    Legacy wide dataset model - TEMPORARY FOR MIGRATION PURPOSES ONLY
    
    *** DO NOT USE THIS MODEL IN NEW CODE ***
    
    This is the original wide Dataset model that has been renamed to LegacyDataset
    to preserve it during the migration to the new normalized schema. This model 
    should ONLY be used by migration scripts and data migration processes.
    
    All new code should use the normalized Dataset model:
        from datasets.models import Dataset
    
    This model will be REMOVED in a future version once migration is complete.
    
    Enhanced dataset model for multi-source geospatial metadata discovery
    """
>>>>>>> origin/main
    
    # Data Type Classifications
    DATA_TYPES = [
        ('vector', 'Vector Data'),
        ('raster', 'Raster Data'), 
        ('timeseries', 'Time Series'),
        ('3d', '3D Data'),
        ('tabular', 'Tabular Data'),
        ('other', 'Other'),
    ]
    
    VECTOR_TYPES = [
        ('points', 'Points/Markers'),
        ('lines', 'Lines/Polylines'),
        ('polygons', 'Polygons/Areas'),
        ('multigeometry', 'Mixed Geometry'),
    ]
    
    ACCESS_METHODS = [
        ('download', 'Direct Download'),
        ('api', 'REST API'),
        ('wms', 'Web Map Service'),
        ('wfs', 'Web Feature Service'),
        ('wmts', 'Web Map Tile Service'),
<<<<<<< HEAD
        ('stac', 'STAC API'),
=======
        ('wcs', 'Web Coverage Service'),
        ('ogcapi', 'OGC API'),
>>>>>>> origin/main
        ('other', 'Other Method'),
    ]
    
    LICENSING = [
        ('open', 'Open Data'),
        ('commercial', 'Commercial License'),
        ('restricted', 'Restricted Use'),
        ('unknown', 'Unknown'),
    ]
    
    # Basic metadata
    title = models.CharField(max_length=500)
    description = models.TextField()
    keywords = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    
    # Enhanced data classification
    data_type = models.CharField(max_length=20, choices=DATA_TYPES, default='other')
    vector_type = models.CharField(max_length=20, choices=VECTOR_TYPES, blank=True)
    feature_types = ArrayField(models.CharField(max_length=100), blank=True, default=list)
    
    # Source information
    data_source = models.ForeignKey(DataSource, on_delete=models.CASCADE, related_name='datasets')
    external_id = models.CharField(max_length=255)  # ID from the source system
    source_url = models.URLField(blank=True)
    
    # Access and licensing
    access_methods = ArrayField(
        models.CharField(max_length=20, choices=ACCESS_METHODS),
        blank=True, 
        default=list
    )
    licensing = models.CharField(max_length=20, choices=LICENSING, default='unknown')
    license_url = models.URLField(blank=True)
    
    # Temporal extent
    temporal_start = models.DateTimeField(null=True, blank=True)
    temporal_end = models.DateTimeField(null=True, blank=True)
    update_frequency = models.CharField(max_length=100, blank=True)  # e.g., 'monthly', 'daily'
    last_updated = models.DateTimeField(null=True, blank=True)
    
    # Spatial extent (bounding box and simplified geometry for map display)
    bbox_north = models.FloatField(null=True, blank=True)
    bbox_south = models.FloatField(null=True, blank=True)
    bbox_east = models.FloatField(null=True, blank=True)
    bbox_west = models.FloatField(null=True, blank=True)
    geometry = models.GeometryField(null=True, blank=True, srid=4326)  # Simplified footprint for map
    
<<<<<<< HEAD
    # Data characteristics for discovery
    formats_available = ArrayField(models.CharField(max_length=50), blank=True, default=list)
    coordinate_system = models.CharField(max_length=50, blank=True)  # e.g., 'EPSG:4326'
    resolution_meters = models.FloatField(null=True, blank=True)  # Resolution in meters
=======
    # Geographic coverage
    countries_covered = ArrayField(
        models.CharField(max_length=3), 
        blank=True, 
        default=list,
        help_text='ISO 3166-1 alpha-3 country codes covered by this dataset'
    )
    
    # Data characteristics for discovery
    formats_available = ArrayField(models.CharField(max_length=50), blank=True, default=list)
    coordinate_system = models.CharField(max_length=50, blank=True)  # e.g., 'EPSG:4326'
    resolution = models.CharField(max_length=50, blank=True)  # Resolution specification
>>>>>>> origin/main
    scale_denominator = models.IntegerField(null=True, blank=True)  # Map scale (e.g., 25000)
    accuracy_meters = models.FloatField(null=True, blank=True)  # Positional accuracy
    
    # File size estimation (for metadata only - not storing actual data)
    estimated_file_size = models.BigIntegerField(null=True, blank=True)  # in bytes
    
    # Preview and thumbnail services
    preview_wms_url = models.URLField(blank=True)
    thumbnail_url = models.URLField(blank=True)
<<<<<<< HEAD
=======
    api_docs_url = models.URLField(blank=True, help_text="URL to API documentation for this dataset")
>>>>>>> origin/main
    
    # Quality and usage metrics
    quality_score = models.FloatField(null=True, blank=True)  # 0-100 quality rating
    download_count = models.IntegerField(default=0)
    view_count = models.IntegerField(default=0)
    
<<<<<<< HEAD
    # Additional metadata as JSON (STAC-compliant)
    stac_metadata = models.JSONField(default=dict, blank=True)
=======
    # Additional metadata as JSON (OGC-compliant)
    ogc_metadata = models.JSONField(default=dict, blank=True, help_text="OGC API compliant metadata")
    
    # OGC Service Integration
    ogc_service_url = models.URLField(blank=True, help_text="Base URL for OGC services (WMS/WFS/WMTS/WCS)")
    ogc_layer_name = models.CharField(max_length=255, blank=True, help_text="Layer name for OGC services")
    ogc_feature_type = models.CharField(max_length=255, blank=True, help_text="Feature type name for WFS")
    
    # === OS Product Categorization ===
    OS_PRODUCT_CATEGORIES = [
        ('location-addressing', 'Location & Addressing'),
        ('base-mapping', 'Base Mapping'),
        ('transport-infrastructure', 'Transport & Infrastructure'), 
        ('natural-features', 'Natural Features'),
        ('linked-data-technical', 'Linked Data & Technical'),
        ('geoscience-bgs', 'Geoscience (BGS Partnership)'),
        ('other', 'Other'),
    ]
    
    os_product_category = models.CharField(
        max_length=50,
        choices=OS_PRODUCT_CATEGORIES,
        blank=True,
        help_text="OS product category for hierarchical filtering"
    )
>>>>>>> origin/main
    
    # === ISO 19115 / INSPIRE Compliance Fields ===
    
    # Topic Categories (ISO 19115)
    TOPIC_CATEGORIES = [
        ('boundaries', 'Administrative Boundaries'),
        ('climatologyMeteorologyAtmosphere', 'Climate, Meteorology, Atmosphere'),
        ('economy', 'Economy'),
        ('elevation', 'Elevation'),
        ('environment', 'Environment'),
        ('geoscientificInformation', 'Geoscientific Information'),
        ('health', 'Health'),
        ('imageryBaseMapsEarthCover', 'Imagery, Base Maps, Earth Cover'),
        ('intelligenceMilitary', 'Intelligence, Military'),
        ('inlandWaters', 'Inland Waters'),
        ('location', 'Location'),
        ('oceans', 'Oceans'),
        ('planningCadastre', 'Planning, Cadastre'),
        ('society', 'Society'),
        ('structure', 'Structure'),
        ('transportation', 'Transportation'),
        ('utilitiesCommunication', 'Utilities, Communication'),
        ('biota', 'Biota'),
        ('farming', 'Farming'),
    ]
    
    topic_categories = ArrayField(
        models.CharField(max_length=50, choices=TOPIC_CATEGORIES),
        blank=True, 
        default=list,
        help_text="ISO 19115 topic categories"
    )
    
    # Semantic themes and tags
    themes = ArrayField(models.CharField(max_length=100), blank=True, default=list, help_text="Semantic themes (INSPIRE, domain-specific)")
    inspire_themes = ArrayField(models.CharField(max_length=100), blank=True, default=list, help_text="INSPIRE theme categories")
    semantic_tags = ArrayField(models.CharField(max_length=50), blank=True, default=list, help_text="Machine-readable semantic tags")
    
    # Data quality and lineage (ISO 19115)
    lineage_statement = models.TextField(blank=True, help_text="Data processing history and lineage")
    purpose = models.TextField(blank=True, help_text="Purpose for which the dataset was created")
    spatial_representation_type = models.CharField(max_length=50, blank=True, help_text="Vector, grid, textTable, etc.")
    
    # Additional technical metadata
    processing_level = models.CharField(max_length=50, blank=True, help_text="Processing level (L0, L1A, L1B, L2, etc.)")
    collection_id = models.CharField(max_length=255, blank=True, help_text="Parent collection identifier")
    platform = models.CharField(max_length=100, blank=True, help_text="Acquisition platform (satellite, aircraft, ground)")
    instruments = ArrayField(models.CharField(max_length=100), blank=True, default=list, help_text="Instruments used for data collection")
    
    # Contact and responsibility information (ISO 19115)
<<<<<<< HEAD
    contact_organization = models.CharField(max_length=255, blank=True)
=======
    contact_organisation = models.CharField(max_length=255, blank=True)
>>>>>>> origin/main
    contact_email = models.EmailField(blank=True)
    contact_role = models.CharField(max_length=50, blank=True, help_text="pointOfContact, owner, distributor, etc.")
    
    # Usage and access constraints
    use_limitations = models.TextField(blank=True, help_text="Legal constraints on dataset usage")
    access_constraints = models.TextField(blank=True, help_text="Access restrictions")
    other_constraints = models.TextField(blank=True, help_text="Other limitations or constraints")
    
    # Full-text search field (computed)
    search_vector = models.TextField(blank=True, help_text="Computed field for full-text search")
    
    # Status and visibility
    is_public = models.BooleanField(default=True)
    is_available = models.BooleanField(default=True)
    harvest_status = models.CharField(max_length=20, default='active')  # active, stale, error
    metadata_completeness_score = models.FloatField(null=True, blank=True, help_text="Automated metadata completeness score (0-100)")
    last_metadata_update = models.DateTimeField(auto_now=True)
    
    class Meta:
<<<<<<< HEAD
=======
        db_table = 'datasets_legacydataset'
>>>>>>> origin/main
        unique_together = ['data_source', 'external_id']
        indexes = [
            # Basic search indexes
            models.Index(fields=['title']),
            models.Index(fields=['data_type']),
            models.Index(fields=['licensing']),
            models.Index(fields=['is_public', 'is_available']),
            
            # Temporal indexes
            models.Index(fields=['temporal_start', 'temporal_end']),
            models.Index(fields=['last_updated']),
            
            # Spatial indexes (bbox for quick filtering)
            models.Index(fields=['bbox_north', 'bbox_south', 'bbox_east', 'bbox_west']),
            
            # Quality and usage indexes
            models.Index(fields=['quality_score']),
            models.Index(fields=['download_count']),
            
            # Harvest status index
            models.Index(fields=['harvest_status']),
            
            # === Enhanced metadata indexes for discovery ===
            
            # Topic and theme indexes for classification-based search
            models.Index(fields=['data_type', 'vector_type']),
            models.Index(fields=['licensing', 'is_public']),
            
            # Contact and responsibility indexes
<<<<<<< HEAD
            models.Index(fields=['contact_organization']),
=======
            models.Index(fields=['contact_organisation']),
>>>>>>> origin/main
            models.Index(fields=['contact_role']),
            
            # Technical metadata indexes
            models.Index(fields=['coordinate_system']),
<<<<<<< HEAD
            models.Index(fields=['resolution_meters']),
=======
            models.Index(fields=['resolution']),
>>>>>>> origin/main
            models.Index(fields=['scale_denominator']),
            models.Index(fields=['processing_level']),
            models.Index(fields=['platform']),
            
            # Collection and series indexes
            models.Index(fields=['collection_id']),
            models.Index(fields=['data_source', 'collection_id']),
            
            # Quality and completeness indexes
            models.Index(fields=['metadata_completeness_score']),
            models.Index(fields=['last_metadata_update']),
            models.Index(fields=['quality_score', 'metadata_completeness_score']),
            
            # Multi-field composite indexes for common query patterns
            models.Index(fields=['data_type', 'licensing', 'is_public']),
            models.Index(fields=['data_source', 'harvest_status', 'is_available']),
            models.Index(fields=['temporal_start', 'temporal_end', 'is_public']),
            models.Index(fields=['bbox_west', 'bbox_east', 'bbox_south', 'bbox_north']),
            
            # Full-text search preparation
            models.Index(fields=['search_vector']),
        ]
    
    def __str__(self):
        return self.title
    
    @property
    def bbox(self):
        """Return bounding box as list [west, south, east, north]"""
<<<<<<< HEAD
        if all([self.bbox_west, self.bbox_south, self.bbox_east, self.bbox_north]):
=======
        vals = [self.bbox_west, self.bbox_south, self.bbox_east, self.bbox_north]
        if all(v is not None for v in vals):
>>>>>>> origin/main
            return [self.bbox_west, self.bbox_south, self.bbox_east, self.bbox_north]
        return None
    
    @property
    def geojson_footprint(self):
        """Return simplified geometry as GeoJSON for map display"""
        if self.geometry:
            return {
                "type": "Feature",
                "properties": {
                    "id": str(self.id),
                    "title": self.title,
                    "data_type": self.data_type,
                    "licensing": self.licensing,
                    "source": self.data_source.name,
                },
                "geometry": json.loads(self.geometry.geojson)
            }
        return None
    
<<<<<<< HEAD
    def get_primary_access_method(self):
        """Return the primary access method for this dataset"""
        if self.access_methods:
            # Prioritize direct download, then API, then web services
            priority_order = ['download', 'api', 'stac', 'wfs', 'wms', 'wmts', 'other']
            for method in priority_order:
                if method in self.access_methods:
                    return method
            return self.access_methods[0]
        return None
    
    def increment_view_count(self):
        """Increment view count for analytics"""
        self.view_count += 1
        self.save(update_fields=['view_count'])
    
    def increment_download_count(self):
        """Increment download count for analytics"""
        self.download_count += 1
        self.save(update_fields=['download_count'])
    
    @property
    def is_current(self):
        """Check if dataset is considered current based on update frequency"""
        if not self.last_updated:
            return False
        
        from datetime import datetime, timedelta
        from django.utils import timezone
        
        now = timezone.now()
        
        # Simple freshness check - can be enhanced based on update_frequency
        if self.update_frequency:
            if 'daily' in self.update_frequency.lower():
                return (now - self.last_updated).days < 7
            elif 'weekly' in self.update_frequency.lower():
                return (now - self.last_updated).days < 30
            elif 'monthly' in self.update_frequency.lower():
                return (now - self.last_updated).days < 90
        
        # Default: consider stale if not updated in 6 months
        return (now - self.last_updated).days < 180

class DatasetAsset(BaseModel):
    """Individual assets/files within a dataset"""
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name='assets')
=======
    def increment_view_count(self):
        """
        Increment the view count for analytics.
        Uses update() to avoid race conditions and perform atomic increment.
        """
        LegacyDataset.objects.filter(id=self.id).update(view_count=models.F('view_count') + 1)
        # Refresh the instance to get the updated value
        self.refresh_from_db(fields=['view_count'])


class GlobalGazetteer(models.Model):
    """
    Global Gazetteer for worldwide geocoding and location search.
    Contains 11M+ global place names from the Global Gazetteer project,
    plus UK-specific data for enhanced local coverage.
    
    Provides fast local geocoding and reduces dependency on external services
    by offering pre-computed coordinates for places, administrative boundaries,
    and geographic features worldwide.
    """
    
    PLACE_TYPES = [
        # Existing choices for backward compatibility
        ('country', 'Country'),
        ('region', 'Region'), 
        ('city', 'City'),
        ('town', 'Town'),
        ('village', 'Village'),
        ('hamlet', 'Hamlet'),
        ('suburb', 'Suburb'),
        ('district', 'District'),
        ('county', 'County'),
        ('parish', 'Parish'),
        ('ward', 'Ward'),
        ('constituency', 'Constituency'),
        ('postcode', 'Postcode'),
        ('postcode_district', 'Postcode District'),
        ('postcode_sector', 'Postcode Sector'),
        ('postcode_unit', 'Postcode Unit'),
        ('other', 'Other'),
        # New feature types from global gazetteer
        ('mountain', 'Mountain'),
        ('lake', 'Lake'),
        ('river', 'River'),
        ('island', 'Island'),
        ('valley', 'Valley'),
        ('forest', 'Forest'),
        ('airport', 'Airport'),
        ('station', 'Station'),
        ('school', 'School'),
        ('hospital', 'Hospital'),
        ('university', 'University'),
        ('administrative', 'Administrative'),
        ('territory', 'Territory'),
        ('zone', 'Zone'),
        ('bay', 'Bay'),
        ('channel', 'Channel'),
        ('canal', 'Canal'),
        ('pass', 'Pass'),
        ('volcano', 'Volcano'),
        ('hill', 'Hill'),
        ('ridge', 'Ridge'),
        ('plain', 'Plain'),
        ('plateau', 'Plateau'),
        ('peninsula', 'Peninsula'),
        ('cape', 'Cape'),
        ('beach', 'Beach'),
        ('cliff', 'Cliff'),
        ('crater', 'Crater'),
        ('gorge', 'Gorge'),
        ('grassland', 'Grassland'),
        ('meadow', 'Meadow'),
        ('vineyard', 'Vineyard'),
        ('port', 'Port'),
        ('bridge', 'Bridge'),
        ('tunnel', 'Tunnel'),
        ('dam', 'Dam'),
        ('cemetery', 'Cemetery'),
        ('historic', 'Historic'),
        ('museum', 'Museum'),
        ('monument', 'Monument'),
        ('religious', 'Religious'),
        ('well', 'Well'),
    ]
    
    # Basic place information
    name = models.CharField(max_length=255, db_index=True, help_text='Place name')
    name_lower = models.CharField(max_length=255, db_index=True, help_text='Lowercase place name for matching')
    display_name = models.CharField(max_length=500, help_text='Full display name with hierarchy')
    place_type = models.CharField(max_length=50, choices=PLACE_TYPES, db_index=True, help_text='Type of place')
    place_class = models.CharField(max_length=50, blank=True, help_text='OSM place class')
    
    # Geographic data
    coordinates = models.PointField(srid=4326, db_index=True, help_text='Point coordinates')
    bbox_west = models.FloatField(null=True, blank=True, help_text='Bounding box west')
    bbox_south = models.FloatField(null=True, blank=True, help_text='Bounding box south')
    bbox_east = models.FloatField(null=True, blank=True, help_text='Bounding box east') 
    bbox_north = models.FloatField(null=True, blank=True, help_text='Bounding box north')
    
    # Search optimization
    buffer_km = models.FloatField(default=10.0, help_text='Suggested search buffer in km')
    importance = models.FloatField(default=0.5, help_text='Importance score (0-1)')
    population = models.BigIntegerField(null=True, blank=True, help_text='Population if known')
    geohash = models.CharField(max_length=12, blank=True, db_index=True, help_text='Geohash for spatial clustering')
    
    # Administrative hierarchy
    postcode_area = models.CharField(max_length=4, blank=True, db_index=True, help_text='Postcode area (e.g., SW, M, ME)')
    admin_level = models.IntegerField(null=True, blank=True, help_text='Administrative level')
    country = models.CharField(max_length=50, default='United Kingdom', db_index=True)
    region = models.CharField(max_length=100, blank=True, db_index=True, help_text='Region/country (England, Scotland, Wales, NI)')
    county = models.CharField(max_length=100, blank=True, db_index=True, help_text='County or equivalent')
    local_authority = models.CharField(max_length=100, blank=True, help_text='Local authority')
    
    # Global fields for international expansion
    country_code = models.CharField(max_length=3, null=True, blank=True, db_index=True, help_text='ISO country code (e.g., GB, US, FR)')
    country_name = models.CharField(max_length=100, null=True, blank=True, db_index=True, help_text='Full country name')
    admin_level_1 = models.CharField(max_length=100, null=True, blank=True, db_index=True, help_text='Top-level admin division (state/province)')
    admin_level_2 = models.CharField(max_length=100, null=True, blank=True, db_index=True, help_text='Second-level admin division (county/district)')
    admin_level_3 = models.CharField(max_length=100, null=True, blank=True, db_index=True, help_text='Third-level admin division (municipality)')
    # JSONField storing array of strings for alternate place names.
    # Uses __contains=[query] for array containment queries, supported by GIN indexes with default jsonb ops.
    alternate_names = models.JSONField(default=list, blank=True, help_text='Alternative place names in different languages')
    # JSONField storing array of strings for ISO language codes corresponding to alternate_names.
    # Uses __contains=[lang_code] for array containment queries, supported by GIN indexes with default jsonb ops.
    language_codes = models.JSONField(default=list, blank=True, help_text='ISO language codes for alternate names')
    # Flattened text field for efficient trigram/GIN indexing without subquery expressions
    alternate_names_text = models.TextField(blank=True, help_text='Flattened alternate names for efficient text search')
    data_source = models.ForeignKey('core.DataSource', on_delete=models.SET_NULL, null=True, blank=True, related_name='gazetteer_entries', help_text='Source of this gazetteer entry')
    external_id = models.CharField(max_length=255, null=True, blank=True, db_index=True, help_text='External system identifier')
    confidence_score = models.FloatField(null=True, blank=True, help_text='Confidence score 0-1 for data quality')
    
    # New fields for comprehensive feature support
    feature_class = models.CharField(
        max_length=1,
        db_index=True,
        null=True,
        blank=True,
        help_text='Global gazetteer feature class (P, A, H, T, V, L, R, S, U)'
    )
    feature_code = models.CharField(
        max_length=10,
        db_index=True,
        null=True,
        blank=True,
        help_text='Specific global gazetteer feature code (PPL, PPLA, MT, etc.)'
    )
    search_tier = models.IntegerField(
        default=3,
        db_index=True,
        help_text='Search performance tier (1=fastest, 3=comprehensive)'
    )
    elevation = models.IntegerField(
        null=True,
        blank=True,
        help_text='Elevation in meters'
    )
    timezone = models.CharField(
        max_length=50,
        blank=True,
        help_text='Timezone identifier'
    )
    modification_date = models.DateField(
        null=True,
        blank=True,
        help_text='Global gazetteer last modification date'
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True) 
    last_verified = models.DateTimeField(null=True, blank=True, help_text='Last time coordinates were verified')
    is_active = models.BooleanField(default=True, db_index=True, help_text='Whether this entry is active')
    
    # Custom managers
    objects = GazetteerManager()  # Enhanced manager with tiered search capabilities for performance-optimized queries
    gazetteer_objects = GazetteerManager()  # Explicit alias for enhanced gazetteer operations (same as objects)
    cached_objects = CachedGazetteerManager()  # Redis-cached manager for high-frequency read operations
    all_objects = models.Manager()  # Standard Django manager for unfiltered database access
    
    class Meta:
        db_table = 'datasets_globalgazetteer'
        verbose_name = 'Global Gazetteer Entry'
        verbose_name_plural = 'Global Gazetteer Entries'
        indexes = [
            models.Index(fields=['name_lower', 'place_type'], name='gazetteer_name_type_idx'),
            models.Index(fields=['postcode_area', 'name_lower'], name='gazetteer_postcode_name_idx'),
            models.Index(fields=['region', 'place_type'], name='gazetteer_region_type_idx'),
            models.Index(fields=['importance'], name='gazetteer_importance_idx'),
            models.Index(fields=['geohash'], name='gazetteer_geohash_idx'),
            # Global search indexes
            models.Index(fields=['country_code', 'name_lower'], name='gazetteer_country_name_idx'),
            models.Index(fields=['name_lower', 'admin_level_1', 'admin_level_2'], name='gazetteer_hierarchical_idx'),
            models.Index(fields=['external_id', 'data_source'], name='gazetteer_external_source_idx'),
            models.Index(fields=['confidence_score'], name='gazetteer_confidence_idx'),
            # New composite indexes for tiered search
            models.Index(fields=['search_tier', 'name_lower', 'country_code'], name='gaz_tier_name_country_idx'),
            models.Index(fields=['feature_class', 'importance', 'population'], name='gaz_feat_importance_idx'),
            models.Index(fields=['country_code', 'feature_class', 'search_tier'], name='gaz_country_feat_tier_idx'),
            # Indexes for new fields
            models.Index(fields=['feature_class'], name='gazetteer_feature_class_idx'),
            models.Index(fields=['feature_code'], name='gazetteer_feature_code_idx'),
            models.Index(fields=['search_tier'], name='gazetteer_search_tier_idx'),
        ]
    
    def save(self, *args, **kwargs):
        """Override save to automatically populate computed fields using centralized logic"""
        # Set lowercase name for case-insensitive matching
        self.name_lower = self.name.lower()
        
        # Normalize alternate names to lowercase for better matching
        if isinstance(self.alternate_names, list):
            self.alternate_names = [s.lower() for s in self.alternate_names if isinstance(s, str)]
            # Populate alternate_names_text for efficient indexing
            self.alternate_names_text = ' '.join(self.alternate_names) if self.alternate_names else ''
        else:
            self.alternate_names_text = ''
        
        # Generate geohash from coordinates
        if self.coordinates:
            from django.contrib.gis.geos import Point
            if isinstance(self.coordinates, Point):
                lon, lat = self.coordinates.x, self.coordinates.y
                self.geohash = self._generate_geohash(lat, lon, precision=8)
        
        # Use centralized computation for tier, confidence, and place_type
        # This eliminates duplication and ensures consistency across all pathways
        if self.feature_class and self.feature_code and self.name:
            try:
                from datasets.utils.globalgazetteer_utils import compute_gazetteer_fields
                
                computed_fields = compute_gazetteer_fields(
                    name=self.name,
                    feature_code=self.feature_code,
                    feature_class=self.feature_class,
                    population=self.population,
                    alternate_names=self.alternate_names if isinstance(self.alternate_names, list) else [],
                    elevation=self.elevation
                )
                
                # Apply computed values
                self.search_tier = computed_fields['search_tier']
                
                # Update place_type if not already set appropriately
                computed_place_type = computed_fields['place_type']
                if computed_place_type != 'other' and (not self.place_type or self.place_type == 'other'):
                    self.place_type = computed_place_type
                
                # Update confidence_score if calculated value is higher or not set
                computed_confidence = computed_fields['confidence_score']
                if not self.confidence_score or computed_confidence > self.confidence_score:
                    self.confidence_score = computed_confidence
                    
            except Exception as e:
                # Log warning but don't fail save operation
                import logging
                logger = logging.getLogger(__name__)
                logger.warning(f"Failed to compute fields for {self.name}: {e}")
        
        # Validate feature_class and feature_code combinations
        if self.feature_class and self.feature_code:
            valid_combinations = {
                'P': ['PPL', 'PPLA', 'PPLA2', 'PPLA3', 'PPLA4', 'PPLS', 'PPLF', 'PPLG', 'PPLH', 'PPLL', 'PPLQ', 'PPLR', 'PPLT', 'PPLW', 'PPLX', 'STLMT'],
                'A': ['ADM1', 'ADM1H', 'ADM2', 'ADM2H', 'ADM3', 'ADM3H', 'ADM4', 'ADM4H', 'ADMD', 'ADMDH', 'LTER', 'PCL', 'PCLD', 'PCLF', 'PCLH', 'PCLI', 'PCLIX', 'PCLS', 'PRSH', 'TERR', 'ZN', 'ZNB'],
                'H': ['LK', 'LKC', 'LKI', 'LKN', 'LKNI', 'LKO', 'LKS', 'LKSB', 'LKSC', 'LKSI', 'LKSN', 'LKSNI', 'LKX', 'RV', 'RVN', 'STM', 'STMA', 'STMB', 'STMC', 'STMD', 'STMH', 'STMI', 'STMIX', 'STMM', 'STMS', 'STMSB', 'STMX', 'WLL', 'WLLS', 'BAY', 'BAYS', 'BGHT', 'CHN', 'CHNN', 'CNL', 'CNLA', 'CNLB', 'CNLD', 'CNLI', 'CNLN', 'CNLQ', 'CNLSB', 'CNLX'],
                'T': ['MT', 'MTS', 'PK', 'PKS', 'PASS', 'VLC', 'VLCS', 'HLL', 'HLLS', 'SPUR', 'RDG', 'RDGE', 'RDGES', 'VAL', 'VALS', 'VALG', 'VALX', 'PLN', 'PLNS', 'PLAT', 'PLDR', 'PEN', 'PROM', 'PT', 'CAPE', 'ISL', 'ISLS', 'ISLF', 'ISLM', 'ISLX', 'ATOL', 'BAR', 'BCH', 'BCHS', 'CLF', 'CLFS', 'CRTR', 'FORD', 'GAP', 'GRGE', 'MESA', 'MOOR', 'SDL'],
                'V': ['FRST', 'FRSTF', 'GRSLD', 'GRVC', 'GRVO', 'GRVP', 'GRVPN', 'HTH', 'MDW', 'TUND', 'VEGS', 'VIN', 'VINS'],
                'S': ['AIRP', 'AIRF', 'AIRH', 'AIRS', 'SCH', 'SCHC', 'SCHT', 'UNIV', 'HSP', 'HSPC', 'HSPD', 'HSPL', 'CMT', 'CMTY', 'CTHSE', 'FIRE', 'GOVL', 'HSTS', 'HSTSM', 'LIBR', 'MKT', 'MSQE', 'MSSN', 'MNMT', 'MUS', 'OBPT', 'OBS', 'OBSR', 'PO', 'PP', 'PS', 'PSTB', 'PSTC', 'PSTP', 'PYR', 'PYRS', 'REST', 'RET', 'RLGR', 'RLG', 'SHRN', 'SPA', 'STN', 'STNB', 'STNC', 'STNE', 'STNF', 'STNI', 'STNM', 'STNR', 'STNS', 'STNT', 'STNW', 'SYG', 'THTR', 'TMB', 'TMPL', 'TOWR', 'TWO', 'WALL', 'WTRW', 'ZOO'],
                'R': ['RR', 'RRQ', 'RD', 'RDA', 'RDB', 'RDCUT', 'RDJCT', 'RJCT', 'RSTN', 'RSTNQ', 'RSTP', 'RSTPQ', 'TNL', 'TNLN', 'TNLRD', 'TNLRR', 'TNLS', 'BDG', 'BDGQ', 'CWAY', 'DAM', 'DAMQ', 'DAMS', 'DYKE', 'LOCK', 'LOCKS', 'WEIR'],
                'L': ['ANCH', 'FY', 'HBRL', 'MOLE', 'PIER', 'PIERS', 'PORT'],
                'U': []  # Undersea features
            }
            
            if self.feature_code not in valid_combinations.get(self.feature_class, []):
                # Log warning but don't fail
                import logging
                logger = logging.getLogger(__name__)
                logger.warning(f"Invalid feature combination: {self.feature_class}/{self.feature_code} for {self.name}")
        
        super().save(*args, **kwargs)
    
    def _generate_geohash(self, lat, lon, precision=8):
        """Generate geohash for spatial clustering"""
        # Simple geohash implementation for clustering
        lat_range = [-90.0, 90.0]
        lon_range = [-180.0, 180.0]
        
        geohash = ''
        bit = 0
        ch = 0
        even = True
        
        base32 = '0123456789bcdefghjkmnpqrstuvwxyz'
        
        while len(geohash) < precision:
            if even:  # longitude
                mid = (lon_range[0] + lon_range[1]) / 2
                if lon >= mid:
                    ch |= (1 << (4 - bit))
                    lon_range[0] = mid
                else:
                    lon_range[1] = mid
            else:  # latitude
                mid = (lat_range[0] + lat_range[1]) / 2
                if lat >= mid:
                    ch |= (1 << (4 - bit))
                    lat_range[0] = mid
                else:
                    lat_range[1] = mid
            
            even = not even
            
            if bit < 4:
                bit += 1
            else:
                geohash += base32[ch]
                bit = 0
                ch = 0
                
        return geohash
    
    @property
    def bbox(self):
        """Return bounding box as list [west, south, east, north]"""
        vals = [self.bbox_west, self.bbox_south, self.bbox_east, self.bbox_north]
        if all(v is not None for v in vals):
            return [self.bbox_west, self.bbox_south, self.bbox_east, self.bbox_north]
        return None
    
    @property
    def lat(self):
        """Get latitude from coordinates"""
        return self.coordinates.y if self.coordinates else None
    
    @property  
    def lon(self):
        """Get longitude from coordinates"""
        return self.coordinates.x if self.coordinates else None
    
    def __str__(self):
        return f"{self.name} ({self.place_type})"
    
    @classmethod
    def search_places(cls, query, limit=10, country_code=None, language_codes=None):
        """
        Search for places by name with fuzzy matching.
        Returns places ordered by relevance.
        
        Args:
            query: Search query string
            limit: Maximum number of results
            country_code: Optional ISO country code filter
            language_codes: Optional list of language codes for alternate name search
        """
        query_lower = query.lower().strip()
        
        # Base queryset with optional country filter
        base_qs = cls.objects.filter(is_active=True)
        if country_code:
            country_code = country_code.upper()
            base_qs = base_qs.filter(country_code__iexact=country_code)
        
        # Exact match has highest priority - get all exact matches first
        exact_matches = base_qs.filter(
            name_lower=query_lower
        ).order_by('-importance')[:limit]
        
        # If we have room for more results, fill with partial and alternate matches
        remaining_slots = limit - len(exact_matches)
        partial_matches = []
        alternate_matches = []
        
        if remaining_slots > 0:
            # Get already selected IDs to exclude from further searches
            exact_ids = list(exact_matches.values_list('id', flat=True))
            
            # Partial matches in main name
            partial_limit = max(1, remaining_slots // 2) if remaining_slots > 1 else remaining_slots
            partial_matches = base_qs.filter(
                name_lower__icontains=query_lower
            ).exclude(id__in=exact_ids).order_by('-importance')[:partial_limit]
            
            # Check if we still have room for alternate matches
            remaining_slots -= len(partial_matches)
            
            # Search alternate names if language codes provided or no other matches, and we have remaining slots
            if remaining_slots > 0 and (language_codes or (not exact_matches and not partial_matches)):
                from django.db.models import Q
                alt_filter = Q(alternate_names__contains=[query_lower])
                if language_codes:
                    lang_q = Q()
                    for lang in language_codes:
                        lang_q |= Q(language_codes__contains=[lang])
                    alt_filter &= lang_q  # require both conditions when languages provided
                
                partial_ids = list(partial_matches.values_list('id', flat=True))
                alternate_matches = base_qs.filter(alt_filter).exclude(
                    id__in=exact_ids + partial_ids
                ).order_by('-confidence_score', '-importance')[:remaining_slots]
        
        # Combine results - exact matches first, then partial, then alternate
        results = list(exact_matches) + list(partial_matches) + list(alternate_matches)
        return results[:limit]
    
    @classmethod
    def reverse_geocode(cls, lat, lon, max_distance_km=None, country_code=None):
        """
        Find the closest place to given coordinates.
        Returns the nearest gazetteer entry within max_distance_km.
        
        Args:
            lat: Latitude
            lon: Longitude
            max_distance_km: Maximum distance to search
            country_code: Optional ISO country code filter
        """
        from django.contrib.gis.geos import Point
        from django.contrib.gis.measure import Distance
        from django.conf import settings
        
        if max_distance_km is None:
            max_distance_km = getattr(settings, 'GAZETTEER_REVERSE_GEOCODE_MAX_DISTANCE_KM', 50)
        
        point = Point(lon, lat, srid=4326)
        
        # Base queryset with optional country filter
        base_qs = cls.objects.filter(is_active=True)
        if country_code:
            country_code = country_code.upper()
            base_qs = base_qs.filter(country_code__iexact=country_code)
        
        # Find places within distance, ordered by proximity
        return base_qs.filter(
            coordinates__distance_lte=(point, Distance(km=max_distance_km))
        ).annotate(
            distance=DistanceFunc('coordinates', point)
        ).order_by('distance', '-importance').first()
    
    def get_admin_hierarchy(self):
        """Return structured administrative hierarchy"""
        hierarchy = {}
        if self.admin_level_1:
            hierarchy['level_1'] = self.admin_level_1
        if self.admin_level_2:
            hierarchy['level_2'] = self.admin_level_2
        if self.admin_level_3:
            hierarchy['level_3'] = self.admin_level_3
        if self.county:
            hierarchy['county'] = self.county
        if self.region:
            hierarchy['region'] = self.region
        if self.country_name:
            hierarchy['country'] = self.country_name
        return hierarchy
    
    def get_localized_name(self, language_code):
        """Return name in specific language from alternate_names"""
        if not self.alternate_names or not language_code:
            return self.name
        
        # Check if language code is in language_codes and return corresponding alternate name
        if isinstance(self.language_codes, list) and isinstance(self.alternate_names, list):
            try:
                lang_index = self.language_codes.index(language_code)
                if lang_index < len(self.alternate_names):
                    return self.alternate_names[lang_index]
            except (ValueError, IndexError):
                pass
        
        return self.name
    
    @property
    def is_global_entry(self):
        """Check if this is a global entry (has country_code) vs legacy UK entry"""
        return bool(self.country_code)
    
    @classmethod
    def search_by_feature_type(cls, query, feature_types=None, country_code=None, limit=10):
        """
        Search within specific feature categories.
        
        Args:
            query: Search query string
            feature_types: List of feature types to search within
            country_code: Optional country code filter
            limit: Maximum number of results
        """
        base_qs = cls.objects.filter(is_active=True)
        
        if country_code:
            base_qs = base_qs.filter(country_code=country_code.upper())
        
        if feature_types:
            base_qs = base_qs.filter(place_type__in=feature_types)
        
        query_lower = query.lower()
        return base_qs.filter(
            name_lower__icontains=query_lower
        ).order_by('-importance', '-confidence_score')[:limit]
    
    @classmethod
    def search_administrative(cls, query, admin_levels=None, country_code=None, limit=10):
        """
        Find administrative boundaries and divisions.
        
        Args:
            query: Search query string
            admin_levels: List of admin levels ('1', '2', '3', 'country')
            country_code: Optional country code filter
            limit: Maximum number of results
        """
        base_qs = cls.objects.filter(is_active=True, feature_class='A')
        
        if country_code:
            base_qs = base_qs.filter(country_code=country_code.upper())
        
        if admin_levels:
            feature_codes = []
            for level in admin_levels:
                if level == '1':
                    feature_codes.append('ADM1')
                elif level == '2':
                    feature_codes.append('ADM2')
                elif level == '3':
                    feature_codes.append('ADM3')
                elif level == 'country':
                    feature_codes.extend(['PCL', 'PCLI'])
            
            if feature_codes:
                base_qs = base_qs.filter(feature_code__in=feature_codes)
        
        query_lower = query.lower()
        return base_qs.filter(
            name_lower__icontains=query_lower
        ).order_by('country_code', 'feature_code', '-importance')[:limit]
    
    @classmethod
    def search_natural_features(cls, query, feature_types=None, country_code=None, limit=10):
        """
        Find mountains, lakes, rivers, etc.
        
        Args:
            query: Search query string
            feature_types: List of natural feature types
            country_code: Optional country code filter
            limit: Maximum number of results
        """
        base_qs = cls.objects.filter(
            is_active=True,
            feature_class__in=['H', 'T', 'V']  # Hydrographic, Topographic, Vegetation
        )
        
        if country_code:
            base_qs = base_qs.filter(country_code=country_code.upper())
        
        if feature_types:
            base_qs = base_qs.filter(place_type__in=feature_types)
        
        query_lower = query.lower()
        return base_qs.filter(
            name_lower__icontains=query_lower
        ).order_by('-importance', '-elevation')[:limit]
    
    @classmethod
    def search_infrastructure(cls, query, infrastructure_types=None, country_code=None, limit=10):
        """
        Find airports, stations, schools, etc.
        
        Args:
            query: Search query string
            infrastructure_types: List of infrastructure types
            country_code: Optional country code filter
            limit: Maximum number of results
        """
        base_qs = cls.objects.filter(
            is_active=True,
            feature_class__in=['S', 'R']  # Spot features, Roads/Railways
        )
        
        if country_code:
            base_qs = base_qs.filter(country_code=country_code.upper())
        
        if infrastructure_types:
            base_qs = base_qs.filter(place_type__in=infrastructure_types)
        
        query_lower = query.lower()
        return base_qs.filter(
            name_lower__icontains=query_lower
        ).order_by('-importance')[:limit]
    
    @classmethod
    def search_comprehensive(cls, query, country_code=None, feature_classes=None, 
                           search_tier=None, max_results=20):
        """
        Full-feature search across all tiers with intelligent cascading.
        
        Args:
            query: Search query string
            country_code: Optional country code filter
            feature_classes: Optional list of feature classes to include
            search_tier: Optional tier limit (1, 2, 3)
            max_results: Maximum number of results
        """
        query_lower = query.lower()
        results = []
        
        # Build base query
        base_qs = cls.objects.filter(is_active=True)
        if country_code:
            base_qs = base_qs.filter(country_code=country_code.upper())
        if feature_classes:
            base_qs = base_qs.filter(feature_class__in=feature_classes)
        if search_tier:
            base_qs = base_qs.filter(search_tier__lte=search_tier)
        
        # Tier 1: Exact match on major cities
        tier1_results = list(
            base_qs.filter(search_tier=1, name_lower=query_lower)
            .order_by('-importance')[:max_results]
        )
        results.extend(tier1_results)
        
        if len(results) >= max_results:
            return results[:max_results]
        
        # Tier 2: Starts with match on populated places
        remaining = max_results - len(results)
        tier2_results = list(
            base_qs.filter(search_tier__lte=2, name_lower__startswith=query_lower)
            .exclude(id__in=[r.id for r in results])
            .order_by('-importance')[:remaining]
        )
        results.extend(tier2_results)
        
        if len(results) >= max_results:
            return results[:max_results]
        
        # Tier 3: Fuzzy match on all features
        remaining = max_results - len(results)
        if len(query) >= 3:  # Only fuzzy search for longer queries
            tier3_results = list(
                base_qs.filter(name_lower__icontains=query_lower)
                .exclude(id__in=[r.id for r in results])
                .order_by('-search_tier', '-importance')[:remaining]
            )
            results.extend(tier3_results)
        
        return results[:max_results]




class DatasetAsset(BaseModel):
    """Individual assets/files within a dataset"""
    dataset = models.ForeignKey('datasets.Dataset', on_delete=models.CASCADE, related_name='assets')
>>>>>>> origin/main
    key = models.CharField(max_length=100)  # Asset key (e.g., 'thumbnail', 'data')
    title = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    href = models.URLField()  # Direct link to the asset
    media_type = models.CharField(max_length=100, blank=True)
    file_size = models.BigIntegerField(null=True, blank=True)
    
    class Meta:
        unique_together = ['dataset', 'key']
    
    def __str__(self):
        return f"{self.dataset.title} - {self.key}"

class DatasetCollection(BaseModel):
    """Collections that group related datasets"""
    name = models.CharField(max_length=255)
    description = models.TextField()
<<<<<<< HEAD
    datasets = models.ManyToManyField(Dataset, related_name='collections', blank=True)
    
    def __str__(self):
        return self.name
=======
    datasets = models.ManyToManyField('datasets.Dataset', related_name='collections', blank=True)
    
    def __str__(self):
        return self.name


class OSDataPackage(BaseModel):
    """
    Ordnance Survey Premium Data Package
    
    Represents a premium data package from OS Downloads API that requires authentication.
    These are typically custom geographic extracts or specialized datasets beyond OpenData.
    """
    
    # OS API identifiers
    os_package_id = models.CharField(max_length=50, unique=True, help_text="OS Data Package ID from API")
    name = models.CharField(max_length=255, help_text="Package name from OS")
    
    # Package metadata
    product_id = models.CharField(max_length=50, help_text="OS Product ID")
    product_name = models.CharField(max_length=255, help_text="OS Product name")
    
    # Package details
    description = models.TextField(blank=True)
    created_on = models.DateField(help_text="Creation date from OS")
    
    # Geographic information
    geographic_extent = models.TextField(blank=True, help_text="Description of geographic coverage")
    coverage_area = models.CharField(max_length=255, blank=True, help_text="Coverage area identifier")
    
    # Access control
    requires_authentication = models.BooleanField(default=True)
    api_key_required = models.BooleanField(default=True)
    oauth_required = models.BooleanField(default=False)
    
    # Usage tracking
    download_count = models.IntegerField(default=0)
    last_accessed = models.DateTimeField(null=True, blank=True)
    
    # Status
    is_active = models.BooleanField(default=True)
    is_available = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'datasets_osdatapackage'
        verbose_name = 'OS Data Package'
        verbose_name_plural = 'OS Data Packages'
        indexes = [
            models.Index(fields=['os_package_id']),
            models.Index(fields=['product_id']),
            models.Index(fields=['created_on']),
            models.Index(fields=['is_active', 'is_available']),
            models.Index(fields=['coverage_area']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.os_package_id})"


class OSDataPackageVersion(BaseModel):
    """
    Specific version of an OS Data Package
    
    OS Data Packages can have multiple versions (updates, change-only, full releases).
    Each version represents a specific state of the data at a point in time.
    """
    
    SUPPLY_TYPE_CHOICES = [
        ('FULL', 'Full Dataset'),
        ('UPDATE', 'Update'),
        ('CHANGE_ONLY', 'Changes Only'),
        ('INITIAL', 'Initial Release'),
    ]
    
    # Relationships
    data_package = models.ForeignKey(OSDataPackage, on_delete=models.CASCADE, related_name='versions')
    
    # OS API identifiers
    os_version_id = models.CharField(max_length=50, help_text="OS Version ID from API")
    
    # Version metadata
    created_on = models.DateField(help_text="Version creation date from OS")
    reason = models.CharField(max_length=255, blank=True, help_text="Reason for this version")
    supply_type = models.CharField(max_length=20, choices=SUPPLY_TYPE_CHOICES, default='FULL')
    product_version = models.CharField(max_length=100, blank=True, help_text="Product version identifier")
    
    # Format and file information
    format = models.CharField(max_length=50, blank=True, help_text="Data format (CSV, Shapefile, etc.)")
    file_count = models.IntegerField(default=0, help_text="Number of files in this version")
    total_size_bytes = models.BigIntegerField(null=True, blank=True, help_text="Total size of all files")
    
    # Download information
    download_urls = models.JSONField(default=dict, blank=True, help_text="Download URLs for files")
    file_checksums = models.JSONField(default=dict, blank=True, help_text="MD5 checksums for files")
    
    # Status and tracking
    is_latest = models.BooleanField(default=False, help_text="Whether this is the latest version")
    download_count = models.IntegerField(default=0)
    last_downloaded = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'datasets_osdatapackageversion'
        verbose_name = 'OS Data Package Version'
        verbose_name_plural = 'OS Data Package Versions'
        unique_together = ['data_package', 'os_version_id']
        indexes = [
            models.Index(fields=['os_version_id']),
            models.Index(fields=['data_package', 'created_on']),
            models.Index(fields=['is_latest']),
            models.Index(fields=['supply_type']),
            models.Index(fields=['created_on']),
        ]
        ordering = ['-created_on']
    
    def __str__(self):
        return f"{self.data_package.name} v{self.os_version_id}"
    
    def save(self, *args, **kwargs):
        """Override save to ensure only one latest version per package"""
        if self.is_latest:
            # Set all other versions of this package to not latest
            OSDataPackageVersion.objects.filter(
                data_package=self.data_package,
                is_latest=True
            ).exclude(pk=self.pk).update(is_latest=False)
        
        super().save(*args, **kwargs)


class OSDownloadRequest(BaseModel):
    """
    Track download requests for OS Data (both OpenData and Premium)
    
    This model tracks user requests for OS data downloads, providing analytics
    and usage statistics for both OpenData and Premium data packages.
    """
    
    REQUEST_TYPE_CHOICES = [
        ('OPENDATA', 'OpenData Product'),
        ('PREMIUM', 'Premium Data Package'),
    ]
    
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('EXPIRED', 'Expired'),
    ]
    
    # Request identification
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    request_type = models.CharField(max_length=20, choices=REQUEST_TYPE_CHOICES)
    
    # OS API information
    os_product_id = models.CharField(max_length=100, blank=True, help_text="OS Product ID for OpenData")
    os_package_id = models.CharField(max_length=100, blank=True, help_text="OS Package ID for Premium")
    os_version_id = models.CharField(max_length=100, blank=True, help_text="OS Version ID for Premium")
    
    # Geographic filtering
    requested_areas = models.JSONField(default=list, help_text="National Grid squares requested")
    format_requested = models.CharField(max_length=100, blank=True, help_text="Format requested")
    subformat_requested = models.CharField(max_length=100, blank=True, help_text="Subformat requested")
    
    # Request details
    user_ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    referer = models.URLField(blank=True)
    
    # Download information
    download_urls = models.JSONField(default=list, help_text="Generated download URLs")
    file_count = models.IntegerField(default=0)
    total_size_bytes = models.BigIntegerField(null=True, blank=True)
    
    # Status and timing
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    requested_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, help_text="When download URLs expire")
    
    # Error handling
    error_message = models.TextField(blank=True)
    retry_count = models.IntegerField(default=0)
    
    class Meta:
        db_table = 'datasets_osdownloadrequest'
        verbose_name = 'OS Download Request'
        verbose_name_plural = 'OS Download Requests'
        indexes = [
            models.Index(fields=['request_id']),
            models.Index(fields=['request_type', 'status']),
            models.Index(fields=['os_product_id']),
            models.Index(fields=['os_package_id']),
            models.Index(fields=['requested_at']),
            models.Index(fields=['status', 'expires_at']),
        ]
        ordering = ['-requested_at']
    
    def __str__(self):
        return f"OS Download Request {self.request_id} ({self.status})"
    
    @property
    def is_expired(self):
        """Check if download URLs have expired"""
        if not self.expires_at:
            return False
        from django.utils import timezone
        return timezone.now() > self.expires_at


class DatasetViewHistory(BaseModel):
    """
    Track dataset view history for trending and analytics
    
    This model stores aggregated view data by day to enable trending analysis
    without storing individual view events for privacy.
    """
    
    dataset = models.ForeignKey('datasets.Dataset', on_delete=models.CASCADE, related_name='view_history')
    date = models.DateField(help_text="Date of the view counts")
    view_count = models.IntegerField(default=0, help_text="Number of views on this date")
    unique_viewers = models.IntegerField(default=0, help_text="Estimated unique viewers (hashed IPs)")
    
    class Meta:
        db_table = 'datasets_datasetviewhistory'
        verbose_name = 'Dataset View History'
        verbose_name_plural = 'Dataset View History'
        unique_together = ['dataset', 'date']
        indexes = [
            models.Index(fields=['dataset', 'date']),
            models.Index(fields=['date']),
            models.Index(fields=['view_count']),
        ]
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.dataset.title} - {self.date} ({self.view_count} views)"
    
    @classmethod
    def record_daily_view(cls, dataset, client_hash):
        """
        Record a view for today, aggregating by day and tracking unique viewers
        """
        from django.utils import timezone
        from django.core.cache import cache
        
        today = timezone.now().date()
        
        # Get or create today's record
        history, created = cls.objects.get_or_create(
            dataset=dataset,
            date=today,
            defaults={'view_count': 0, 'unique_viewers': 0}
        )
        
        # Check if this client has viewed today (for unique viewer tracking)
        unique_viewer_key = f"daily_viewer_{dataset.id}_{today}_{client_hash[:8]}"
        is_unique_today = not cache.get(unique_viewer_key)
        
        if is_unique_today:
            # Mark as seen today (24-hour cache)
            cache.set(unique_viewer_key, True, 86400)  # 24 hours
            history.unique_viewers = models.F('unique_viewers') + 1
        
        # Always increment view count
        history.view_count = models.F('view_count') + 1
        history.save(update_fields=['view_count', 'unique_viewers'])
        
        return history
>>>>>>> origin/main
