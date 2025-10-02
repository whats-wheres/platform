"""
USGS (United States Geological Survey) harvester implementation
Focuses on USGS global datasets that cover the United Kingdom only
"""
<<<<<<< HEAD
import requests
from typing import Dict, List, Optional, Any
from .base_harvester import BaseHarvester
import logging

logger = logging.getLogger(__name__)


class USGSHarvester(BaseHarvester):
    """
    Harvester for USGS global datasets that cover the United Kingdom
    Focuses on global/international datasets from USGS that include UK coverage
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        config = config or {}
        super().__init__(config)
        
        # USGS API configuration
        self.usgs_base_url = config.get('usgs_base_url', 'https://www.usgs.gov')
        self.max_results = config.get('max_results', 20)
        
        self.session = requests.Session()
=======
import logging
from typing import Any, Dict, List, Optional

from .base_harvester import BaseHarvester

logger = logging.getLogger(__name__)

# Global bounding box for truly global datasets (covers entire world)
GLOBAL_BBOX = [-180.0, -90.0, 180.0, 90.0]  # west, south, east, north


class USGSHarvester(BaseHarvester):
    """
    Harvester for USGS global datasets with configurable geographic filtering
    Focuses on global/international datasets from USGS that include configured region coverage
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        runtime_config = config or {}
        
        # Call parent constructor first to set up session and configuration
        super().__init__(runtime_config)
        
        # USGS-specific configuration with merged config support
        self.usgs_base_url = self.config.get('usgs_base_url', 'https://www.usgs.gov')
        self.max_results = self.config.get('max_results', 20)
        raw_extended_factor = self.config.get('extended_region_factor', 1.5)
        
        # Enforce minimum extended_region_factor of 1.0 to prevent shrinking
        self.extended_region_factor = max(1.0, float(raw_extended_factor))
        if float(raw_extended_factor) < 1.0:
            logger.warning(f'extended_region_factor {raw_extended_factor} was less than 1.0, clamped to {self.extended_region_factor}')
        
        # Update session headers for USGS API
>>>>>>> origin/main
        self.session.headers.update({
            'User-Agent': 'GISDataPlatform/1.0',
            'Accept': 'application/json'
        })
<<<<<<< HEAD
=======

        # Validate allowed_bbox before using it
        if not self._validate_bbox(self.allowed_bbox):
            logger.warning('Invalid allowed_bbox configuration, skipping geometry initialization')
            self._region_polygon_wkt = None
            self._extended_bbox = None
            self._extended_polygon_wkt = None
        else:
            # Precompute geometry for configured region and extended region
            self._region_polygon_wkt = self._create_geometry_from_bbox(self.allowed_bbox)
            self._extended_bbox = self._calculate_extended_bbox()
            self._extended_polygon_wkt = self._create_geometry_from_bbox(self._extended_bbox)

        # Always create global geometry for truly global datasets
        self._global_polygon_wkt = self._create_geometry_from_bbox(GLOBAL_BBOX)

    def _validate_bbox(self, bbox) -> bool:
        """Validate bbox is a 4-length list/tuple of numbers"""
        try:
            if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                return False
            
            # Check all elements are numeric
            for coord in bbox:
                float(coord)
            
            return True
        except (TypeError, ValueError):
            return False
>>>>>>> origin/main
    
    @property
    def source_name(self) -> str:
        return "USGS"
    
    @property
    def source_description(self) -> str:
<<<<<<< HEAD
        return "United States Geological Survey - global Earth science datasets covering the United Kingdom"
=======
        return "United States Geological Survey - global Earth science datasets covering configured geographic region"
>>>>>>> origin/main
    
    @property
    def source_type(self) -> str:
        return "API"
    
    @property
    def base_url(self) -> str:
        return self.usgs_base_url
    
<<<<<<< HEAD
    def discover_datasets(self) -> List[Dict[str, Any]]:
        """
        Discover USGS global datasets that cover the United Kingdom
=======
    # Extensibility metadata properties
    @property
    def supported_regions(self) -> List[str]:
        return ['GLOBAL']  # USGS provides global datasets
    
    @property
    def data_categories(self) -> List[str]:
        return ['geoscience', 'earthquake', 'elevation', 'satellite', 'geology', 'natural_hazards']
    
    @property
    def requires_auth(self) -> bool:
        return False  # USGS public APIs don't require authentication
    
    @property
    def rate_limits(self) -> Dict[str, Any]:
        return {
            'requests_per_minute': 60,
            'concurrent_requests': 3,
            'timeout_seconds': 30
        }
    
    @property
    def update_frequency(self) -> str:
        return 'real-time to monthly'  # Varies by dataset type
    
    @property
    def dataset_coverage(self) -> str:
        """Return the effective coverage area based on configuration"""
        if self.geo_mode == 'uk_only':
            return "United Kingdom"
        elif self.geo_mode == 'usa_only':
            return "United States"
        elif self.geo_mode == 'global':
            return "Global"
        else:
            return "Configured Region"
    
    def discover_datasets(self) -> List[Dict[str, Any]]:
        """
        Discover USGS global datasets that cover the configured geographic region
>>>>>>> origin/main
        Returns list of dataset metadata
        """
        datasets = []
        
<<<<<<< HEAD
        # Global DEM datasets that cover UK
        datasets.extend(self._get_global_dem_datasets())
        
        # Landsat datasets covering UK
        datasets.extend(self._get_landsat_uk_datasets())
=======
        # Global DEM datasets that cover configured region
        datasets.extend(self._get_global_dem_datasets())
        
        # Landsat datasets covering configured region
        datasets.extend(self._get_landsat_datasets())
>>>>>>> origin/main
        
        # Global geology datasets
        datasets.extend(self._get_geology_datasets())
        
<<<<<<< HEAD
        # Earthquake data for UK region
        datasets.extend(self._get_earthquake_datasets())
        
        logger.info(f"Total discovered USGS datasets covering UK: {len(datasets)}")
        return datasets
    
    def _get_global_dem_datasets(self) -> List[Dict[str, Any]]:
        """Get global DEM datasets that cover UK"""
        datasets = []
        
        # SRTM Global 30m DEM
        datasets.append({
=======
        # Earthquake data for configured region
        datasets.extend(self._get_earthquake_datasets())
        
        # Apply geographic filtering to all discovered datasets
        filtered_datasets = []
        for dataset in datasets:
            if self.passes_geographic_filter(dataset):
                filtered_datasets.append(dataset)
            else:
                logger.debug(f"Filtered out dataset {dataset.get('external_id', 'Unknown')} - does not match geographic criteria")
        
        # Apply max_results limit if configured
        if self.max_results > 0 and len(filtered_datasets) > self.max_results:
            logger.info(f"Limiting results to {self.max_results} datasets (found {len(filtered_datasets)})")
            filtered_datasets = filtered_datasets[:self.max_results]
        
        logger.info(f"Discovered {len(datasets)} USGS datasets, {len(filtered_datasets)} passed geographic filtering for {self.dataset_coverage}")
        return filtered_datasets
    
    def _get_global_dem_datasets(self) -> List[Dict[str, Any]]:
        """Get global DEM datasets that cover configured region"""
        datasets = []
        
        # SRTM Global 30m DEM
        srtm_metadata = {
            'external_id': 'usgs-srtm-global-30m',
            'title': 'SRTM Global 30m Digital Elevation Model',
            'description': 'Global 30-meter resolution digital elevation model derived from NASA Shuttle Radar Topography Mission',
            'source': 'usgs',
            'source_name': 'USGS'
        }
        srtm_bbox = self.get_dataset_extent(srtm_metadata)
        srtm_geometry = self.create_dataset_geometry(srtm_metadata)
        
        datasets.append({
            'endpoints': self._generate_srtm_endpoints(),
>>>>>>> origin/main
            'external_id': 'usgs-srtm-global-30m',
            'title': 'SRTM Global 30m Digital Elevation Model',
            'description': 'Global 30-meter resolution digital elevation model derived from NASA Shuttle Radar Topography Mission',
            'data_type': 'raster',
            'feature_types': ['elevation', 'terrain', 'topography', 'dem'],
            'topic_categories': ['elevation'],
            'themes': ['Digital Elevation Model', 'Global Topography', 'Remote Sensing'],
            'semantic_tags': ['srtm', 'elevation', 'dem', 'topography', 'global', '30m'],
            'keywords': ['SRTM', 'elevation', 'DEM', 'topography', 'global', '30 meter'],
            'formats_available': ['GeoTIFF', 'IMG'],
            'licensing': 'open',
            'license_url': 'https://www.usgs.gov/centers/eros/data-citation',
<<<<<<< HEAD
            'access_methods': ['download', 'api'],
            'source_url': 'https://www.usgs.gov/centers/eros/science/usgs-eros-archive-digital-elevation-shuttle-radar-topography-mission-srtm-1',
            'coordinate_system': 'EPSG:4326',
            'bbox': [-8.74, 49.84, 1.96, 60.9],  # UK bounds
=======
            'access_methods': ['download', 'api'],  # Legacy field
            'source_url': 'https://www.usgs.gov/centers/eros/science/usgs-eros-archive-digital-elevation-shuttle-radar-topography-mission-srtm-1',
            'coordinate_system': 'EPSG:4326',
            'bbox': srtm_bbox,
>>>>>>> origin/main
            'resolution_meters': 30.0,
            'quality_score': 85.0,
            'contact_organization': 'USGS EROS',
            'contact_email': 'custserv@usgs.gov',
            'contact_role': 'distributor',
            'lineage_statement': 'Derived from NASA SRTM C-band radar data collected in February 2000',
            'purpose': 'Global elevation data for scientific research and applications',
            'processing_level': 'L3',
            'platform': 'Space Shuttle Endeavour',
            'instruments': ['SRTM C-band radar'],
<<<<<<< HEAD
            'geometry': self._create_uk_geometry_wkt(),
=======
            'geometry': srtm_geometry,
>>>>>>> origin/main
            'temporal_start': '2000-02-11',
            'temporal_end': '2000-02-22',
            'is_public': True,
            'is_available': True
        })
        
        # ASTER Global DEM
<<<<<<< HEAD
        datasets.append({
=======
        aster_metadata = {
            'external_id': 'usgs-aster-gdem-v3',
            'title': 'ASTER Global Digital Elevation Model V3',
            'description': 'Global 30-meter resolution digital elevation model derived from ASTER stereo imagery',
            'source': 'usgs',
            'source_name': 'USGS'
        }
        aster_bbox = self.get_dataset_extent(aster_metadata)
        aster_geometry = self.create_dataset_geometry(aster_metadata)
        
        datasets.append({
            'endpoints': self._generate_aster_endpoints(),
>>>>>>> origin/main
            'external_id': 'usgs-aster-gdem-v3',
            'title': 'ASTER Global Digital Elevation Model V3',
            'description': 'Global 30-meter resolution digital elevation model derived from ASTER stereo imagery',
            'data_type': 'raster',
            'feature_types': ['elevation', 'terrain', 'topography', 'dem'],
            'topic_categories': ['elevation'],
            'themes': ['Digital Elevation Model', 'Global Topography', 'Satellite Imagery'],
            'semantic_tags': ['aster', 'gdem', 'elevation', 'dem', 'topography', 'global'],
            'keywords': ['ASTER', 'GDEM', 'elevation', 'DEM', 'topography', 'global'],
            'formats_available': ['GeoTIFF', 'HDF-EOS'],
            'licensing': 'open',
            'license_url': 'https://www.usgs.gov/centers/eros/data-citation',
<<<<<<< HEAD
            'access_methods': ['download'],
            'source_url': 'https://www.usgs.gov/centers/eros/science/usgs-eros-archive-digital-elevation-aster-global-digital-elevation-model-gdem',
            'coordinate_system': 'EPSG:4326',
            'bbox': [-8.74, 49.84, 1.96, 60.9],
=======
            'access_methods': ['download'],  # Legacy field
            'source_url': 'https://lpdaac.usgs.gov/products/astgtmv003/',
            'coordinate_system': 'EPSG:4326',
            'bbox': aster_bbox,
>>>>>>> origin/main
            'resolution_meters': 30.0,
            'quality_score': 80.0,
            'contact_organization': 'USGS EROS',
            'contact_email': 'custserv@usgs.gov',
            'contact_role': 'distributor',
            'lineage_statement': 'Generated from ASTER stereo-pair images collected by Terra satellite',
            'purpose': 'Global elevation data for Earth science research',
            'processing_level': 'L3',
            'platform': 'Terra',
            'instruments': ['ASTER'],
<<<<<<< HEAD
            'geometry': self._create_uk_geometry_wkt(),
=======
            'geometry': aster_geometry,
>>>>>>> origin/main
            'is_public': True,
            'is_available': True
        })
        
        return datasets
    
<<<<<<< HEAD
    def _get_landsat_uk_datasets(self) -> List[Dict[str, Any]]:
        """Get Landsat collections that cover UK"""
        datasets = []
        
        # Landsat Collection 2 Level-2
        datasets.append({
            'external_id': 'usgs-landsat-c2-l2',
            'title': 'Landsat Collection 2 Level-2 Surface Reflectance',
            'description': 'Landsat Collection 2 Level-2 surface reflectance products covering United Kingdom',
=======
    def _get_landsat_datasets(self) -> List[Dict[str, Any]]:
        """Get Landsat collections that cover configured region"""
        datasets = []
        
        # Landsat Collection 2 Level-2
        landsat_metadata = {
            'external_id': 'usgs-landsat-c2-l2',
            'title': 'Landsat Collection 2 Level-2 Surface Reflectance',
            'description': f'Landsat Collection 2 Level-2 surface reflectance products covering {self.dataset_coverage}',
            'source': 'usgs',
            'source_name': 'USGS'
        }
        landsat_bbox = self.get_dataset_extent(landsat_metadata)
        landsat_geometry = self.create_dataset_geometry(landsat_metadata)
        
        datasets.append({
            'endpoints': self._generate_landsat_endpoints(),
            'external_id': 'usgs-landsat-c2-l2',
            'title': 'Landsat Collection 2 Level-2 Surface Reflectance',
            'description': f'Landsat Collection 2 Level-2 surface reflectance products covering {self.dataset_coverage}',
>>>>>>> origin/main
            'data_type': 'raster',
            'feature_types': ['satellite_imagery', 'surface_reflectance', 'multispectral'],
            'topic_categories': ['imageryBaseMapsEarthCover'],
            'themes': ['Remote Sensing', 'Earth Observation', 'Land Cover'],
            'semantic_tags': ['landsat', 'multispectral', 'surface_reflectance', 'satellite'],
            'keywords': ['Landsat', 'satellite', 'multispectral', 'surface reflectance', 'earth observation'],
            'formats_available': ['GeoTIFF', 'MTL'],
            'licensing': 'open',
            'license_url': 'https://www.usgs.gov/centers/eros/data-citation',
<<<<<<< HEAD
            'access_methods': ['download', 'api'],
            'source_url': 'https://www.usgs.gov/landsat-missions/landsat-collection-2',
            'coordinate_system': 'EPSG:32630',  # UTM Zone 30N for UK
            'bbox': [-8.74, 49.84, 1.96, 60.9],
=======
            'access_methods': ['download', 'api'],  # Legacy field
            'source_url': 'https://www.usgs.gov/landsat-missions/landsat-collection-2',
            'coordinate_system': 'EPSG:4326',
            'bbox': landsat_bbox,
>>>>>>> origin/main
            'resolution_meters': 30.0,
            'quality_score': 95.0,
            'contact_organization': 'USGS EROS',
            'contact_email': 'custserv@usgs.gov',
            'contact_role': 'distributor',
            'lineage_statement': 'Landsat Collection 2 surface reflectance derived from OLI and ETM+ sensors',
            'purpose': 'Land cover monitoring and change detection',
            'processing_level': 'L2',
            'platform': 'Landsat 8/9',
            'instruments': ['OLI', 'TIRS'],
<<<<<<< HEAD
            'geometry': self._create_uk_geometry_wkt(),
=======
            'geometry': landsat_geometry,
>>>>>>> origin/main
            'update_frequency': 'continuous',
            'is_public': True,
            'is_available': True
        })
        
        return datasets
    
    def _get_geology_datasets(self) -> List[Dict[str, Any]]:
        """Get geological datasets"""
        datasets = []
        
        # Global geology map
<<<<<<< HEAD
        datasets.append({
            'external_id': 'usgs-global-geology',
            'title': 'Global Geologic Map Database',
            'description': 'Global compilation of geologic maps including detailed coverage of the United Kingdom',
=======
        geology_metadata = {
            'external_id': 'usgs-global-geology',
            'title': 'Global Geologic Map Database',
            'description': f'Global compilation of geologic maps including detailed coverage of {self.dataset_coverage}',
            'source': 'usgs',
            'source_name': 'USGS'
        }
        geology_bbox = self.get_dataset_extent(geology_metadata)
        geology_geometry = self.create_dataset_geometry(geology_metadata)
        
        datasets.append({
            'endpoints': self._generate_geology_endpoints(),
            'external_id': 'usgs-global-geology',
            'title': 'Global Geologic Map Database',
            'description': f'Global compilation of geologic maps including detailed coverage of {self.dataset_coverage}',
>>>>>>> origin/main
            'data_type': 'vector',
            'vector_type': 'polygons',
            'feature_types': ['geology', 'lithology', 'geological_formations'],
            'topic_categories': ['geoscientificInformation'],
            'themes': ['Geology', 'Earth Sciences', 'Geological Mapping'],
            'semantic_tags': ['geology', 'geological_map', 'lithology', 'rock_types'],
            'keywords': ['geology', 'geological map', 'lithology', 'rock formations', 'stratigraphy'],
            'formats_available': ['Shapefile', 'GeoJSON', 'KML'],
            'licensing': 'open',
            'license_url': 'https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits',
<<<<<<< HEAD
            'access_methods': ['download'],
            'source_url': 'https://www.usgs.gov/centers/geology-energy-and-minerals-science-center',
            'coordinate_system': 'EPSG:4326',
            'bbox': [-8.74, 49.84, 1.96, 60.9],
=======
            'access_methods': ['download'],  # Legacy field
            'source_url': 'https://www.usgs.gov/centers/geology-energy-and-minerals-science-center',
            'coordinate_system': 'EPSG:4326',
            'bbox': geology_bbox,
>>>>>>> origin/main
            'scale_denominator': 1000000,
            'quality_score': 75.0,
            'contact_organization': 'USGS Geology, Energy & Minerals Science Center',
            'contact_email': 'gs-w_gems_info@usgs.gov',
            'contact_role': 'distributor',
            'lineage_statement': 'Compiled from national geological surveys and regional mapping projects',
            'purpose': 'Global geological reference and research',
<<<<<<< HEAD
            'geometry': self._create_uk_geometry_wkt(),
=======
            'geometry': geology_geometry,
>>>>>>> origin/main
            'is_public': True,
            'is_available': True
        })
        
        return datasets
    
    def _get_earthquake_datasets(self) -> List[Dict[str, Any]]:
<<<<<<< HEAD
        """Get earthquake monitoring datasets for UK region"""
        datasets = []
        
        # Global earthquake catalog
        datasets.append({
            'external_id': 'usgs-earthquake-catalog-uk',
            'title': 'USGS Earthquake Catalog - UK Region',
            'description': 'Real-time and historical earthquake data for the United Kingdom and surrounding regions',
=======
        """Get earthquake monitoring datasets for configured region"""
        datasets = []
        
        # Global earthquake catalog
        earthquake_metadata = {
            'external_id': 'usgs-earthquake-global',
            'title': f'USGS Earthquake Catalog - {self.dataset_coverage}',
            'description': f'Real-time and historical earthquake data for {self.dataset_coverage} and surrounding regions',
            'source': 'usgs',
            'source_name': 'USGS'
        }
        earthquake_bbox = self.get_dataset_extent(earthquake_metadata)
        earthquake_geometry = self.create_dataset_geometry(earthquake_metadata)
        
        datasets.append({
            'endpoints': self._generate_earthquake_endpoints(),
            'external_id': 'usgs-earthquake-catalog-region',
            'title': f'USGS Earthquake Catalog - {self.dataset_coverage}',
            'description': f'Real-time and historical earthquake data for {self.dataset_coverage} and surrounding regions',
>>>>>>> origin/main
            'data_type': 'vector',
            'vector_type': 'points',
            'feature_types': ['earthquakes', 'seismic_events', 'natural_hazards'],
            'topic_categories': ['geoscientificInformation'],
            'themes': ['Natural Hazards', 'Seismology', 'Earthquake Monitoring'],
            'semantic_tags': ['earthquakes', 'seismic', 'hazards', 'monitoring', 'real_time'],
            'keywords': ['earthquakes', 'seismic', 'natural hazards', 'monitoring', 'real-time'],
            'formats_available': ['CSV', 'GeoJSON', 'KML', 'QuakeML'],
            'licensing': 'open',
            'license_url': 'https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits',
<<<<<<< HEAD
            'access_methods': ['api', 'download'],
            'source_url': 'https://earthquake.usgs.gov/earthquakes/search/',
            'coordinate_system': 'EPSG:4326',
            'bbox': [-15.0, 45.0, 10.0, 65.0],  # Extended UK region for earthquakes
=======
            'access_methods': ['api', 'download'],  # Legacy field
            'source_url': 'https://earthquake.usgs.gov/earthquakes/search/',
            'coordinate_system': 'EPSG:4326',
            'bbox': earthquake_bbox,
>>>>>>> origin/main
            'quality_score': 90.0,
            'contact_organization': 'USGS Earthquake Hazards Program',
            'contact_email': 'earthquakes@usgs.gov',
            'contact_role': 'distributor',
            'lineage_statement': 'Real-time earthquake monitoring from global seismic networks',
            'purpose': 'Earthquake monitoring and hazard assessment',
            'update_frequency': 'real-time',
<<<<<<< HEAD
            'geometry': self._create_uk_extended_geometry_wkt(),
=======
            'geometry': earthquake_geometry,
>>>>>>> origin/main
            'is_public': True,
            'is_available': True
        })
        
        return datasets
    
<<<<<<< HEAD
    def _create_uk_geometry_wkt(self) -> str:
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
    
    def _create_uk_extended_geometry_wkt(self) -> str:
        """Create WKT polygon for extended UK region (for earthquake monitoring)"""
        bbox_coords = [
            [-15.0, 45.0],   # SW corner
            [10.0, 45.0],    # SE corner  
            [10.0, 65.0],    # NE corner
            [-15.0, 65.0],   # NW corner
            [-15.0, 45.0]    # Close polygon
        ]
        
        coords_str = ', '.join([f'{lon} {lat}' for lon, lat in bbox_coords])
        return f"POLYGON(({coords_str}))"
=======
    def _create_geometry_from_bbox(self, bbox: List[float]) -> str:
        """Create WKT polygon from bbox coordinates [west, south, east, north]."""
        # Defensive checks
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            raise ValueError(f'bbox must be a list or tuple of 4 coordinates, got: {bbox}')
        
        try:
            west, south, east, north = [float(coord) for coord in bbox]
        except (TypeError, ValueError) as e:
            raise ValueError(f'bbox coordinates must be numeric, got: {bbox}') from e
        
        bbox_coords = [
            [west, south],
            [east, south],
            [east, north],
            [west, north],
            [west, south],
        ]
        coords_str = ', '.join([f'{lon} {lat}' for lon, lat in bbox_coords])
        return f"POLYGON(({coords_str}))"
    
    def _calculate_extended_bbox(self) -> List[float]:
        """Calculate extended bbox using configured extension factor."""
        west, south, east, north = self.allowed_bbox
        
        # Calculate bbox dimensions
        width = east - west
        height = north - south
        
        # Calculate extensions based on factor
        ext_width = (width * self.extended_region_factor - width) / 2
        ext_height = (height * self.extended_region_factor - height) / 2
        
        # Return extended bbox
        return [
            west - ext_width,
            south - ext_height, 
            east + ext_width,
            north + ext_height
        ]
    
    def _generate_srtm_endpoints(self) -> List[Dict[str, Any]]:
        """Generate endpoint data for SRTM Global 30m DEM."""
        endpoints = []
        
        # Primary download endpoint - USGS EarthExplorer
        endpoints.append({
            'method': 'download',
            'url': 'https://earthexplorer.usgs.gov/',
            'formats_available': ['image/tiff', 'application/octet-stream'],
            'is_primary': True
        })
        
        # USGS EROS Data Download API
        endpoints.append({
            'method': 'api',
            'url': 'https://m2m.cr.usgs.gov/api/api/json/stable/',
            'formats_available': ['application/json'],
            'is_primary': False
        })
        
        # NASA LP DAAC Data Pool
        endpoints.append({
            'method': 'download',
            'url': 'https://e4ftl01.cr.usgs.gov/MEASURES/SRTMGL1.003/2000.02.11/',
            'formats_available': ['application/x-hdf'],
            'is_primary': False
        })
        
        return endpoints
    
    def _generate_aster_endpoints(self) -> List[Dict[str, Any]]:
        """Generate endpoint data for ASTER Global DEM."""
        endpoints = []
        
        # Primary download endpoint
        endpoints.append({
            'method': 'download',
            'url': 'https://earthexplorer.usgs.gov/',
            'formats_available': ['image/tiff', 'application/x-hdf'],
            'is_primary': True
        })
        
        # NASA LP DAAC
        endpoints.append({
            'method': 'download',
            'url': 'https://lpdaac.usgs.gov/products/astgtmv003/',
            'formats_available': ['application/x-hdf', 'image/tiff'],
            'is_primary': False
        })
        
        # OGC WCS service (if available)
        endpoints.append({
            'method': 'wcs',
            'url': 'https://cloud.sdsc.edu/v1/AUTH_opentopography/Raster/ASTERGLOv003/',
            'formats_available': ['image/tiff'],
            'is_primary': False
        })
        
        return endpoints
    
    def _generate_landsat_endpoints(self) -> List[Dict[str, Any]]:
        """Generate endpoint data for Landsat Collection 2."""
        endpoints = []
        
        # Primary download endpoint - USGS EarthExplorer
        endpoints.append({
            'method': 'download',
            'url': 'https://earthexplorer.usgs.gov/',
            'formats_available': ['image/tiff', 'text/plain'],
            'is_primary': True
        })
        
        # USGS Machine-to-Machine API
        endpoints.append({
            'method': 'api',
            'url': 'https://m2m.cr.usgs.gov/api/api/json/stable/',
            'formats_available': ['application/json'],
            'is_primary': False
        })
        
        # AWS Open Data (if available)
        endpoints.append({
            'method': 'download',
            'url': 'https://landsatlook.usgs.gov/aws_bucket_landing',
            'formats_available': ['image/tiff'],
            'is_primary': False
        })
        
        # Google Earth Engine (API access)
        endpoints.append({
            'method': 'api',
            'url': 'https://earthengine.googleapis.com/',
            'formats_available': ['application/json'],
            'is_primary': False
        })
        
        return endpoints
    
    def _generate_geology_endpoints(self) -> List[Dict[str, Any]]:
        """Generate endpoint data for Global Geology datasets."""
        endpoints = []
        
        # Primary download endpoint
        endpoints.append({
            'method': 'download',
            'url': 'https://mrdata.usgs.gov/geology/',
            'formats_available': ['application/x-esri-shapefile', 'application/zip'],
            'is_primary': True
        })
        
        # USGS ScienceBase catalog
        endpoints.append({
            'method': 'download',
            'url': 'https://www.sciencebase.gov/catalog/',
            'formats_available': ['application/x-esri-shapefile', 'application/json'],
            'is_primary': False
        })
        
        # WFS service (if available)
        endpoints.append({
            'method': 'wfs',
            'url': 'https://mrdata.usgs.gov/services/wfs/geology',
            'formats_available': ['application/gml+xml', 'application/json'],
            'is_primary': False
        })
        
        return endpoints
    
    def _generate_earthquake_endpoints(self) -> List[Dict[str, Any]]:
        """Generate endpoint data for USGS Earthquake catalog."""
        endpoints = []
        
        # Primary API endpoint
        endpoints.append({
            'method': 'api',
            'url': 'https://earthquake.usgs.gov/fdsnws/event/1/query',
            'formats_available': ['application/json', 'text/csv', 'application/xml'],
            'is_primary': True
        })
        
        # GeoJSON feed
        endpoints.append({
            'method': 'api',
            'url': 'https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php',
            'formats_available': ['application/geo+json'],
            'is_primary': False
        })
        
        # CSV download
        endpoints.append({
            'method': 'download',
            'url': 'https://earthquake.usgs.gov/earthquakes/search/',
            'formats_available': ['text/csv', 'application/vnd.google-earth.kml+xml'],
            'is_primary': False
        })
        
        # Real-time feeds
        endpoints.append({
            'method': 'api',
            'url': 'https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/',
            'formats_available': ['application/geo+json', 'text/csv'],
            'is_primary': False
        })
        
        return endpoints

>>>>>>> origin/main
