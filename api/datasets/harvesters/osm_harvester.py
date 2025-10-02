"""
OpenStreetMap (OSM) harvester implementation
Focuses on UK administrative boundaries and infrastructure from OSM/Overpass API
"""
<<<<<<< HEAD
from typing import Dict, List, Optional, Any
from .base_harvester import BaseHarvester
import logging
=======
import logging
from typing import Any, Dict, List, Optional

import requests
from requests.adapters import HTTPAdapter, Retry

from .base_harvester import BaseHarvester
>>>>>>> origin/main

logger = logging.getLogger(__name__)


class OSMHarvester(BaseHarvester):
    """
    Harvester for OpenStreetMap UK data
    Creates metadata records for major OSM datasets covering the United Kingdom
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(config)
        
        # Overpass API configuration
        self.overpass_url = config.get('overpass_url', 'https://overpass-api.de/api/interpreter')
<<<<<<< HEAD
=======

        # Session with retries for future Overpass/API calls
        self.session = self._build_session()

        # Precompute common UK geometry
        self._uk_bbox = list(self.uk_bounds)
        self._uk_polygon_wkt = self._create_uk_geometry_wkt()
>>>>>>> origin/main
        
    @property
    def source_name(self) -> str:
        return "OpenStreetMap UK"
    
    @property
    def source_description(self) -> str:
        return "OpenStreetMap collaborative mapping data for the United Kingdom - administrative boundaries, transport, and infrastructure"
    
    @property
    def source_type(self) -> str:
        return "API"
    
    @property
    def base_url(self) -> str:
        return "https://www.openstreetmap.org"
    
<<<<<<< HEAD
=======
    # Extensibility metadata properties
    @property
    def supported_regions(self) -> List[str]:
        return ['GLOBAL']  # OSM has global coverage but this harvester focuses on UK
    
    @property
    def data_categories(self) -> List[str]:
        return ['crowdsourced', 'transport', 'boundaries', 'infrastructure', 'land_use', 'buildings']
    
    @property
    def requires_auth(self) -> bool:
        return False  # OSM public APIs don't require authentication
    
    @property
    def rate_limits(self) -> Dict[str, Any]:
        return {
            'requests_per_minute': 30,
            'concurrent_requests': 1,
            'timeout_seconds': 60
        }
    
    @property
    def update_frequency(self) -> str:
        return 'continuous'  # OSM is continuously updated by contributors
    
>>>>>>> origin/main
    def discover_datasets(self) -> List[Dict[str, Any]]:
        """
        Discover major OSM datasets for the United Kingdom
        Returns list of dataset metadata for key OSM data themes
        """
        datasets = []
        
        # UK Administrative Boundaries
        datasets.append({
            'external_id': 'osm-uk-admin-boundaries',
            'title': 'OSM UK Administrative Boundaries',
            'description': 'Administrative boundaries for the United Kingdom from OpenStreetMap including countries, regions, counties, and local authorities',
            'data_type': 'vector',
            'vector_type': 'polygons',
            'feature_types': ['administrative_boundaries', 'countries', 'regions', 'counties', 'local_authorities'],
            'topic_categories': ['boundaries'],
            'themes': ['Administrative Geography', 'Governance', 'Open Data'],
            'semantic_tags': ['osm', 'boundaries', 'administrative', 'uk', 'governance', 'crowd_sourced'],
            'keywords': ['OpenStreetMap', 'administrative boundaries', 'UK', 'governance', 'local authorities'],
            'formats_available': ['XML', 'JSON', 'GeoJSON', 'Shapefile'],
            'licensing': 'open',
            'license_url': 'https://www.openstreetmap.org/copyright',
            'access_methods': ['api', 'download'],
            'source_url': 'https://www.openstreetmap.org/',
            'coordinate_system': 'EPSG:4326',
<<<<<<< HEAD
            'bbox': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'continuous',
            'quality_score': 85.0,
            'contact_organization': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Crowd-sourced geographic data collected and maintained by volunteers worldwide',
            'purpose': 'Collaborative mapping and open geographic data provision',
            'geometry': self._create_uk_geometry_wkt(),
=======
            'bbox': self._uk_bbox,
            'update_frequency': 'continuous',
            'quality_score': 85.0,
            'contact_organisation': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Crowd-sourced geographic data collected and maintained by volunteers worldwide',
            'purpose': 'Collaborative mapping and open geographic data provision',
            'geometry': self._uk_polygon_wkt,
>>>>>>> origin/main
            'is_public': True,
            'is_available': True
        })
        
        # UK Transport Networks
        datasets.append({
            'external_id': 'osm-uk-transport',
            'title': 'OSM UK Transport Networks',
            'description': 'Comprehensive transport infrastructure for the UK including roads, railways, cycling paths, and public transport from OpenStreetMap',
            'data_type': 'vector',
            'vector_type': 'lines',
            'feature_types': ['transport', 'roads', 'railways', 'cycling', 'public_transport'],
            'topic_categories': ['transportation'],
            'themes': ['Transport Infrastructure', 'Navigation', 'Open Data'],
            'semantic_tags': ['osm', 'transport', 'roads', 'railways', 'cycling', 'navigation'],
            'keywords': ['OpenStreetMap', 'transport', 'roads', 'railways', 'cycling', 'navigation'],
            'formats_available': ['XML', 'JSON', 'GeoJSON', 'Shapefile'],
            'licensing': 'open',
            'license_url': 'https://www.openstreetmap.org/copyright',
            'access_methods': ['api', 'download'],
            'source_url': 'https://www.openstreetmap.org/',
            'coordinate_system': 'EPSG:4326',
<<<<<<< HEAD
            'bbox': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'continuous',
            'quality_score': 90.0,
            'contact_organization': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Transport network data collected through GPS traces, aerial imagery, and local knowledge',
            'purpose': 'Open routing and navigation services',
            'geometry': self._create_uk_geometry_wkt(),
=======
            'bbox': self._uk_bbox,
            'update_frequency': 'continuous',
            'quality_score': 90.0,
            'contact_organisation': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Transport network data collected through GPS traces, aerial imagery, and local knowledge',
            'purpose': 'Open routing and navigation services',
            'geometry': self._uk_polygon_wkt,
>>>>>>> origin/main
            'is_public': True,
            'is_available': True
        })
        
        # UK Points of Interest
        datasets.append({
            'external_id': 'osm-uk-poi',
            'title': 'OSM UK Points of Interest',
            'description': 'Points of Interest across the UK including amenities, shops, services, tourism, and landmarks from OpenStreetMap',
            'data_type': 'vector',
            'vector_type': 'points',
            'feature_types': ['points_of_interest', 'amenities', 'tourism', 'services', 'landmarks'],
            'topic_categories': ['society', 'economy'],
            'themes': ['Points of Interest', 'Tourism', 'Community Services'],
            'semantic_tags': ['osm', 'poi', 'amenities', 'tourism', 'services', 'community'],
            'keywords': ['OpenStreetMap', 'points of interest', 'amenities', 'tourism', 'services'],
            'formats_available': ['XML', 'JSON', 'GeoJSON', 'Shapefile'],
            'licensing': 'open',
            'license_url': 'https://www.openstreetmap.org/copyright',
            'access_methods': ['api', 'download'],
            'source_url': 'https://www.openstreetmap.org/',
            'coordinate_system': 'EPSG:4326',
<<<<<<< HEAD
            'bbox': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'continuous',
            'quality_score': 80.0,
            'contact_organization': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Community-contributed data on local amenities, services, and points of interest',
            'purpose': 'Local discovery and community mapping',
            'geometry': self._create_uk_geometry_wkt(),
=======
            'bbox': self._uk_bbox,
            'update_frequency': 'continuous',
            'quality_score': 80.0,
            'contact_organisation': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Community-contributed data on local amenities, services, and points of interest',
            'purpose': 'Local discovery and community mapping',
            'geometry': self._uk_polygon_wkt,
>>>>>>> origin/main
            'is_public': True,
            'is_available': True
        })
        
        # UK Natural Features
        datasets.append({
            'external_id': 'osm-uk-natural',
            'title': 'OSM UK Natural Features',
            'description': 'Natural features and land cover for the UK including waterways, forests, parks, and coastlines from OpenStreetMap',
            'data_type': 'vector',
            'vector_type': 'multigeometry',
            'feature_types': ['natural_features', 'waterways', 'forests', 'parks', 'coastlines'],
            'topic_categories': ['environment', 'inlandWaters'],
            'themes': ['Natural Environment', 'Water Resources', 'Protected Areas'],
            'semantic_tags': ['osm', 'natural', 'environment', 'water', 'forests', 'coastline'],
            'keywords': ['OpenStreetMap', 'natural features', 'environment', 'waterways', 'forests'],
            'formats_available': ['XML', 'JSON', 'GeoJSON', 'Shapefile'],
            'licensing': 'open',
            'license_url': 'https://www.openstreetmap.org/copyright',
            'access_methods': ['api', 'download'],
            'source_url': 'https://www.openstreetmap.org/',
            'coordinate_system': 'EPSG:4326',
<<<<<<< HEAD
            'bbox': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'continuous',
            'quality_score': 75.0,
            'contact_organization': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Natural features mapped from satellite imagery and field surveys by contributors',
            'purpose': 'Environmental mapping and outdoor recreation',
            'geometry': self._create_uk_geometry_wkt(),
=======
            'bbox': self._uk_bbox,
            'update_frequency': 'continuous',
            'quality_score': 75.0,
            'contact_organisation': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Natural features mapped from satellite imagery and field surveys by contributors',
            'purpose': 'Environmental mapping and outdoor recreation',
            'geometry': self._uk_polygon_wkt,
>>>>>>> origin/main
            'is_public': True,
            'is_available': True
        })
        
        # UK Land Use
        datasets.append({
            'external_id': 'osm-uk-landuse',
            'title': 'OSM UK Land Use',
            'description': 'Land use classification for the UK including residential, commercial, industrial, agricultural, and recreational areas from OpenStreetMap',
            'data_type': 'vector',
            'vector_type': 'polygons',
            'feature_types': ['land_use', 'residential', 'commercial', 'industrial', 'agricultural'],
            'topic_categories': ['planningCadastre', 'farming'],
            'themes': ['Land Use Planning', 'Urban Planning', 'Agriculture'],
            'semantic_tags': ['osm', 'landuse', 'planning', 'zoning', 'development'],
            'keywords': ['OpenStreetMap', 'land use', 'planning', 'zoning', 'development'],
            'formats_available': ['XML', 'JSON', 'GeoJSON', 'Shapefile'],
            'licensing': 'open',
            'license_url': 'https://www.openstreetmap.org/copyright',
            'access_methods': ['api', 'download'],
            'source_url': 'https://www.openstreetmap.org/',
            'coordinate_system': 'EPSG:4326',
<<<<<<< HEAD
            'bbox': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'continuous',
            'quality_score': 70.0,
            'contact_organization': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Land use classification based on local knowledge and aerial imagery interpretation',
            'purpose': 'Urban planning and land use analysis',
            'geometry': self._create_uk_geometry_wkt(),
=======
            'bbox': self._uk_bbox,
            'update_frequency': 'continuous',
            'quality_score': 70.0,
            'contact_organisation': 'OpenStreetMap Foundation',
            'contact_role': 'distributor',
            'lineage_statement': 'Land use classification based on local knowledge and aerial imagery interpretation',
            'purpose': 'Urban planning and land use analysis',
            'geometry': self._uk_polygon_wkt,
>>>>>>> origin/main
            'is_public': True,
            'is_available': True
        })
        
        logger.info(f"Discovered {len(datasets)} OSM UK datasets")
        return datasets
    
    def _create_uk_geometry_wkt(self) -> str:
<<<<<<< HEAD
        """Create WKT polygon for UK bounds"""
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
        """Create WKT polygon for UK bounds from `self.uk_bounds`."""
        west, south, east, north = self.uk_bounds
        bbox_coords = [
            [west, south],  # SW
            [east, south],  # SE  
            [east, north],  # NE
            [west, north],  # NW
            [west, south],  # Close
        ]
        coords_str = ', '.join([f'{lon} {lat}' for lon, lat in bbox_coords])
        return f"POLYGON(({coords_str}))"

    def _build_session(self) -> requests.Session:
        """Create a requests session with retries/backoff configured."""
        session = requests.Session()
        retry = Retry(
            total=5,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "HEAD"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session
>>>>>>> origin/main
