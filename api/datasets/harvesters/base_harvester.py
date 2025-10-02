"""
Base harvester class for modular data source integration
Provides common functionality for all harvester implementations
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
<<<<<<< HEAD
from datetime import datetime
from django.utils import timezone
from django.contrib.gis.geos import GEOSGeometry
from datasets.datasets_models import Dataset
from core.models import DataSource
import logging
=======
from datetime import datetime, date, time
from django.utils import timezone
from django.contrib.gis.geos import GEOSGeometry
from django.conf import settings
from ..models.normalized_schema import (
    Dataset, DatasetCoverage, DatasetEndpoint, DatasetCountry,
    DatasetClassification, DatasetUsage, DatasetMetadata, Country
)
from .normalized_dataset_parts import (
    HarvestedDatasetParts, DatasetCoreData, DatasetCoverageData,
    DatasetEndpointData, DatasetCountryData, DatasetClassificationData,
    DatasetUsageData, DatasetMetadataData
)
from .classification_mapper import ClassificationMapper
from .country_mapper import CountryMapper
from ..utils.licensing_detection import LicensingClassifier
from ..utils.source_specific_detection import SourceSpecificLicensingClassifier
from ..services.global_country_detection import get_country_detection_service
from ..extent_detection import detect_dataset_extent, create_geometry_from_detected_extent
from core.models import DataSource
import logging
import requests
from decimal import Decimal
from django.db import transaction
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import re
>>>>>>> origin/main

logger = logging.getLogger(__name__)


class BaseHarvester(ABC):
    """
    Abstract base class for data source harvesters
    
    Each harvester implementation should:
    1. Inherit from this class
    2. Implement required abstract methods
    3. Override optional methods as needed
    4. Follow the standardized metadata schema
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize harvester with configuration
        
        Args:
            config: Harvester-specific configuration dict
        """
<<<<<<< HEAD
        self.config = config or {}
        self.data_source = None
        self.session = None
        
        # UK geographic bounds for filtering (west, south, east, north)
        self.uk_bounds = [-8.74, 49.84, 1.96, 60.9]
        
=======
        runtime_config = config or {}
        
        # Determine harvester name from class name (strip 'Harvester' and lowercase)
        class_name = self.__class__.__name__
        if class_name.endswith('Harvester'):
            harvester_name = class_name[:-9].lower()  # Remove 'Harvester' suffix
        else:
            # Fallback to snake_case conversion if no 'Harvester' suffix
            harvester_name = re.sub(r'(?<!^)(?=[A-Z])', '_', class_name).lower()
        
        # Use runtime configuration with safe defaults (Regional Harvesting System)
        # No legacy HARVESTER_CONFIGS dependency - all config comes from harvest_by_region command
        default_config = {
            'geo_mode': 'uk_only',  # Safe fallback for direct harvester instantiation
            'allowed_countries': ['GBR'],
            'allowed_bbox': [-8.74, 49.84, 1.96, 60.9]  # UK bounding box
        }
        self.config = {**default_config, **runtime_config}
        
        # Set geographic filtering attributes
        self.geo_mode = self.config.get('geo_mode', 'uk_only')
        self.allowed_countries = self.config.get('allowed_countries', ['GBR'])
        self.allowed_bbox = self.config.get('allowed_bbox', [-8.74, 49.84, 1.96, 60.9])
        
        # Cache normalized allowed countries to avoid repeated normalization per dataset
        self._normalized_allowed_countries = [str(c).strip().upper() for c in (self.allowed_countries or []) if c]
        
        # Load performance configuration with defaults
        DEFAULT_PERF = {
            'retry_backoff_factor': 0.5,
            'max_retries': 5,
            'timeout_seconds': 30,
            'status_forcelist': [429, 500, 502, 503, 504],
            'allowed_methods': ['GET', 'HEAD'],
        }
        self.performance_config = {**DEFAULT_PERF, **settings.HARVESTER_PERFORMANCE}
        
        # Keep UK bounds as fallback for backward compatibility
        self.uk_bounds = [-8.74, 49.84, 1.96, 60.9]
        
        # Initialize session and data source
        self.data_source = None
        self.session = self._build_session()
        
        # Initialize mappers for normalized schema
        self.classification_mapper = ClassificationMapper()
        self.country_mapper = CountryMapper()
        self.licensing_classifier = SourceSpecificLicensingClassifier()
        
>>>>>>> origin/main
    @property
    @abstractmethod
    def source_name(self) -> str:
        """Return the name of this data source"""
        pass
    
    @property
    @abstractmethod
    def source_description(self) -> str:
        """Return description of this data source"""
        pass
    
    @property
    @abstractmethod
    def source_type(self) -> str:
        """Return the type of this data source (OGC, API, CSW, etc.)"""
        pass
    
    @property
    @abstractmethod
    def base_url(self) -> str:
        """Return the base URL for this data source"""
        pass
    
    @abstractmethod
    def discover_datasets(self) -> List[Dict[str, Any]]:
        """
        Discover datasets from the data source
        
        Returns:
            List of dataset metadata dictionaries
        """
        pass
    
<<<<<<< HEAD
=======
    # Optional extensibility metadata properties (override as needed)
    
    @property
    def supported_regions(self) -> List[str]:
        """
        Return list of supported regions/countries for this harvester
        
        Returns:
            List of region codes (e.g., ['GLOBAL'], ['EU'], ['GBR', 'USA'])
        """
        return ['GLOBAL']  # Default: supports global harvesting
    
    @property
    def data_categories(self) -> List[str]:
        """
        Return list of data categories provided by this harvester
        
        Returns:
            List of category names (e.g., ['satellite', 'elevation', 'climate'])
        """
        return ['general']  # Default: general category
    
    @property
    def requires_auth(self) -> bool:
        """
        Return whether this harvester requires authentication
        
        Returns:
            True if authentication is required, False otherwise
        """
        return False  # Default: no authentication required
    
    @property
    def rate_limits(self) -> Dict[str, Any]:
        """
        Return rate limiting information for this harvester
        
        Returns:
            Dictionary with rate limit details (e.g., {'requests_per_minute': 60})
        """
        return {}  # Default: no specific rate limits
    
    @property
    def update_frequency(self) -> str:
        """
        Return how frequently this data source is updated
        
        Returns:
            Update frequency description (e.g., 'daily', 'weekly', 'real-time')
        """
        return 'unknown'  # Default: unknown update frequency
    
>>>>>>> origin/main
    def get_or_create_data_source(self) -> DataSource:
        """Get or create DataSource record for this harvester"""
        if self.data_source:
            return self.data_source
            
        self.data_source, created = DataSource.objects.get_or_create(
            name=self.source_name,
            defaults={
                'description': self.source_description,
                'source_type': self.source_type,
                'base_url': self.base_url,
                'is_active': True
            }
        )
        
        if created:
            logger.info(f"Created new data source: {self.source_name}")
        
        return self.data_source
    
<<<<<<< HEAD
=======
    def standardize_to_normalized_parts(self, raw_metadata: Dict[str, Any]) -> HarvestedDatasetParts:
        """
        Standardize raw metadata to normalized dataset parts
        
        Args:
            raw_metadata: Raw metadata from the source
            
        Returns:
            HarvestedDatasetParts with data split across normalized tables
        """
        # Compute quality scores with balanced distribution
        completeness_score = self._calculate_completeness_score(raw_metadata)
        overall_quality_score = raw_metadata.get('quality_score')

        # If we have an overall quality score, distribute it across the three dimensions
        if overall_quality_score:
            base_score = max(0.0, min(1.0, overall_quality_score / 100.0))

            # Distribute quality across dimensions with slight variations
            # Completeness: Based on actual metadata completeness but influenced by overall quality
            if completeness_score:
                quality_completeness = Decimal(str(max(0.0, min(1.0, (completeness_score / 100.0 + base_score) / 2))))
            else:
                quality_completeness = Decimal(str(base_score * 0.8))  # Slightly lower if no completeness data

            # Accuracy: Primarily based on overall quality score (this represents harvester's assessment)
            quality_accuracy = Decimal(str(base_score))

            # Currentness: Based on overall quality with recency factors
            recency_factor = self._calculate_currentness_factor(raw_metadata)
            quality_currentness = Decimal(str(base_score * recency_factor))
        else:
            # Fallback to individual calculations if no overall score
            quality_completeness = Decimal(str(max(0.0, min(1.0, completeness_score / 100.0)))) if completeness_score else None
            quality_accuracy = None
            quality_currentness = Decimal('1.0')  # Default when no data available
        
        # Map vector_type for vector data
        data_type = raw_metadata.get('data_type', 'other')
        if data_type == 'vector':
            vector_type = raw_metadata.get('vector_type', 'points')  # Default to points if not specified
        else:
            vector_type = ''  # Empty string for non-vector data (blank=True but not null=True)
        
        # Detect three-dimensional licensing using automated classification
        licensing_dimensions = self._detect_licensing_dimensions(raw_metadata)

        # Extract core dataset data
        core_dataset = DatasetCoreData(
            title=raw_metadata.get('title', 'Unknown Dataset'),
            description=raw_metadata.get('description', ''),
            data_source=self.source_name,
            external_id=raw_metadata.get('external_id', raw_metadata.get('id')),
            data_type=self._map_data_type(data_type),
            vector_type=vector_type,
            licensing=licensing_dimensions.get('licensing', 'unknown'),
            pricing=licensing_dimensions.get('pricing', 'unknown'),
            access_requirements=licensing_dimensions.get('access_requirements', 'unknown'),
            temporal_start=self._parse_datetime(raw_metadata.get('temporal_start')),
            temporal_end=self._parse_datetime(raw_metadata.get('temporal_end')),
            coordinate_system=raw_metadata.get('coordinate_system', ''),
            resolution=raw_metadata.get('resolution_meters'),
            quality_completeness=quality_completeness,
            quality_accuracy=quality_accuracy,
            quality_currentness=quality_currentness,
            is_active=raw_metadata.get('is_available', True),
            is_public=raw_metadata.get('is_public', True)
        )
        
        # Extract coverage data
        coverage = None
        geometry = None
        
        # Handle geometry
        if 'geometry' in raw_metadata:
            try:
                if isinstance(raw_metadata['geometry'], str):
                    geometry = GEOSGeometry(raw_metadata['geometry'])
                elif isinstance(raw_metadata['geometry'], dict):
                    import json
                    geometry = GEOSGeometry(json.dumps(raw_metadata['geometry']))
            except Exception as e:
                logger.warning(f"Failed to parse geometry: {e}")
        
        # Create geometry from bbox if not provided
        if not geometry and 'bbox' in raw_metadata:
            bbox = raw_metadata['bbox']
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                try:
                    west, south, east, north = bbox
                    from django.contrib.gis.geos import Polygon
                    geometry = Polygon.from_bbox((west, south, east, north))
                except Exception as e:
                    logger.warning(f"Failed to create geometry from bbox: {e}")
        
        if geometry:
            # Set SRID for geometry
            geometry.srid = 4326
            
            # Compute bbox polygon from geometry extent
            bbox_polygon = None
            if geometry.extent:
                from django.contrib.gis.geos import Polygon
                bbox_polygon = Polygon.from_bbox(geometry.extent)
                bbox_polygon.srid = 4326
            
            # Compute area in km² by transforming to equal-area projection
            area_sqkm = None
            if geometry.area:
                try:
                    # Transform to World Cylindrical Equal Area (EPSG:6933) for area calculation
                    # Explicitly clone geometry first to avoid modifying original
                    geom_for_area = geometry.clone()
                    geom_for_area.transform(6933)  # Transform in-place, return value is None
                    area_sqkm = Decimal(str(geom_for_area.area / 1_000_000))  # Convert m² to km²
                except Exception as e:
                    logger.warning(f"Failed to transform geometry for area calculation: {e}")
                    area_sqkm = None
            
            coverage = DatasetCoverageData(
                geometry=geometry,
                bbox=bbox_polygon,
                area_sqkm=area_sqkm
            )
        
        # Extract endpoint data and normalize to dataclass objects
        raw_endpoints = raw_metadata.get('endpoints', [])
        endpoints = []
        for e in raw_endpoints:
            if isinstance(e, dict):
                # Normalize format names to fit database constraints
                e_copy = e.copy()
                if 'formats_available' in e_copy:
                    e_copy['formats_available'] = self._normalize_format_names(e_copy['formats_available'])
                endpoints.append(DatasetEndpointData(**e_copy))
            else:
                endpoints.append(e)
        if not endpoints:
            # Convert legacy access_methods and formats to basic endpoints
            access_methods = self._normalize_list(raw_metadata.get('access_methods', []))
            formats = self._normalize_format_names(self._normalize_list(raw_metadata.get('formats_available', [])))
            source_url = raw_metadata.get('source_url', '')
            
            if source_url:
                endpoints.append(DatasetEndpointData(
                    method='download',
                    url=source_url,
                    formats_available=formats,
                    is_primary=True
                ))
        
        # Extract country data - use parsed geometry and countries_covered
        countries = []
        if geometry is not None:
            countries = self.country_mapper.detect_countries_from_geometry(geometry)
        else:
            countries = self.country_mapper.map_countries_covered(raw_metadata.get('countries_covered', []))
        
        # Extract classification data
        classifications = self.classification_mapper.map_all_classifications(raw_metadata)
        
        # Extract usage data (defaults to zero)
        usage = DatasetUsageData()
        
        # Extract metadata
        metadata = DatasetMetadataData(
            ogc_metadata={},  # Not available in legacy schema
            source_payload=raw_metadata,  # Store entire raw metadata
            lineage=raw_metadata.get('lineage_statement', ''),
            processing_level=raw_metadata.get('processing_level', ''),
            platform=raw_metadata.get('platform', ''),
            instruments=self._normalize_list(raw_metadata.get('instruments', [])),
            contact_info={
                'organisation': raw_metadata.get('contact_organisation', ''),
                'email': raw_metadata.get('contact_email', ''),
                'role': raw_metadata.get('contact_role', '')
            }
        )
        
        return HarvestedDatasetParts(
            core_dataset=core_dataset,
            coverage=coverage,
            endpoints=endpoints,
            countries=countries,
            classifications=classifications,
            usage=usage,
            metadata=metadata
        )
    
>>>>>>> origin/main
    def standardize_metadata(self, raw_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Standardize raw metadata to our schema
        
        Args:
            raw_metadata: Raw metadata from the source
            
        Returns:
            Standardized metadata dictionary
        """
        # Default standardization - subclasses should override
        standardized = {
            'title': raw_metadata.get('title', 'Unknown Dataset'),
            'description': raw_metadata.get('description', ''),
            'external_id': raw_metadata.get('external_id', raw_metadata.get('id')),
            'data_type': self._map_data_type(raw_metadata.get('data_type', 'other')),
<<<<<<< HEAD
            'vector_type': raw_metadata.get('vector_type', ''),
=======
            'vector_type': raw_metadata.get('vector_type') or None,  # Use None for raster data
>>>>>>> origin/main
            'feature_types': self._normalize_list(raw_metadata.get('feature_types', [])),
            'keywords': self._normalize_list(raw_metadata.get('keywords', [])),
            'topic_categories': self._normalize_list(raw_metadata.get('topic_categories', [])),
            'themes': self._normalize_list(raw_metadata.get('themes', [])),
            'semantic_tags': self._normalize_list(raw_metadata.get('semantic_tags', [])),
            'inspire_themes': self._normalize_list(raw_metadata.get('inspire_themes', [])),
            'formats_available': self._normalize_list(raw_metadata.get('formats_available', [])),
            'access_methods': self._normalize_list(raw_metadata.get('access_methods', [])),
            'licensing': self._map_licensing(raw_metadata.get('licensing', 'unknown')),
            'license_url': raw_metadata.get('license_url', ''),
            'source_url': raw_metadata.get('source_url', ''),
            'coordinate_system': raw_metadata.get('coordinate_system', ''),
            'resolution_meters': self._safe_float(raw_metadata.get('resolution_meters')),
            'scale_denominator': self._safe_int(raw_metadata.get('scale_denominator')),
            'accuracy_meters': self._safe_float(raw_metadata.get('accuracy_meters')),
            'estimated_file_size': self._safe_int(raw_metadata.get('estimated_file_size')),
            'quality_score': self._safe_float(raw_metadata.get('quality_score')),
<<<<<<< HEAD
            'contact_organization': raw_metadata.get('contact_organization', ''),
=======
            'contact_organisation': raw_metadata.get('contact_organization', ''),
>>>>>>> origin/main
            'contact_email': raw_metadata.get('contact_email', ''),
            'contact_role': raw_metadata.get('contact_role', ''),
            'lineage_statement': raw_metadata.get('lineage_statement', ''),
            'purpose': raw_metadata.get('purpose', ''),
            'processing_level': raw_metadata.get('processing_level', ''),
            'platform': raw_metadata.get('platform', ''),
            'instruments': self._normalize_list(raw_metadata.get('instruments', [])),
            'collection_id': raw_metadata.get('collection_id', ''),
            'use_limitations': raw_metadata.get('use_limitations', ''),
            'access_constraints': raw_metadata.get('access_constraints', ''),
            'other_constraints': raw_metadata.get('other_constraints', ''),
            'update_frequency': raw_metadata.get('update_frequency', ''),
            'preview_wms_url': raw_metadata.get('preview_wms_url', ''),
            'thumbnail_url': raw_metadata.get('thumbnail_url', ''),
            'metadata_completeness_score': self._calculate_completeness_score(raw_metadata),
            'harvest_status': 'active',
            'is_public': raw_metadata.get('is_public', True),
            'is_available': raw_metadata.get('is_available', True),
            'last_updated': timezone.now()
        }
        
        # Handle temporal extent
        if 'temporal_start' in raw_metadata:
            standardized['temporal_start'] = self._parse_datetime(raw_metadata['temporal_start'])
        if 'temporal_end' in raw_metadata:
            standardized['temporal_end'] = self._parse_datetime(raw_metadata['temporal_end'])
            
        # Handle spatial extent
        if 'bbox' in raw_metadata:
            bbox = raw_metadata['bbox']
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
<<<<<<< HEAD
                standardized.update({
                    'bbox_west': float(bbox[0]),
                    'bbox_south': float(bbox[1]),
                    'bbox_east': float(bbox[2]),
                    'bbox_north': float(bbox[3])
                })
=======
                bbox_west = float(bbox[0])
                bbox_south = float(bbox[1])
                bbox_east = float(bbox[2])
                bbox_north = float(bbox[3])
                
                standardized.update({
                    'bbox_west': bbox_west,
                    'bbox_south': bbox_south,
                    'bbox_east': bbox_east,
                    'bbox_north': bbox_north
                })
                
                # Detect countries covered by this dataset
                try:
                    country_service = get_country_detection_service()
                    countries_covered_alpha2 = country_service.detect_countries_from_bbox(
                        bbox_west, bbox_south, bbox_east, bbox_north
                    )
                    # Convert alpha-2 to alpha-3 using CountryMapper
                    countries_covered = []
                    for alpha2_code in countries_covered_alpha2:
                        alpha3_code = self.country_mapper.convert_alpha2_to_alpha3(alpha2_code)
                        if alpha3_code:
                            countries_covered.append(alpha3_code)
                    
                    standardized['countries_covered'] = countries_covered
                    logger.debug(f"Detected {len(countries_covered)} countries for dataset {standardized.get('external_id', 'Unknown')}: {countries_covered}")
                except Exception as e:
                    logger.warning(f"Failed to detect countries for dataset {standardized.get('external_id', 'Unknown')}: {e}")
                    standardized['countries_covered'] = []
>>>>>>> origin/main
        
        # Handle geometry
        if 'geometry' in raw_metadata:
            try:
                if isinstance(raw_metadata['geometry'], str):
                    standardized['geometry'] = GEOSGeometry(raw_metadata['geometry'])
                elif isinstance(raw_metadata['geometry'], dict):
                    import json
                    standardized['geometry'] = GEOSGeometry(json.dumps(raw_metadata['geometry']))
            except Exception as e:
                logger.warning(f"Failed to parse geometry: {e}")
        
        return standardized
<<<<<<< HEAD
    
=======

    def get_dataset_extent(self, metadata: Dict[str, Any]) -> List[float]:
        """
        Get appropriate extent for dataset using scalable extent detection.

        Args:
            metadata: Dataset metadata dictionary

        Returns:
            Bounding box as [west, south, east, north]
        """
        try:
            bbox, method = detect_dataset_extent(metadata)
            external_id = metadata.get('external_id', 'unknown')
            logger.debug(f"Dataset {external_id}: extent {bbox} detected via {method}")
            return bbox
        except Exception as e:
            external_id = metadata.get('external_id', 'unknown')
            logger.error(f"Failed to detect extent for dataset {external_id}: {e}")
            # Fallback to global extent
            fallback_bbox = [-180.0, -90.0, 180.0, 90.0]
            logger.warning(f"Using global fallback extent for {external_id}: {fallback_bbox}")
            return fallback_bbox

    def create_dataset_geometry(self, metadata: Dict[str, Any]) -> str:
        """
        Create WKT geometry using detected extent.

        Args:
            metadata: Dataset metadata dictionary

        Returns:
            WKT polygon geometry string
        """
        try:
            geometry, method = create_geometry_from_detected_extent(metadata)
            external_id = metadata.get('external_id', 'unknown')
            logger.debug(f"Dataset {external_id}: geometry created via extent detection ({method})")
            return geometry
        except Exception as e:
            external_id = metadata.get('external_id', 'unknown')
            logger.error(f"Failed to create geometry for dataset {external_id}: {e}")
            # Fallback to global extent geometry
            fallback_bbox = [-180.0, -90.0, 180.0, 90.0]
            try:
                from ..extent_detection import extent_detection_service
                fallback_geometry = extent_detection_service.create_geometry_from_extent(fallback_bbox)
                logger.warning(f"Using global fallback geometry for {external_id}")
                return fallback_geometry
            except Exception as fallback_error:
                logger.error(f"Failed to create fallback geometry for {external_id}: {fallback_error}")
                # Ultimate fallback: UK bounds for backward compatibility
                uk_bounds = self.uk_bounds
                return self._create_geometry_from_bbox(uk_bounds) if hasattr(self, '_create_geometry_from_bbox') else None

>>>>>>> origin/main
    def harvest_datasets(self, dry_run: bool = False) -> int:
        """
        Main harvest method - discovers and processes datasets
        
        Args:
            dry_run: If True, only discover without creating/updating records
            
        Returns:
            Number of datasets processed
        """
        logger.info(f"Starting harvest for {self.source_name}")
        
        if dry_run:
            datasets = self.discover_datasets()
            logger.info(f"DRY RUN: Would process {len(datasets)} datasets")
            for dataset in datasets[:10]:  # Show first 10
                logger.info(f"  - {dataset.get('title', 'Unknown')} ({dataset.get('external_id', 'No ID')})")
            return len(datasets)
        
        data_source = self.get_or_create_data_source()
        discovered_datasets = self.discover_datasets()
        processed_count = 0
        
        for raw_metadata in discovered_datasets:
            try:
                standardized = self.standardize_metadata(raw_metadata)
                
<<<<<<< HEAD
                # Validate UK coverage before processing
                if not self._validate_uk_coverage(standardized):
                    logger.debug(f"Skipping dataset {standardized['external_id']} - does not cover UK")
                    continue
                
                dataset, created = Dataset.objects.update_or_create(
                    data_source=data_source,
                    external_id=standardized['external_id'],
                    defaults=standardized
                )
=======
                # Validate geographic coverage before processing
                if not self.passes_geographic_filter(standardized):
                    logger.debug(f"Skipping dataset {standardized['external_id']} - does not pass geographic filter")
                    continue
                
                # Use new normalized schema approach
                dataset_parts = self.standardize_to_normalized_parts(raw_metadata)
                dataset, created = self._upsert_normalized_dataset(data_source, dataset_parts)
>>>>>>> origin/main
                
                action = "Created" if created else "Updated"
                logger.info(f"{action} dataset: {dataset.title}")
                processed_count += 1
                
            except Exception as e:
                logger.error(f"Error processing dataset {raw_metadata.get('external_id', 'Unknown')}: {e}")
                continue
        
        # Update data source last harvested time
        data_source.last_harvested = timezone.now()
        data_source.save(update_fields=['last_harvested'])
        
        logger.info(f"Completed harvest: {processed_count} datasets processed")
        return processed_count
    
    # Helper methods
    
    def _map_data_type(self, raw_type: str) -> str:
        """Map source-specific data type to our standard types"""
        type_mapping = {
            'vector': 'vector',
            'raster': 'raster',
            'grid': 'raster',
            'image': 'raster',
            'timeseries': 'timeseries',
            'time-series': 'timeseries',
            '3d': '3d',
            'point_cloud': '3d',
            'mesh': '3d',
            'tabular': 'tabular',
            'table': 'tabular',
            'csv': 'tabular'
        }
        return type_mapping.get(raw_type.lower(), 'other')
    
<<<<<<< HEAD
    def _map_licensing(self, raw_license: str) -> str:
        """Map source-specific licensing to our standard types"""
        license_mapping = {
            'open': 'open',
            'public': 'open',
            'free': 'open',
            'commercial': 'commercial',
            'restricted': 'restricted',
            'private': 'restricted'
        }
        return license_mapping.get(raw_license.lower(), 'unknown')
=======
    def _detect_licensing_dimensions(self, raw_metadata: Dict[str, Any]) -> Dict[str, str]:
        """
        Detect all three licensing dimensions using automated classification.

        Args:
            raw_metadata: Raw metadata from the source

        Returns:
            Dictionary with licensing, pricing, and access_requirements classifications
        """
        return self.licensing_classifier.get_simplified_results(raw_metadata)

    def _map_licensing(self, raw_license: str) -> str:
        """
        Legacy method for backward compatibility - maps single license value.

        New harvesters should use _detect_licensing_dimensions() instead.
        This method provides fallback for existing harvesters.
        """
        license_mapping = {
            'open': 'open_government',  # Update to new licensing choices
            'public': 'public_domain',
            'free': 'open_government',
            'commercial': 'proprietary',
            'restricted': 'proprietary',
            'private': 'proprietary',
            'government': 'open_government',
            'academic': 'proprietary'  # Academic often has restrictions
        }
        mapped_license = license_mapping.get(raw_license.lower(), 'unknown')
        if mapped_license == 'unknown' and raw_license.lower() not in license_mapping:
            logger.warning(f"Unmapped license '{raw_license}' defaulted to 'unknown'")
        return mapped_license
>>>>>>> origin/main
    
    def _normalize_list(self, value: Any) -> List[str]:
        """Normalize value to list of strings"""
        if isinstance(value, str):
            if ',' in value:
                return [item.strip() for item in value.split(',')]
            return [value] if value else []
        elif isinstance(value, (list, tuple)):
            return [str(item) for item in value if item]
        return []
<<<<<<< HEAD
=======

    
    def _normalize_format_names(self, formats: List[str]) -> List[str]:
        """Normalize format names to human-readable format using the format_normalizer utility."""
        from datasets.utils.format_normalizer import normalize_format_list
        return normalize_format_list(formats)
>>>>>>> origin/main
    
    def _safe_float(self, value: Any) -> Optional[float]:
        """Safely convert value to float"""
        if value is None:
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None
    
    def _safe_int(self, value: Any) -> Optional[int]:
        """Safely convert value to int"""
        if value is None:
            return None
        try:
            return int(float(value))
        except (ValueError, TypeError):
            return None
    
    def _parse_datetime(self, value: Any) -> Optional[datetime]:
<<<<<<< HEAD
        """Parse datetime from various formats"""
=======
        """Parse datetime from various formats and ensure timezone-aware result.
        
        All returned datetime objects are normalized to UTC timezone for consistency.
        This ensures compatibility with Django's timezone-aware DateTimeField objects
        and provides consistent temporal data across all datasets.
        
        Supports:
        - datetime objects (aware and naive)
        - date objects (converted to start of day UTC)
        - Unix timestamps (int/float, handles seconds and milliseconds)
        - ISO8601 strings with timezone offsets
        - Various common datetime string formats
        """
>>>>>>> origin/main
        if value is None:
            return None
        
        if isinstance(value, datetime):
<<<<<<< HEAD
            return value
        
        if isinstance(value, str):
            # Try common datetime formats
=======
            # Check if already timezone-aware
            if timezone.is_aware(value):
                return value.astimezone(timezone.utc)
            else:
                # Convert naive datetime to timezone-aware using UTC
                return timezone.make_aware(value, timezone.utc)
        
        if isinstance(value, date) and not isinstance(value, datetime):
            dt = datetime.combine(value, time.min)
            return timezone.make_aware(dt, timezone.utc)
        
        if isinstance(value, (int, float)):
            # Handle Unix timestamps (supports both seconds and milliseconds)
            timestamp = value
            # If timestamp is in milliseconds (> year 2001), convert to seconds
            if timestamp > 1000000000000:  # > Jan 1, 2001 in milliseconds
                timestamp = timestamp / 1000
            
            try:
                dt = datetime.utcfromtimestamp(timestamp)
                return timezone.make_aware(dt, timezone.utc)
            except (ValueError, OSError):
                # Invalid timestamp
                return None
        
        if isinstance(value, str):
            value = value.strip()
            # Try ISO8601 parsing first for better timezone offset support
            try:
                # Normalize Z to +00:00 for fromisoformat compatibility
                iso_val = value.replace('Z', '+00:00') if value.endswith('Z') else value
                parsed = datetime.fromisoformat(iso_val)
                if timezone.is_aware(parsed):
                    return parsed.astimezone(timezone.utc)
                return timezone.make_aware(parsed, timezone.utc)
            except Exception:
                pass
            
            # Try common datetime formats with timezone support
>>>>>>> origin/main
            formats = [
                '%Y-%m-%dT%H:%M:%SZ',
                '%Y-%m-%dT%H:%M:%S.%fZ',
                '%Y-%m-%d %H:%M:%S',
                '%Y-%m-%d',
                '%Y/%m/%d',
<<<<<<< HEAD
                '%d/%m/%Y'
=======
                '%d/%m/%Y',
                '%Y-%m-%dT%H:%M:%S%z',
                '%Y-%m-%dT%H:%M:%S.%f%z',
                '%Y-%m-%dT%H:%M%z',
                '%Y-%m-%dT%H:%MZ',
                '%Y-%m-%d %H:%MZ'
>>>>>>> origin/main
            ]
            
            for fmt in formats:
                try:
<<<<<<< HEAD
                    return datetime.strptime(value, fmt)
=======
                    parsed_datetime = datetime.strptime(value, fmt)
                    # Check if parsing produced timezone-aware datetime
                    if timezone.is_aware(parsed_datetime):
                        return parsed_datetime.astimezone(timezone.utc)
                    else:
                        # Convert naive datetime to timezone-aware using UTC
                        return timezone.make_aware(parsed_datetime, timezone.utc)
>>>>>>> origin/main
                except ValueError:
                    continue
        
        return None
    
    def _calculate_completeness_score(self, metadata: Dict[str, Any]) -> float:
        """Calculate metadata completeness score (0-100)"""
        required_fields = [
            'title', 'description', 'external_id', 'data_type'
        ]
        
        important_fields = [
            'keywords', 'licensing', 'formats_available', 'coordinate_system',
<<<<<<< HEAD
            'contact_organization', 'source_url'
=======
            'contact_organisation', 'source_url'
>>>>>>> origin/main
        ]
        
        optional_fields = [
            'temporal_start', 'temporal_end', 'bbox', 'quality_score',
            'themes', 'topic_categories', 'lineage_statement'
        ]
        
        score = 0.0
        
        # Required fields (50% of score)
        required_filled = sum(1 for field in required_fields if metadata.get(field))
        score += (required_filled / len(required_fields)) * 50
        
        # Important fields (30% of score)
        important_filled = sum(1 for field in important_fields if metadata.get(field))
        score += (important_filled / len(important_fields)) * 30
        
        # Optional fields (20% of score)
        optional_filled = sum(1 for field in optional_fields if metadata.get(field))
        score += (optional_filled / len(optional_fields)) * 20
        
        return round(score, 1)
<<<<<<< HEAD
    
    def _validate_uk_coverage(self, metadata: Dict[str, Any]) -> bool:
        """
        Validate that dataset covers the United Kingdom
=======

    def _calculate_currentness_factor(self, metadata: Dict[str, Any]) -> float:
        """
        Calculate currentness factor (0.6-1.0) based on dataset recency

        Returns:
            float: Factor between 0.6 and 1.0 where 1.0 is most current
        """
        from datetime import datetime, timedelta

        # Get the most recent date available
        current_date = None
        date_fields = ['last_updated', 'updated_at', 'modified_date', 'temporal_end']

        for field in date_fields:
            if field in metadata and metadata[field]:
                try:
                    if isinstance(metadata[field], str):
                        # Try parsing common date formats
                        for date_format in ['%Y-%m-%d', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%dT%H:%M:%SZ']:
                            try:
                                current_date = datetime.strptime(metadata[field].split('T')[0], '%Y-%m-%d')
                                break
                            except ValueError:
                                continue
                    elif hasattr(metadata[field], 'date'):
                        current_date = metadata[field].date()
                    break
                except (ValueError, AttributeError):
                    continue

        if not current_date:
            # No date information, assume reasonable currentness
            return 0.8

        # Calculate age in days
        if isinstance(current_date, datetime):
            current_date = current_date.date()

        today = datetime.now().date()
        age_days = (today - current_date).days

        # Calculate currentness factor based on age
        if age_days <= 30:  # Less than 1 month
            return 1.0
        elif age_days <= 90:  # Less than 3 months
            return 0.95
        elif age_days <= 365:  # Less than 1 year
            return 0.9
        elif age_days <= 730:  # Less than 2 years
            return 0.8
        elif age_days <= 1095:  # Less than 3 years
            return 0.7
        else:  # More than 3 years
            return 0.6
    
    def passes_country_filter(self, countries_covered: List[str]) -> bool:
        """
        Check if any country in the list is in allowed_countries
        
        Args:
            countries_covered: List of ISO 3166-1 alpha-3 country codes
            
        Returns:
            True if any country is allowed, False otherwise
        """
        if not countries_covered or not self.allowed_countries:
            return True  # No filtering if either list is empty
        
        normalized_countries = [str(c).strip().upper() for c in countries_covered if c]
        normalized_allowed = self._normalized_allowed_countries
        return bool(set(normalized_countries) & set(normalized_allowed))
    
    def passes_bbox_filter(self, west: float, south: float, east: float, north: float) -> bool:
        """
        Check if bounding box intersects with allowed_bbox
        
        Args:
            west, south, east, north: Bounding box coordinates
            
        Returns:
            True if bbox intersects with allowed region, False otherwise
        """
        if not self.allowed_bbox or len(self.allowed_bbox) != 4:
            return True  # No filtering if bbox not properly configured
            
        allowed_west, allowed_south, allowed_east, allowed_north = self.allowed_bbox
        
        # Defensive validation for bbox coordinates
        try:
            # Confirm all values are numeric
            numeric_values = [west, south, east, north, allowed_west, allowed_south, allowed_east, allowed_north]
            for val in numeric_values:
                float(val)  # This will raise ValueError if not numeric
            
            # Confirm proper coordinate ordering
            if west > east or south > north or allowed_west > allowed_east or allowed_south > allowed_north:
                logging.warning(f"Invalid bbox coordinates - west > east or south > north. "
                              f"Input: west={west}, south={south}, east={east}, north={north}. "
                              f"Allowed: west={allowed_west}, south={allowed_south}, east={allowed_east}, north={allowed_north}. "
                              f"Returning True to avoid over-filtering.")
                return True
                
        except (ValueError, TypeError) as e:
            logging.warning(f"Non-numeric bbox coordinates detected: {e}. "
                          f"Input: west={west}, south={south}, east={east}, north={north}. "
                          f"Allowed: {self.allowed_bbox}. Returning True to avoid over-filtering.")
            return True
        
        # Check if bounding boxes intersect
        return not (east < allowed_west or west > allowed_east or north < allowed_south or south > allowed_north)
    
    def passes_geographic_filter(self, metadata: Dict[str, Any]) -> bool:
        """
        Check if dataset passes geographic filtering based on configuration
        
        Args:
            metadata: Dataset metadata dictionary
            
        Returns:
            True if dataset passes geographic filter, False otherwise
        """
        # Check country filter if countries_covered is available
        if 'countries_covered' in metadata and metadata['countries_covered']:
            if not self.passes_country_filter(metadata['countries_covered']):
                return False
        
        # Check bounding box filter
        # Try bbox field first
        if 'bbox' in metadata and metadata['bbox']:
            bbox = metadata['bbox']
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                west, south, east, north = bbox
                return self.passes_bbox_filter(west, south, east, north)
        
        # Try individual bbox coordinates
        bbox_fields = ['bbox_west', 'bbox_south', 'bbox_east', 'bbox_north']
        if all(field in metadata and metadata[field] is not None for field in bbox_fields):
            west = metadata['bbox_west']
            south = metadata['bbox_south']
            east = metadata['bbox_east']
            north = metadata['bbox_north']
            return self.passes_bbox_filter(west, south, east, north)
        
        # If no spatial extent data, assume it passes (let user decide)
        return True
    
    def _validate_uk_coverage(self, metadata: Dict[str, Any]) -> bool:
        """
        Wrapper for backward compatibility - validates UK coverage using new filtering system
>>>>>>> origin/main
        
        Args:
            metadata: Dataset metadata dictionary
            
        Returns:
            True if dataset covers UK, False otherwise
        """
<<<<<<< HEAD
=======
        # For backward compatibility, use passes_geographic_filter when in uk_only mode
        if self.geo_mode == 'uk_only':
            return self.passes_geographic_filter(metadata)
        
        # Fallback to old UK-specific logic for other modes
        return self._bbox_intersects_uk_fallback(metadata)
    
    def _bbox_intersects_uk_fallback(self, metadata: Dict[str, Any]) -> bool:
        """
        Fallback UK intersection check for backward compatibility
        
        Args:
            metadata: Dataset metadata dictionary
            
        Returns:
            True if dataset intersects with UK bounds, False otherwise
        """
>>>>>>> origin/main
        # Check bounding box
        if 'bbox' in metadata and metadata['bbox']:
            bbox = metadata['bbox']
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                west, south, east, north = bbox
                return self._bbox_intersects_uk(west, south, east, north)
        
        # Check individual bbox coordinates
        bbox_fields = ['bbox_west', 'bbox_south', 'bbox_east', 'bbox_north']
        if all(field in metadata and metadata[field] is not None for field in bbox_fields):
            west = metadata['bbox_west']
<<<<<<< HEAD
            south = metadata['bbox_south'] 
=======
            south = metadata['bbox_south']
>>>>>>> origin/main
            east = metadata['bbox_east']
            north = metadata['bbox_north']
            return self._bbox_intersects_uk(west, south, east, north)
        
<<<<<<< HEAD
        # If no spatial extent, assume it might cover UK (let user decide)
        return True
    
    def _bbox_intersects_uk(self, west: float, south: float, east: float, north: float) -> bool:
        """Check if bounding box intersects with UK bounds"""
        uk_west, uk_south, uk_east, uk_north = self.uk_bounds
        
        # Check if bounding boxes intersect
        return not (east < uk_west or west > uk_east or north < uk_south or south > uk_north)
=======
        # If no spatial extent, assume it might cover UK
        return True
    
    def _bbox_intersects_uk(self, west: float, south: float, east: float, north: float) -> bool:
        """Check if bounding box intersects with UK bounds (backward compatibility)"""
        uk_west, uk_south, uk_east, uk_north = self.uk_bounds
        
        # Check if bounding boxes intersect
        return not (east < uk_west or west > uk_east or north < uk_south or south > uk_north)
    
    def _build_session(self) -> requests.Session:
        """
        Build HTTP session with retry configuration
        
        Returns:
            Configured requests.Session object
        """
        session = requests.Session()
        
        # Patch session.request to apply default timeout
        original_request = session.request

        def request_with_default_timeout(method, url, **kwargs):
            kwargs.setdefault('timeout', self.performance_config['timeout_seconds'])
            return original_request(method, url, **kwargs)

        session.request = request_with_default_timeout
        session.timeout = self.performance_config['timeout_seconds']
        
        # Configure retry strategy using performance settings
        methods = frozenset(self.performance_config['allowed_methods'])
        try:
            retry_strategy = Retry(
                total=self.performance_config['max_retries'],
                backoff_factor=self.performance_config['retry_backoff_factor'],
                status_forcelist=self.performance_config['status_forcelist'],
                allowed_methods=methods,
            )
        except TypeError:
            # Fallback for older urllib3
            retry_strategy = Retry(
                total=self.performance_config['max_retries'],
                backoff_factor=self.performance_config['retry_backoff_factor'],
                status_forcelist=self.performance_config['status_forcelist'],
                method_whitelist=methods,
            )
        
        # Mount adapter with retry strategy
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount('http://', adapter)
        session.mount('https://', adapter)
        
        return session
    
    def request(self, method: str, url: str, **kwargs):
        """
        Thin wrapper that delegates to session.request()
        
        Args:
            method: HTTP method
            url: URL to request
            **kwargs: Additional arguments to pass to requests
            
        Returns:
            requests.Response object
        """
        return self.session.request(method, url, **kwargs)
    
    @transaction.atomic
    def _upsert_normalized_dataset(self, data_source, dataset_parts: HarvestedDatasetParts):
        """
        Create or update a dataset using the normalized schema
        
        Args:
            data_source: DataSource instance
            dataset_parts: HarvestedDatasetParts with all normalized data
            
        Returns:
            Tuple of (Dataset instance, created boolean)
        """
        logger.debug(f"Upserting normalized dataset: {dataset_parts.core_dataset.external_id}")
        
        # Validate input data
        if not dataset_parts or not dataset_parts.core_dataset:
            raise ValueError("dataset_parts and core_dataset are required")
        
        if not dataset_parts.core_dataset.title:
            raise ValueError("Dataset title is required")
        
        if not dataset_parts.core_dataset.external_id:
            raise ValueError("Dataset external_id is required")
        
        logger.debug(f"Dataset parts validation passed for: {dataset_parts.core_dataset.title}")
        
        try:
            # 1. Create or update core Dataset
            dataset_data = {
                'title': dataset_parts.core_dataset.title,
                'description': dataset_parts.core_dataset.description,
                'data_type': dataset_parts.core_dataset.data_type,
                'vector_type': dataset_parts.core_dataset.vector_type,
                'licensing': dataset_parts.core_dataset.licensing,
                'pricing': dataset_parts.core_dataset.pricing,
                'access_requirements': dataset_parts.core_dataset.access_requirements,
                'temporal_start': dataset_parts.core_dataset.temporal_start,
                'temporal_end': dataset_parts.core_dataset.temporal_end,
                'coordinate_system': dataset_parts.core_dataset.coordinate_system,
                'resolution': dataset_parts.core_dataset.resolution,
                'quality_completeness': dataset_parts.core_dataset.quality_completeness,
                'quality_accuracy': dataset_parts.core_dataset.quality_accuracy,
                'quality_currentness': dataset_parts.core_dataset.quality_currentness,
                'is_active': dataset_parts.core_dataset.is_active,
                'is_public': dataset_parts.core_dataset.is_public
            }
            
            dataset, created = Dataset.objects.update_or_create(
                data_source=data_source,
                external_id=dataset_parts.core_dataset.external_id,
                defaults=dataset_data
            )
            
            # 2. Create or update DatasetCoverage (one-to-one)
            try:
                if dataset_parts.coverage:
                    logger.debug(f"Creating coverage for dataset {dataset.external_id}")
                    DatasetCoverage.objects.update_or_create(
                        dataset=dataset,
                        defaults={
                            'geometry': dataset_parts.coverage.geometry,
                            'bbox': dataset_parts.coverage.bbox,
                            'area_sqkm': dataset_parts.coverage.area_sqkm
                        }
                    )
            except Exception as e:
                logger.error(f"Error creating coverage for dataset {dataset.external_id}: {e}")
                # Continue without failing the entire dataset import
            
            # 3. Create or update DatasetUsage (one-to-one)
            from types import SimpleNamespace
            usage = dataset_parts.usage or SimpleNamespace(view_count=0, download_count=0, api_call_count=0)
            DatasetUsage.objects.update_or_create(
                dataset=dataset,
                defaults={
                    'view_count': usage.view_count,
                    'download_count': usage.download_count,
                    'api_call_count': usage.api_call_count
                }
            )
            
            # 4. Create or update DatasetMetadata (one-to-one)
            def sanitize_json(obj):
                """
                Recursively sanitize objects for JSON serialization.
                Converts datetime to ISO format, Decimal to float, GEOS geometry to GeoJSON dict, dataclasses to dicts.
                """
                from datetime import datetime
                from decimal import Decimal
                from django.contrib.gis.geos import GEOSGeometry
                
                if obj is None:
                    return None
                elif hasattr(obj, '__dataclass_fields__'):  # dataclass detection
                    from dataclasses import asdict
                    return sanitize_json(asdict(obj))  # Convert dataclass to dict, then sanitize
                elif isinstance(obj, datetime):
                    return obj.isoformat()
                elif isinstance(obj, Decimal):
                    return float(obj)
                elif isinstance(obj, GEOSGeometry):
                    import json
                    return json.loads(obj.json)  # Convert to GeoJSON dict
                elif isinstance(obj, dict):
                    return {k: sanitize_json(v) for k, v in obj.items()}
                elif isinstance(obj, (list, tuple)):
                    return [sanitize_json(item) for item in obj]
                else:
                    return obj
            
            # Sanitize metadata fields before saving
            DatasetMetadata.objects.update_or_create(
                dataset=dataset,
                defaults={
                    'ogc_metadata': sanitize_json(dataset_parts.metadata.ogc_metadata),
                    'source_payload': sanitize_json(dataset_parts.metadata.source_payload),
                    'lineage': sanitize_json(dataset_parts.metadata.lineage),
                    'processing_level': sanitize_json(dataset_parts.metadata.processing_level),
                    'platform': sanitize_json(dataset_parts.metadata.platform),
                    'instruments': sanitize_json(dataset_parts.metadata.instruments),
                    'contact_info': sanitize_json(dataset_parts.metadata.contact_info)
                }
            )
            
            # 5. Replace DatasetEndpoint records (delete existing, bulk create new)
            try:
                logger.debug(f"Processing {len(dataset_parts.endpoints) if dataset_parts.endpoints else 0} endpoints for dataset {dataset.external_id}")
                
                # Build endpoint_objects in memory first
                endpoint_objects = []
                if dataset_parts.endpoints:
                    seen_endpoints = set()
                    primary_endpoint_found = False
                
                    for endpoint_data in dataset_parts.endpoints:
                        # Normalize endpoint method and URL before deduplication
                        method = endpoint_data.method.lower().strip()
                        url = endpoint_data.url.strip()
                        
                        # More careful URL normalization - preserve significant trailing slashes
                        from urllib.parse import urlparse
                        parsed_url = urlparse(url)
                        if method == 'download':
                            # For download URLs, don't strip trailing slashes as they may be significant
                            pass  # Keep URL as-is after basic strip()
                        elif parsed_url.path == '/' or parsed_url.path == '':
                            # Don't strip trailing slash when path is just '/' 
                            pass
                        else:
                            # For other methods, remove trailing slash from path
                            url = url.rstrip('/')
                        
                        # Validate method against allowed choices
                        from datasets.models.normalized_schema import DatasetEndpoint
                        allowed_methods = {choice[0] for choice in DatasetEndpoint.METHOD_CHOICES}
                        if method not in allowed_methods:
                            # Map common aliases
                            method_aliases = {
                                'tiles': 'wmts',
                                'rest': 'api',
                                'http': 'download'
                            }
                            if method in method_aliases:
                                method = method_aliases[method]
                            else:
                                logger.warning(f"Skipping endpoint with unsupported method: {method}")
                                continue
                        
                        # Deduplicate by (method, url)
                        endpoint_key = (method, url)
                        if endpoint_key in seen_endpoints:
                            continue
                        seen_endpoints.add(endpoint_key)
                        
                        # Ensure only one primary endpoint per dataset
                        is_primary = endpoint_data.is_primary and not primary_endpoint_found
                        if is_primary:
                            primary_endpoint_found = True
                    
                        try:
                            # Ensure formats_available is a list of strings
                            formats_available = []
                            if hasattr(endpoint_data, 'formats_available') and endpoint_data.formats_available:
                                if isinstance(endpoint_data.formats_available, (list, tuple)):
                                    formats_available = [str(fmt) for fmt in endpoint_data.formats_available if fmt]
                                elif isinstance(endpoint_data.formats_available, str):
                                    formats_available = [endpoint_data.formats_available]
                        
                            # Ensure layer_name is a string or None
                            layer_name = endpoint_data.layer_name
                            if layer_name is not None and not isinstance(layer_name, str):
                                layer_name = str(layer_name)
                        
                            endpoint_objects.append(DatasetEndpoint(
                                dataset=dataset,
                                method=method,  # Use normalized method
                                url=url,        # Use normalized URL
                                layer_name=layer_name,
                                formats_available=formats_available,
                                is_primary=is_primary
                            ))
                        except Exception as e:
                            logger.error(f"Error creating endpoint for dataset {dataset.external_id}: {e}")
                            continue
                
                    # Ensure we have at least one primary endpoint
                    if endpoint_objects and not primary_endpoint_found:
                        endpoint_objects[0].is_primary = True
                    
                # Only proceed with deletion and creation if we have valid endpoint objects
                if endpoint_objects:
                    DatasetEndpoint.objects.filter(dataset=dataset).delete()
                    created_endpoints = DatasetEndpoint.objects.bulk_create(endpoint_objects)

                    # Schedule format verification for new endpoints
                    self._schedule_endpoint_verification(created_endpoints)

            except Exception as e:
                logger.error(f"Error processing endpoints for dataset {dataset.external_id}: {e}")
                # Re-raise to trigger rollback
                raise
            
            # 6. Replace DatasetCountry relationships (delete existing, bulk create new)
            try:
                logger.debug(f"Processing {len(dataset_parts.countries) if dataset_parts.countries else 0} countries for dataset {dataset.external_id}")
                DatasetCountry.objects.filter(dataset=dataset).delete()
                if dataset_parts.countries:
                    country_objects = []
                    seen_countries = set()
                    for country_data in dataset_parts.countries:
                        # Skip duplicates
                        if country_data.country_code in seen_countries:
                            continue
                        seen_countries.add(country_data.country_code)
                        
                        try:
                            # Resolve Country via Country.objects.get(alpha_3_code=alpha3)
                            country = Country.objects.get(alpha_3=country_data.country_code)
                            country_objects.append(DatasetCountry(
                                dataset=dataset,
                                country=country,
                                coverage_percent=(country_data.coverage_percent if country_data.coverage_percent is not None else 100.0)
                            ))
                        except Country.DoesNotExist:
                            logger.warning(f"Country not found: {country_data.country_code}")
                            continue
                    
                    if country_objects:
                        DatasetCountry.objects.bulk_create(country_objects)
            except Exception as e:
                logger.error(f"Error processing countries for dataset {dataset.external_id}: {e}")
                # Continue without failing the entire dataset import
            
            # 7. Replace DatasetClassification relationships (delete existing, bulk create new)
            DatasetClassification.objects.filter(dataset=dataset).delete()
            if dataset_parts.classifications:
                classification_objects = []
                seen_classifications = set()
                for cls_data in dataset_parts.classifications:
                    # Deduplicate by classification id
                    classification = self.classification_mapper._get_or_create_classification(
                        cls_data.scheme, cls_data.code, cls_data.label
                    )
                    
                    if classification.id in seen_classifications:
                        continue
                    seen_classifications.add(classification.id)
                    
                    classification_objects.append(DatasetClassification(
                        dataset=dataset,
                        classification=classification,
                        confidence=cls_data.confidence,
                        is_primary=cls_data.is_primary
                    ))
                
                if classification_objects:
                    DatasetClassification.objects.bulk_create(classification_objects)
            
            logger.debug(f"Successfully upserted normalized dataset: {dataset.title}")
            return dataset, created
            
        except Exception as e:
            logger.exception(f"Error upserting normalized dataset {dataset_parts.core_dataset.external_id}: {e}")
            raise

    def _schedule_endpoint_verification(self, endpoints):
        """
        Schedule format verification for newly created endpoints.

        Args:
            endpoints: List of DatasetEndpoint instances to verify
        """
        if not endpoints:
            return

        # Check if verification is enabled in harvester config
        enable_verification = self.config.get('enable_format_verification', True)
        if not enable_verification:
            logger.debug("Format verification disabled in harvester config")
            return

        try:
            # Import here to avoid circular imports
            from ..tasks import start_endpoint_verification

            verification_count = 0
            for endpoint in endpoints:
                try:
                    # Only verify endpoints that have format claims to verify
                    if endpoint.formats_available:
                        logger.debug(f"Scheduling verification for endpoint {endpoint.id}: {endpoint.method} - {endpoint.url}")
                        start_endpoint_verification(endpoint.id)
                        verification_count += 1
                    else:
                        logger.debug(f"Skipping verification for endpoint {endpoint.id} - no formats to verify")
                except Exception as e:
                    logger.warning(f"Failed to schedule verification for endpoint {endpoint.id}: {e}")

            if verification_count > 0:
                logger.info(f"Scheduled format verification for {verification_count} endpoints")

        except Exception as e:
            logger.error(f"Error scheduling endpoint verification: {e}")
            # Don't re-raise - verification scheduling shouldn't break harvesting
>>>>>>> origin/main
