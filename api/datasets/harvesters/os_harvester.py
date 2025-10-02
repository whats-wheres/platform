"""
<<<<<<< HEAD
Ordnance Survey Data Hub harvester implementation
Integrates with OS open data services to harvest geospatial metadata
"""
import requests
from typing import Dict, List, Optional, Any
from django.contrib.gis.geos import GEOSGeometry, Polygon
from .base_harvester import BaseHarvester
import logging
=======
Ordnance Survey Data Hub harvester implementation.

Provides a curated catalogue of common OS Open datasets and
standardised metadata so they can be ingested by the platform.

Note: This implementation does not call the live OS APIs yet; it
returns a static catalogue tailored for the UK. Network plumbing is
kept minimal to allow future expansion.
"""
import os
import logging
from typing import Any, Dict, List, Optional

import requests
from django.contrib.gis.geos import GEOSGeometry
from .base_harvester import BaseHarvester
from .normalized_dataset_parts import DatasetEndpointData
>>>>>>> origin/main

logger = logging.getLogger(__name__)


class OSHarvester(BaseHarvester):
    """
<<<<<<< HEAD
    Harvester for Ordnance Survey Data Hub API
    Handles authentication, data discovery, and metadata extraction for OS open datasets
    """
    
    def __init__(self, api_key: Optional[str] = None):
        super().__init__({'api_key': api_key})
        self.api_key = api_key
        self.session = requests.Session()
        
        if api_key:
            self.session.headers.update({'key': api_key})
=======
    Harvester for Ordnance Survey Data Hub.

    - Exposes a standardised dataset catalogue for OS Open products.
    - Prepares minimal auth/session so future API integration is easy.
    """

    DEFAULT_LICENSE_URL = (
        "https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html"
    )
    CONTACT_ORGANISATION = "Ordnance Survey"
    CONTACT_EMAIL = "customerservices@ordnancesurvey.co.uk"
    CONTACT_ROLE = "distributor"

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        # Extract api_key from config or environment
        runtime_config = config or {}
        api_key = runtime_config.get('api_key') or os.getenv("OS_API_KEY") or os.getenv("ORDNANCE_SURVEY_API_KEY")
        
        # Call parent constructor first to set up session and configuration
        super().__init__(runtime_config)
        
        self.api_key: Optional[str] = api_key

        # Update existing session headers instead of creating new session
        # OS Data Hub typically expects the key as a query parameter, but
        # retaining the header makes it easy to stub; callers can also use
        # get_auth_params() when making requests.
        if self.api_key:
            self.session.headers.update({"key": self.api_key})

        # Precompute commonly reused geometry representations
        self._gb_bbox = list(self.uk_bounds)  # west, south, east, north
        self._gb_polygon_wkt = self._create_gb_geometry_wkt()
>>>>>>> origin/main
    
    @property
    def source_name(self) -> str:
        return "Ordnance Survey"
    
    @property
    def source_description(self) -> str:
        return "Great Britain's national mapping agency, providing accurate and up-to-date geographic data"
    
    @property
    def source_type(self) -> str:
        return "OGC"
    
    @property
    def base_url(self) -> str:
        return "https://api.os.uk"
    
<<<<<<< HEAD
=======
    # Extensibility metadata properties
    @property
    def supported_regions(self) -> List[str]:
        return ['GBR']  # Ordnance Survey covers Great Britain only
    
    @property
    def data_categories(self) -> List[str]:
        return ['mapping', 'topography', 'boundaries', 'transport', 'elevation', 'administrative']
    
    @property
    def requires_auth(self) -> bool:
        return True  # OS APIs require API key for some services
    
    @property
    def rate_limits(self) -> Dict[str, Any]:
        return {
            'requests_per_minute': 120,
            'concurrent_requests': 5,
            'timeout_seconds': 20
        }
    
    @property
    def update_frequency(self) -> str:
        return 'quarterly to annually'  # OS updates products on different schedules
    
    def get_auth_params(self) -> Dict[str, str]:
        """Return auth query params for OS API calls (if/when used)."""
        return {"key": self.api_key} if self.api_key else {}
    
>>>>>>> origin/main
    def discover_datasets(self) -> List[Dict[str, Any]]:
        """
        Discover OS open datasets
        Returns list of dataset metadata
        """
        datasets = []
        
<<<<<<< HEAD
        # OS Open Names (gazetteer data)
        datasets.append({
=======
        # Code-Point Open (Premium product requiring registration)
        datasets.append({
            'endpoints': self._generate_code_point_open_endpoints(),
            'external_id': 'code-point-open',
            'title': 'Code-Point Open',
            'description': 'Postcodes for Great Britain with precise coordinates. Contains approximately 1.7 million postcodes with National Grid coordinates. Requires free registration on OS Data Hub.',
            'data_type': 'vector',
            'vector_type': 'points',
            'feature_types': ['postcodes', 'addressing', 'location_referencing', 'postcode_centroids'],
            'topic_categories': ['location'],
            'themes': ['Location & Addressing', 'Postcode Geography'],
            'semantic_tags': ['postcodes', 'addressing', 'coordinates', 'location', 'postcode_centroids'],
            'keywords': ['postcodes', 'post codes', 'addressing', 'location', 'coordinates', 'grid reference', 'Royal Mail'],
            'formats_available': ['CSV', 'GML', 'Shapefile'],
            'licensing': 'open',
            'license_url': self.DEFAULT_LICENSE_URL,
            'access_methods': ['download'],
            'source_url': 'https://www.ordnancesurvey.co.uk/products/code-point-open',
            'coordinate_system': 'EPSG:27700',  # British National Grid
            'bbox': self._gb_bbox,
            'update_frequency': 'quarterly',
            'resolution_meters': None,  # Point data
            'quality_score': 98.0,
            'contact_organisation': self.CONTACT_ORGANISATION,
            'contact_email': self.CONTACT_EMAIL,
            'contact_role': self.CONTACT_ROLE,
            'lineage_statement': 'Derived from Royal Mail Postcode Address File (PAF) with precise National Grid coordinates calculated from postal delivery points',
            'purpose': 'To provide precise coordinates for all postcodes in Great Britain for location referencing and geographical analysis',
            'geometry': self._gb_polygon_wkt,
            'os_product_category': 'location-addressing',
            'requires_registration': True,
            'registration_info': 'Free registration required on OS Data Hub. No commercial licensing restrictions.',
            'data_size_mb': 45.2,
            'record_count': 1700000
        })
        
        # OS Open Names (gazetteer data)
        datasets.append({
            'endpoints': self._generate_os_open_names_endpoints(),
>>>>>>> origin/main
            'external_id': 'os-open-names',
            'title': 'OS Open Names',
            'description': 'A comprehensive gazetteer of place names, road names and postcodes for Great Britain',
            'data_type': 'vector',
            'vector_type': 'points',
            'feature_types': ['gazetteer', 'place_names', 'postcodes', 'settlements'],
            'topic_categories': ['location'],
            'themes': ['Administrative Geography', 'Gazetteer'],
            'semantic_tags': ['places', 'names', 'postcodes', 'settlements', 'gazetteer'],
            'keywords': ['gazetteer', 'place names', 'postcodes', 'settlements', 'addresses'],
            'formats_available': ['CSV', 'GML', 'Shapefile'],
            'licensing': 'open',
<<<<<<< HEAD
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download', 'wfs'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/open-map-names',
            'coordinate_system': 'EPSG:27700',  # British National Grid
            'bbox': [-8.74, 49.84, 1.96, 60.9],  # Great Britain bounds
            'update_frequency': 'quarterly',
            'resolution_meters': None,  # Point data
            'quality_score': 95.0,
            'contact_organization': 'Ordnance Survey',
            'contact_email': 'customerservices@ordnancesurvey.co.uk',
            'contact_role': 'distributor',
            'lineage_statement': 'Comprehensive gazetteer compiled from authoritative sources including Royal Mail, local authorities, and field surveys',
            'purpose': 'To provide a definitive gazetteer of place names and postal addresses for Great Britain',
            'geometry': self._create_gb_geometry_wkt()
=======
            'license_url': self.DEFAULT_LICENSE_URL,
            'access_methods': ['download', 'wfs'],  # Legacy field
            'source_url': 'https://www.ordnancesurvey.co.uk/products/os-open-names',
            'coordinate_system': 'EPSG:27700',  # British National Grid
            'bbox': self._gb_bbox,  # Great Britain bounds
            'update_frequency': 'quarterly',
            'resolution_meters': None,  # Point data
            'quality_score': 95.0,
            'contact_organisation': self.CONTACT_ORGANISATION,
            'contact_email': self.CONTACT_EMAIL,
            'contact_role': self.CONTACT_ROLE,
            'lineage_statement': 'Comprehensive gazetteer compiled from authoritative sources including Royal Mail, local authorities, and field surveys',
            'purpose': 'To provide a definitive gazetteer of place names and postal addresses for Great Britain',
            'geometry': self._gb_polygon_wkt,
            'os_product_category': 'location-addressing'
>>>>>>> origin/main
        })
        
        # OS Open Roads
        datasets.append({
<<<<<<< HEAD
=======
            'endpoints': self._generate_os_open_roads_endpoints(),
>>>>>>> origin/main
            'external_id': 'os-open-roads',
            'title': 'OS Open Roads',
            'description': 'Comprehensive road network dataset for Great Britain showing roads, tracks and paths',
            'data_type': 'vector',
            'vector_type': 'lines',
            'feature_types': ['roads', 'transport', 'highways', 'footpaths'],
            'topic_categories': ['transportation'],
            'themes': ['Transport Infrastructure', 'Road Network'],
            'semantic_tags': ['roads', 'transport', 'navigation', 'highways', 'paths'],
            'keywords': ['roads', 'transport', 'navigation', 'highways', 'motorways', 'footpaths'],
            'formats_available': ['GML', 'Shapefile', 'GeoPackage'],
            'licensing': 'open',
<<<<<<< HEAD
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download', 'wfs'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/open-map-roads',
            'coordinate_system': 'EPSG:27700',
            'bbox': [-8.74, 49.84, 1.96, 60.9],
=======
            'license_url': self.DEFAULT_LICENSE_URL,
            'access_methods': ['download', 'wfs'],  # Legacy field
            'source_url': 'https://www.ordnancesurvey.co.uk/products/os-open-roads',
            'coordinate_system': 'EPSG:27700',
            'bbox': self._gb_bbox,
>>>>>>> origin/main
            'update_frequency': 'quarterly',
            'resolution_meters': None,
            'scale_denominator': 250000,
            'quality_score': 98.0,
<<<<<<< HEAD
            'contact_organization': 'Ordnance Survey',
            'contact_email': 'customerservices@ordnancesurvey.co.uk',
            'contact_role': 'distributor',
            'lineage_statement': 'Derived from OS MasterMap road centerlines with classification and attribution',
            'purpose': 'To provide comprehensive road network data for navigation and transport planning',
            'geometry': self._create_gb_geometry_wkt()
=======
            'contact_organisation': self.CONTACT_ORGANISATION,
            'contact_email': self.CONTACT_EMAIL,
            'contact_role': self.CONTACT_ROLE,
            'lineage_statement': 'Derived from OS MasterMap road centerlines with classification and attribution',
            'purpose': 'To provide comprehensive road network data for navigation and transport planning',
            'geometry': self._gb_polygon_wkt,
            'os_product_category': 'transport-infrastructure'
>>>>>>> origin/main
        })
        
        # OS Terrain 5
        datasets.append({
<<<<<<< HEAD
=======
            'endpoints': self._generate_os_terrain_5_endpoints(),
>>>>>>> origin/main
            'external_id': 'os-terrain-5',
            'title': 'OS Terrain 5',
            'description': 'Digital Terrain Model (DTM) showing the shape of the ground surface at 5m resolution',
            'data_type': 'raster',
            'feature_types': ['elevation', 'terrain', 'topography', 'dtm'],
            'topic_categories': ['elevation'],
            'themes': ['Digital Elevation Model', 'Topography'],
            'semantic_tags': ['terrain', 'elevation', 'height', 'dtm', 'topography'],
            'keywords': ['elevation', 'terrain', 'topography', 'height', 'DTM', 'digital terrain model'],
            'formats_available': ['ASCII Grid', 'GeoTIFF'],
            'licensing': 'open',
<<<<<<< HEAD
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/terrain-5',
            'coordinate_system': 'EPSG:27700',
            'bbox': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'annually',
            'resolution_meters': 5.0,
            'quality_score': 90.0,
            'contact_organization': 'Ordnance Survey',
            'contact_email': 'customerservices@ordnancesurvey.co.uk',
            'contact_role': 'distributor',
            'lineage_statement': 'Derived from stereoscopic aerial photography and LiDAR data with automated processing and manual verification',
            'purpose': 'To provide accurate elevation data for flood modeling, landscape analysis, and 3D visualization',
            'geometry': self._create_gb_geometry_wkt()
=======
            'license_url': self.DEFAULT_LICENSE_URL,
            'access_methods': ['download'],  # Legacy field
            'source_url': 'https://www.ordnancesurvey.co.uk/products/os-terrain-5',
            'coordinate_system': 'EPSG:27700',
            'bbox': self._gb_bbox,
            'update_frequency': 'annually',
            'resolution_meters': 5.0,
            'quality_score': 90.0,
            'contact_organisation': self.CONTACT_ORGANISATION,
            'contact_email': self.CONTACT_EMAIL,
            'contact_role': self.CONTACT_ROLE,
            'lineage_statement': 'Derived from stereoscopic aerial photography and LiDAR data with automated processing and manual verification',
            'purpose': 'To provide accurate elevation data for flood modeling, landscape analysis, and 3D visualization',
            'geometry': self._gb_polygon_wkt,
            'os_product_category': 'natural-features'
>>>>>>> origin/main
        })
        
        # OS Boundary-Line
        datasets.append({
<<<<<<< HEAD
=======
            'endpoints': self._generate_os_boundary_line_endpoints(),
>>>>>>> origin/main
            'external_id': 'os-boundary-line',
            'title': 'OS Boundary-Line',
            'description': 'Administrative and electoral boundaries for Great Britain',
            'data_type': 'vector',
            'vector_type': 'polygons',
            'feature_types': ['boundaries', 'administrative', 'electoral', 'counties', 'parishes'],
            'topic_categories': ['boundaries'],
            'themes': ['Administrative Boundaries', 'Electoral Geography'],
            'semantic_tags': ['boundaries', 'admin', 'electoral', 'governance', 'parish'],
            'keywords': ['boundaries', 'administrative', 'electoral', 'counties', 'parishes', 'governance'],
            'formats_available': ['Shapefile', 'GML', 'MapInfo TAB'],
            'licensing': 'open',
<<<<<<< HEAD
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/boundaryline',
            'coordinate_system': 'EPSG:27700',
            'bbox': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'quarterly',
            'resolution_meters': None,
            'quality_score': 95.0,
            'contact_organization': 'Ordnance Survey',
            'contact_email': 'customerservices@ordnancesurvey.co.uk',
            'contact_role': 'distributor',
            'lineage_statement': 'Maintained from authoritative sources including Boundary Commission, Electoral Commission, and local authorities',
            'purpose': 'To provide definitive administrative and electoral boundaries for governance and statistical purposes',
            'geometry': self._create_gb_geometry_wkt()
=======
            'license_url': self.DEFAULT_LICENSE_URL,
            'access_methods': ['download'],  # Legacy field
            'source_url': 'https://www.ordnancesurvey.co.uk/products/boundary-line',
            'coordinate_system': 'EPSG:27700',
            'bbox': self._gb_bbox,
            'update_frequency': 'quarterly',
            'resolution_meters': None,
            'quality_score': 95.0,
            'contact_organisation': self.CONTACT_ORGANISATION,
            'contact_email': self.CONTACT_EMAIL,
            'contact_role': self.CONTACT_ROLE,
            'lineage_statement': 'Maintained from authoritative sources including Boundary Commission, Electoral Commission, and local authorities',
            'purpose': 'To provide definitive administrative and electoral boundaries for governance and statistical purposes',
            'geometry': self._gb_polygon_wkt,
            'os_product_category': 'base-mapping'
>>>>>>> origin/main
        })
        
        # OS Open Map - Local
        datasets.append({
<<<<<<< HEAD
=======
            'endpoints': self._generate_os_open_map_local_endpoints(),
>>>>>>> origin/main
            'external_id': 'os-open-map-local',
            'title': 'OS Open Map - Local',
            'description': 'Detailed street-level mapping showing buildings, roads, paths, railways, water and land features',
            'data_type': 'vector',
            'vector_type': 'multigeometry',
            'feature_types': ['buildings', 'roads', 'water', 'railways', 'land_use'],
            'topic_categories': ['imageryBaseMapsEarthCover', 'structure', 'transportation'],
            'themes': ['Topographic Mapping', 'Base Mapping', 'Infrastructure'],
            'semantic_tags': ['buildings', 'infrastructure', 'mapping', 'topographic', 'detailed'],
            'keywords': ['mapping', 'buildings', 'roads', 'topographic', 'infrastructure', 'detailed'],
            'formats_available': ['GML', 'Shapefile', 'GeoPackage'],
            'licensing': 'open',
<<<<<<< HEAD
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download', 'wms'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/open-map-local',
            'coordinate_system': 'EPSG:27700',
            'bbox': [-8.74, 49.84, 1.96, 60.9],
=======
            'license_url': self.DEFAULT_LICENSE_URL,
            'access_methods': ['download', 'wms'],  # Legacy field
            'source_url': 'https://www.ordnancesurvey.co.uk/products/os-open-map-local',
            'coordinate_system': 'EPSG:27700',
            'bbox': self._gb_bbox,
>>>>>>> origin/main
            'update_frequency': 'biannually',
            'resolution_meters': None,
            'scale_denominator': 10000,
            'quality_score': 98.0,
            'preview_wms_url': 'https://api.os.uk/maps/raster/v1/zxy/Light_3857/{z}/{x}/{y}.png',
<<<<<<< HEAD
            'contact_organization': 'Ordnance Survey',
            'contact_email': 'customerservices@ordnancesurvey.co.uk',
            'contact_role': 'distributor',
            'lineage_statement': 'Derived from OS MasterMap with generalization and styling for local scale mapping',
            'purpose': 'To provide detailed local scale mapping for planning, navigation, and general mapping applications',
            'geometry': self._create_gb_geometry_wkt()
=======
            'contact_organisation': self.CONTACT_ORGANISATION,
            'contact_email': self.CONTACT_EMAIL,
            'contact_role': self.CONTACT_ROLE,
            'lineage_statement': 'Derived from OS MasterMap with generalization and styling for local scale mapping',
            'purpose': 'To provide detailed local scale mapping for planning, navigation, and general mapping applications',
            'geometry': self._gb_polygon_wkt,
            'os_product_category': 'base-mapping'
>>>>>>> origin/main
        })
        
        return datasets
    
    def _create_gb_geometry_wkt(self) -> str:
<<<<<<< HEAD
        """Create simplified WKT geometry for Great Britain"""
        # Simplified bounding box for Great Britain
        bbox_coords = [
            [-8.74, 49.84],  # SW corner
            [1.96, 49.84],   # SE corner  
            [1.96, 60.9],    # NE corner
            [-8.74, 60.9],   # NW corner
            [-8.74, 49.84]   # Close polygon
        ]
        
        coords_str = ', '.join([f'{lon} {lat}' for lon, lat in bbox_coords])
        return f"POLYGON(({coords_str}))"
=======
        """Create simplified WKT polygon for Great Britain from `self.uk_bounds`.

        Uses a rectangular envelope: west, south, east, north (WGS84).
        """
        west, south, east, north = self.uk_bounds
        bbox_coords = [
            [west, south],  # SW
            [east, south],  # SE
            [east, north],  # NE
            [west, north],  # NW
            [west, south],  # Close
        ]

        coords_str = ", ".join(f"{lon} {lat}" for lon, lat in bbox_coords)
        return f"POLYGON(({coords_str}))"
    
    def _generate_os_open_names_endpoints(self) -> List[DatasetEndpointData]:
        """Generate comprehensive endpoint data for OS Open Names."""
        endpoints = []
        
        # Primary download endpoint
        endpoints.append(DatasetEndpointData(
            method='download',
            url='https://api.os.uk/downloads/v1/products/OpenNames/downloads',
            formats_available=['application/zip', 'text/csv', 'application/gml+xml'],
            is_primary=True
        ))
        
        # WFS endpoint
        endpoints.append(DatasetEndpointData(
            method='wfs',
            url='https://api.os.uk/features/v1/wfs',
            layer_name='ofa:named_place',
            formats_available=['application/gml+xml', 'application/json'],
            is_primary=False
        ))
        
        # API endpoint for programmatic access
        endpoints.append(DatasetEndpointData(
            method='api',
            url='https://api.os.uk/search/names/v1/find',
            formats_available=['application/json'],
            is_primary=False
        ))
        
        return endpoints

    
    def _generate_code_point_open_endpoints(self) -> List[DatasetEndpointData]:
        """Generate comprehensive endpoint data for Code-Point Open."""
        endpoints = []
        
        # Primary download endpoint - requires registration
        endpoints.append(DatasetEndpointData(
            method='download',
            url='https://osdatahub.os.uk/downloads/open/CodePointOpen',
            formats_available=['application/zip', 'text/csv', 'application/gml+xml', 'application/x-esri-shapefile'],
            is_primary=True
        ))
        
        # Alternative download - API access for registered users
        endpoints.append(DatasetEndpointData(
            method='api',
            url='https://api.os.uk/downloads/v1/products/CodePointOpen/downloads',
            formats_available=['application/zip', 'text/csv'],
            is_primary=False
        ))
        
        return endpoints
    
    def _generate_os_open_roads_endpoints(self) -> List[DatasetEndpointData]:
        """Generate comprehensive endpoint data for OS Open Roads."""
        endpoints = []
        
        # Primary download endpoint
        endpoints.append(DatasetEndpointData(
            method='download',
            url='https://api.os.uk/downloads/v1/products/OpenRoads/downloads',
            formats_available=['application/zip', 'application/gml+xml', 'application/x-esri-shapefile'],
            is_primary=True
        ))
        
        # WFS endpoint
        endpoints.append(DatasetEndpointData(
            method='wfs',
            url='https://api.os.uk/features/v1/wfs',
            layer_name='ofa:road_link',
            formats_available=['application/gml+xml', 'application/json'],
            is_primary=False
        ))
        
        # Alternative WFS for road nodes
        endpoints.append(DatasetEndpointData(
            method='wfs',
            url='https://api.os.uk/features/v1/wfs',
            layer_name='ofa:road_node',
            formats_available=['application/gml+xml', 'application/json'],
            is_primary=False
        ))
        
        return endpoints
    
    def _generate_os_terrain_5_endpoints(self) -> List[DatasetEndpointData]:
        """Generate comprehensive endpoint data for OS Terrain 5."""
        endpoints = []
        
        # Primary download endpoint
        endpoints.append(DatasetEndpointData(
            method='download',
            url='https://api.os.uk/downloads/v1/products/Terrain5/downloads',
            formats_available=['application/zip', 'image/tiff', 'text/plain'],
            is_primary=True
        ))
        
        # WCS endpoint for coverage access
        endpoints.append(DatasetEndpointData(
            method='wcs',
            url='https://api.os.uk/maps/raster/v1/wcs',
            layer_name='Terrain_5',
            formats_available=['image/tiff', 'application/gml+xml'],
            is_primary=False
        ))
        
        return endpoints
    
    def _generate_os_boundary_line_endpoints(self) -> List[DatasetEndpointData]:
        """Generate comprehensive endpoint data for OS Boundary-Line."""
        endpoints = []
        
        # Primary download endpoint
        endpoints.append(DatasetEndpointData(
            method='download',
            url='https://api.os.uk/downloads/v1/products/BoundaryLine/downloads',
            formats_available=['application/zip', 'application/x-esri-shapefile', 'application/gml+xml'],
            is_primary=True
        ))
        
        # WFS endpoint for administrative boundaries
        endpoints.append(DatasetEndpointData(
            method='wfs',
            url='https://api.os.uk/features/v1/wfs',
            layer_name='ofa:boundary_line',
            formats_available=['application/gml+xml', 'application/json'],
            is_primary=False
        ))
        
        return endpoints
    
    def _generate_os_open_map_local_endpoints(self) -> List[DatasetEndpointData]:
        """Generate comprehensive endpoint data for OS Open Map - Local."""
        endpoints = []
        
        # Primary download endpoint
        endpoints.append(DatasetEndpointData(
            method='download',
            url='https://api.os.uk/downloads/v1/products/OpenMapLocal/downloads',
            formats_available=['application/zip', 'application/gml+xml', 'application/x-esri-shapefile'],
            is_primary=True
        ))
        
        # WMS endpoint for map visualization
        endpoints.append(DatasetEndpointData(
            method='wms',
            url='https://api.os.uk/maps/raster/v1/wms',
            layer_name='Light',
            formats_available=['image/png', 'image/jpeg'],
            is_primary=False
        ))
        
        # WFS endpoint for vector features
        endpoints.append(DatasetEndpointData(
            method='wfs',
            url='https://api.os.uk/features/v1/wfs',
            layer_name='ofa:local_building',
            formats_available=['application/gml+xml', 'application/json'],
            is_primary=False
        ))
        
        # Additional WFS for roads
        endpoints.append(DatasetEndpointData(
            method='wfs',
            url='https://api.os.uk/features/v1/wfs',
            layer_name='ofa:local_road',
            formats_available=['application/gml+xml', 'application/json'],
            is_primary=False
        ))
        
        # WMTS endpoint for tiled access
        endpoints.append(DatasetEndpointData(
            method='wmts',
            url='https://api.os.uk/maps/raster/v1/wmts',
            layer_name='Light_3857',
            formats_available=['image/png'],
            is_primary=False
        ))
        
        return endpoints
>>>>>>> origin/main


# Maintain backward compatibility
class OSDataHubClient(OSHarvester):
    """Deprecated: Use OSHarvester instead"""
    
    def __init__(self, api_key: Optional[str] = None):
<<<<<<< HEAD
        super().__init__(api_key)
=======
        config = {'api_key': api_key} if api_key else {}
        super().__init__(config)
>>>>>>> origin/main
        logger.warning("OSDataHubClient is deprecated. Use OSHarvester instead.")
    
    def discover_open_datasets(self) -> List[Dict]:
        """Deprecated: Use discover_datasets() instead"""
        return self.discover_datasets()
    
    def create_gb_geometry(self) -> GEOSGeometry:
        """Create simplified geometry for Great Britain"""
        wkt = self._create_gb_geometry_wkt()
        return GEOSGeometry(wkt, srid=4326)


# For testing purposes and backward compatibility
def harvest_os_data() -> int:
    """
    Convenience function to harvest OS data
    Can be called from Django management commands
    """
    harvester = OSHarvester()
    return harvester.harvest_datasets()