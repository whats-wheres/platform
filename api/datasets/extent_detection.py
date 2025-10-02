"""
Scalable Dataset Extent Detection System

Automatically detects appropriate geographic extents for global datasets
using multiple strategies: API queries, configuration lookups, and smart defaults.
"""
import logging
import re
from typing import Dict, List, Optional, Tuple, Any
from django.core.cache import cache
from django.utils import timezone
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

# Configuration for extent detection strategies
EXTENT_DETECTION_CONFIG = {
    # API-based detection for various providers
    'api_providers': {
        'nasa': {
            'cmr_endpoint': 'https://cmr.earthdata.nasa.gov/search/collections.json',
            'bbox_field': 'boxes',
            'auth_required': False,
            'timeout': 30
        },
        'esa': {
            'stac_endpoint': 'https://catalogue.dataspace.copernicus.eu/stac',
            'bbox_field': 'bbox',
            'auth_required': True,
            'timeout': 30
        },
        'usgs': {
            'api_endpoint': 'https://m2m.cr.usgs.gov/api/api/json/stable',
            'bbox_field': 'spatialBounds',
            'auth_required': True,
            'timeout': 30
        }
    },

    # Dataset-specific extent overrides (authoritative sources)
    'dataset_extents': {
        # USGS datasets with known authoritative extents
        'usgs-srtm-global-30m': [-180.0, -56.0, 180.0, 60.0],  # SRTM coverage: 60°N to 56°S
        'usgs-aster-gdem-v3': [-180.0, -83.0, 180.0, 83.0],    # ASTER coverage: 83°N to 83°S
        'usgs-landsat-collection-2': [-180.0, -82.0, 180.0, 82.0],  # Landsat coverage: ~82°N to 82°S
        'usgs-global-geology': [-180.0, -90.0, 180.0, 90.0],   # Geological maps: global
        'usgs-earthquake-global': [-180.0, -90.0, 180.0, 90.0], # Earthquake data: global

        # NASA datasets
        'nasa-modis-global': [-180.0, -90.0, 180.0, 90.0],     # MODIS: global coverage
        'nasa-viirs-global': [-180.0, -90.0, 180.0, 90.0],     # VIIRS: global coverage
        'nasa-gpm-precipitation': [-180.0, -90.0, 180.0, 90.0], # GPM: global precipitation

        # ESA Copernicus datasets
        'esa-sentinel-1-global': [-180.0, -90.0, 180.0, 90.0], # Sentinel-1: global coverage
        'esa-sentinel-2-global': [-180.0, -84.0, 180.0, 84.0], # Sentinel-2: 84°N to 84°S
        'esa-sentinel-3-global': [-180.0, -90.0, 180.0, 90.0], # Sentinel-3: global coverage
    },

    # Smart detection rules based on keywords in titles/descriptions
    'keyword_patterns': {
        # Global coverage patterns
        r'\bglobal\b': [-180.0, -90.0, 180.0, 90.0],
        r'\bworldwide\b': [-180.0, -90.0, 180.0, 90.0],
        r'\bplanet(ary)?\b': [-180.0, -90.0, 180.0, 90.0],
        r'\bearth\b': [-180.0, -90.0, 180.0, 90.0],

        # Specific dataset patterns
        r'\bsrtm\b': [-180.0, -56.0, 180.0, 60.0],
        r'\baster.*g?dem\b': [-180.0, -83.0, 180.0, 83.0],
        r'\blandsat\b': [-180.0, -82.0, 180.0, 82.0],
        r'\bmodis\b': [-180.0, -90.0, 180.0, 90.0],
        r'\bviirs\b': [-180.0, -90.0, 180.0, 90.0],
        r'\bsentinel-[123]\b': [-180.0, -84.0, 180.0, 84.0],

        # Data type patterns
        r'\belevation.*global\b': [-180.0, -90.0, 180.0, 90.0],
        r'\btemperature.*global\b': [-180.0, -90.0, 180.0, 90.0],
        r'\bprecipitation.*global\b': [-180.0, -90.0, 180.0, 90.0],
    },

    # Provider-specific extent hints
    'provider_defaults': {
        'nasa': [-180.0, -90.0, 180.0, 90.0],   # NASA datasets typically global
        'esa': [-180.0, -84.0, 180.0, 84.0],    # ESA typically ~84° coverage
        'usgs': [-180.0, -90.0, 180.0, 90.0],   # USGS global datasets
        'noaa': [-180.0, -90.0, 180.0, 90.0],   # NOAA typically global
    }
}


class ExtentDetectionService:
    """
    Service for automatically detecting appropriate geographic extents for datasets
    using multiple strategies with fallbacks.
    """

    def __init__(self):
        self.session = self._build_session()
        self.cache_timeout = 86400  # 24 hours cache

    def _build_session(self) -> requests.Session:
        """Build HTTP session with retry configuration"""
        session = requests.Session()

        # Configure retries
        retry_strategy = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=['GET', 'HEAD']
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount('http://', adapter)
        session.mount('https://', adapter)

        # Default headers
        session.headers.update({
            'User-Agent': 'GISDataPlatform-ExtentDetection/1.0',
            'Accept': 'application/json'
        })

        return session

    def detect_extent(self, dataset_metadata: Dict[str, Any]) -> Tuple[List[float], str]:
        """
        Detect appropriate extent for a dataset using multiple strategies.

        Args:
            dataset_metadata: Dictionary containing dataset metadata

        Returns:
            Tuple of (bbox as [west, south, east, north], detection_method)
        """
        external_id = dataset_metadata.get('external_id', 'unknown')
        title = dataset_metadata.get('title', '')
        description = dataset_metadata.get('description', '')

        logger.debug(f"Detecting extent for dataset: {external_id}")

        # Strategy 1: Check cache first
        cached_extent = self._get_cached_extent(external_id)
        if cached_extent:
            logger.debug(f"Using cached extent for {external_id}")
            return cached_extent, 'cache'

        # Strategy 2: Configuration lookup by external_id
        config_extent = self._lookup_configured_extent(external_id)
        if config_extent:
            logger.info(f"Using configured extent for {external_id}: {config_extent}")
            self._cache_extent(external_id, config_extent, 'configuration')
            return config_extent, 'configuration'

        # Strategy 3: API query (if provider supports it)
        api_extent = self._query_api_extent(dataset_metadata)
        if api_extent:
            logger.info(f"Detected extent via API for {external_id}: {api_extent}")
            self._cache_extent(external_id, api_extent, 'api')
            return api_extent, 'api'

        # Strategy 4: Smart defaults based on keywords
        keyword_extent = self._detect_from_keywords(title, description)
        if keyword_extent:
            logger.info(f"Detected extent via keywords for {external_id}: {keyword_extent}")
            self._cache_extent(external_id, keyword_extent, 'keywords')
            return keyword_extent, 'keywords'

        # Strategy 5: Provider default
        provider_extent = self._get_provider_default(dataset_metadata)
        if provider_extent:
            logger.info(f"Using provider default extent for {external_id}: {provider_extent}")
            self._cache_extent(external_id, provider_extent, 'provider_default')
            return provider_extent, 'provider_default'

        # Strategy 6: Global fallback
        global_extent = [-180.0, -90.0, 180.0, 90.0]
        logger.warning(f"Using global fallback extent for {external_id}: {global_extent}")
        self._cache_extent(external_id, global_extent, 'global_fallback')
        return global_extent, 'global_fallback'

    def _lookup_configured_extent(self, external_id: str) -> Optional[List[float]]:
        """Look up extent in configuration by external_id"""
        return EXTENT_DETECTION_CONFIG['dataset_extents'].get(external_id)

    def _query_api_extent(self, dataset_metadata: Dict[str, Any]) -> Optional[List[float]]:
        """
        Query provider API for authoritative extent data.

        This is a placeholder for future API integration.
        Implementation would query NASA CMR, ESA STAC, etc.
        """
        # TODO: Implement API queries for Phase 2
        # For now, return None to fall through to other strategies
        return None

    def _detect_from_keywords(self, title: str, description: str) -> Optional[List[float]]:
        """Detect extent from dataset title and description keywords"""
        text = f"{title} {description}".lower()

        # Check each keyword pattern
        for pattern, extent in EXTENT_DETECTION_CONFIG['keyword_patterns'].items():
            if re.search(pattern, text, re.IGNORECASE):
                logger.debug(f"Matched keyword pattern '{pattern}' in text: {text[:100]}...")
                return extent

        return None

    def _get_provider_default(self, dataset_metadata: Dict[str, Any]) -> Optional[List[float]]:
        """Get default extent based on data provider"""
        source = dataset_metadata.get('source', '').lower()
        source_name = dataset_metadata.get('source_name', '').lower()

        # Check various source fields for provider identification
        for provider, default_extent in EXTENT_DETECTION_CONFIG['provider_defaults'].items():
            if provider in source or provider in source_name:
                return default_extent

        return None

    def _get_cached_extent(self, external_id: str) -> Optional[List[float]]:
        """Get cached extent for dataset"""
        cache_key = f"dataset_extent:{external_id}"
        return cache.get(cache_key)

    def _cache_extent(self, external_id: str, extent: List[float], method: str):
        """Cache detected extent with metadata"""
        cache_key = f"dataset_extent:{external_id}"
        cache_data = {
            'extent': extent,
            'method': method,
            'timestamp': timezone.now().isoformat()
        }
        cache.set(cache_key, extent, self.cache_timeout)

        # Also cache metadata for debugging
        metadata_key = f"dataset_extent_meta:{external_id}"
        cache.set(metadata_key, cache_data, self.cache_timeout)

        logger.debug(f"Cached extent for {external_id}: {extent} via {method}")

    def create_geometry_from_extent(self, extent: List[float]) -> str:
        """
        Create WKT polygon geometry from bounding box extent.

        Args:
            extent: [west, south, east, north] coordinates

        Returns:
            WKT polygon string
        """
        if not isinstance(extent, (list, tuple)) or len(extent) != 4:
            raise ValueError(f'Extent must be a list/tuple of 4 coordinates, got: {extent}')

        try:
            west, south, east, north = [float(coord) for coord in extent]
        except (TypeError, ValueError) as e:
            raise ValueError(f'Extent coordinates must be numeric, got: {extent}') from e

        # Validate coordinate ranges
        if not (-180 <= west <= 180 and -180 <= east <= 180):
            raise ValueError(f'Longitude values must be between -180 and 180, got west={west}, east={east}')
        if not (-90 <= south <= 90 and -90 <= north <= 90):
            raise ValueError(f'Latitude values must be between -90 and 90, got south={south}, north={north}')
        if west >= east:
            raise ValueError(f'West longitude must be less than east longitude, got west={west}, east={east}')
        if south >= north:
            raise ValueError(f'South latitude must be less than north latitude, got south={south}, north={north}')

        # Create bounding box polygon coordinates
        bbox_coords = [
            [west, south],  # SW
            [east, south],  # SE
            [east, north],  # NE
            [west, north],  # NW
            [west, south],  # Close polygon
        ]

        coords_str = ", ".join(f"{lon} {lat}" for lon, lat in bbox_coords)
        return f"POLYGON(({coords_str}))"


# Global service instance
extent_detection_service = ExtentDetectionService()


def detect_dataset_extent(dataset_metadata: Dict[str, Any]) -> Tuple[List[float], str]:
    """
    Convenience function for detecting dataset extent.

    Args:
        dataset_metadata: Dictionary containing dataset metadata

    Returns:
        Tuple of (bbox as [west, south, east, north], detection_method)
    """
    return extent_detection_service.detect_extent(dataset_metadata)


def create_geometry_from_detected_extent(dataset_metadata: Dict[str, Any]) -> Tuple[str, str]:
    """
    Convenience function for creating geometry from detected extent.

    Args:
        dataset_metadata: Dictionary containing dataset metadata

    Returns:
        Tuple of (WKT geometry string, detection_method)
    """
    extent, method = detect_dataset_extent(dataset_metadata)
    geometry = extent_detection_service.create_geometry_from_extent(extent)
    return geometry, method