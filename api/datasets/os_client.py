"""
Ordnance Survey Data Hub API Client
Integrates with OS open data services to harvest geospatial metadata
"""
import requests
import json
from datetime import datetime
from typing import Dict, List, Optional
from django.contrib.gis.geos import GEOSGeometry, Polygon
from django.utils import timezone
from .datasets_models import Dataset
from core.models import DataSource


class OSDataHubClient:
    """
    Client for Ordnance Survey Data Hub API
    Handles authentication, data discovery, and metadata extraction
    """
    
    def __init__(self, api_key: Optional[str] = None):
        self.base_url = "https://api.os.uk"
        self.api_key = api_key
        self.session = requests.Session()
        
        if api_key:
            self.session.headers.update({
                'key': api_key
            })
    
    def get_or_create_data_source(self) -> DataSource:
        """Get or create Ordnance Survey data source"""
        data_source, created = DataSource.objects.get_or_create(
            name="Ordnance Survey",
            defaults={
                'description': "Great Britain's national mapping agency, providing accurate and up-to-date geographic data",
                'source_type': 'OGC',
                'base_url': 'https://api.os.uk',
                'is_active': True
            }
        )
        return data_source
    
    def discover_open_datasets(self) -> List[Dict]:
        """
        Discover OS open datasets
        Returns list of dataset metadata
        """
        datasets = []
        
        # OS Open Names (gazetteer data)
        datasets.append({
            'external_id': 'os-open-names',
            'title': 'OS Open Names',
            'description': 'A comprehensive gazetteer of place names, road names and postcodes for Great Britain',
            'data_type': 'vector',
            'vector_type': 'points',
            'feature_types': ['gazetteer', 'place_names', 'postcodes', 'settlements'],
            'topic_categories': ['location'],
            'themes': ['Administrative Geography', 'Gazetteer'],
            'semantic_tags': ['places', 'names', 'postcodes', 'settlements', 'gazetteer'],
            'formats_available': ['CSV', 'GML', 'Shapefile'],
            'licensing': 'open',
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download', 'wfs'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/open-map-names',
            'coordinate_system': 'EPSG:27700',  # British National Grid
            'bbox_bounds': [-8.74, 49.84, 1.96, 60.9],  # Great Britain bounds
            'update_frequency': 'quarterly',
            'resolution_meters': None,  # Point data
            'quality_score': 95.0
        })
        
        # OS Open Roads
        datasets.append({
            'external_id': 'os-open-roads',
            'title': 'OS Open Roads',
            'description': 'Comprehensive road network dataset for Great Britain showing roads, tracks and paths',
            'data_type': 'vector',
            'vector_type': 'lines',
            'feature_types': ['roads', 'transport', 'highways', 'footpaths'],
            'topic_categories': ['transportation'],
            'themes': ['Transport Infrastructure', 'Road Network'],
            'semantic_tags': ['roads', 'transport', 'navigation', 'highways', 'paths'],
            'formats_available': ['GML', 'Shapefile', 'GeoPackage'],
            'licensing': 'open',
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download', 'wfs'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/open-map-roads',
            'coordinate_system': 'EPSG:27700',
            'bbox_bounds': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'quarterly',
            'resolution_meters': None,
            'scale_denominator': 250000,
            'quality_score': 98.0
        })
        
        # OS Terrain 5
        datasets.append({
            'external_id': 'os-terrain-5',
            'title': 'OS Terrain 5',
            'description': 'Digital Terrain Model (DTM) showing the shape of the ground surface at 5m resolution',
            'data_type': 'raster',
            'feature_types': ['elevation', 'terrain', 'topography', 'dtm'],
            'topic_categories': ['elevation'],
            'themes': ['Digital Elevation Model', 'Topography'],
            'semantic_tags': ['terrain', 'elevation', 'height', 'dtm', 'topography'],
            'formats_available': ['ASCII Grid', 'GeoTIFF'],
            'licensing': 'open',
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/terrain-5',
            'coordinate_system': 'EPSG:27700',
            'bbox_bounds': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'annually',
            'resolution_meters': 5.0,
            'quality_score': 90.0
        })
        
        # OS Boundary-Line
        datasets.append({
            'external_id': 'os-boundary-line',
            'title': 'OS Boundary-Line',
            'description': 'Administrative and electoral boundaries for Great Britain',
            'data_type': 'vector',
            'vector_type': 'polygons',
            'feature_types': ['boundaries', 'administrative', 'electoral', 'counties', 'parishes'],
            'topic_categories': ['boundaries'],
            'themes': ['Administrative Boundaries', 'Electoral Geography'],
            'semantic_tags': ['boundaries', 'admin', 'electoral', 'governance', 'parish'],
            'formats_available': ['Shapefile', 'GML', 'MapInfo TAB'],
            'licensing': 'open',
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/boundaryline',
            'coordinate_system': 'EPSG:27700',
            'bbox_bounds': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'quarterly',
            'resolution_meters': None,
            'quality_score': 95.0
        })
        
        # OS Open Map - Local
        datasets.append({
            'external_id': 'os-open-map-local',
            'title': 'OS Open Map - Local',
            'description': 'Detailed street-level mapping showing buildings, roads, paths, railways, water and land features',
            'data_type': 'vector',
            'vector_type': 'multigeometry',
            'feature_types': ['buildings', 'roads', 'water', 'railways', 'land_use'],
            'topic_categories': ['imageryBaseMapsEarthCover', 'structure', 'transportation'],
            'themes': ['Topographic Mapping', 'Base Mapping', 'Infrastructure'],
            'semantic_tags': ['buildings', 'infrastructure', 'mapping', 'topographic', 'detailed'],
            'formats_available': ['GML', 'Shapefile', 'GeoPackage'],
            'licensing': 'open',
            'license_url': 'https://www.ordnancesurvey.co.uk/about/governance/policies/open-data.html',
            'access_methods': ['download', 'wms'],
            'source_url': 'https://www.ordnancesurvey.co.uk/business-government/products/open-map-local',
            'coordinate_system': 'EPSG:27700',
            'bbox_bounds': [-8.74, 49.84, 1.96, 60.9],
            'update_frequency': 'biannually',
            'resolution_meters': None,
            'scale_denominator': 10000,
            'quality_score': 98.0,
            'preview_wms_url': 'https://api.os.uk/maps/raster/v1/zxy/Light_3857/{z}/{x}/{y}.png'
        })
        
        return datasets
    
    def create_gb_geometry(self) -> GEOSGeometry:
        """Create simplified geometry for Great Britain"""
        # Simplified bounding box for Great Britain
        bbox_coords = [
            [-8.74, 49.84],  # SW corner
            [1.96, 49.84],   # SE corner  
            [1.96, 60.9],    # NE corner
            [-8.74, 60.9],   # NW corner
            [-8.74, 49.84]   # Close polygon
        ]
        
        polygon_wkt = f"POLYGON(({', '.join([f'{lon} {lat}' for lon, lat in bbox_coords])}))"
        return GEOSGeometry(polygon_wkt, srid=4326)
    
    def harvest_datasets(self) -> int:
        """
        Harvest OS open datasets and create/update database records
        Returns number of datasets processed
        """
        data_source = self.get_or_create_data_source()
        discovered_datasets = self.discover_open_datasets()
        processed_count = 0
        
        gb_geometry = self.create_gb_geometry()
        
        for dataset_info in discovered_datasets:
            try:
                # Convert bbox to individual coordinates
                west, south, east, north = dataset_info['bbox_bounds']
                
                # Create or update dataset
                dataset, created = Dataset.objects.update_or_create(
                    data_source=data_source,
                    external_id=dataset_info['external_id'],
                    defaults={
                        'title': dataset_info['title'],
                        'description': dataset_info['description'],
                        'data_type': dataset_info['data_type'],
                        'vector_type': dataset_info.get('vector_type', ''),
                        'feature_types': dataset_info['feature_types'],
                        'topic_categories': dataset_info.get('topic_categories', []),
                        'themes': dataset_info.get('themes', []),
                        'semantic_tags': dataset_info.get('semantic_tags', []),
                        'formats_available': dataset_info['formats_available'],
                        'licensing': dataset_info['licensing'],
                        'license_url': dataset_info['license_url'],
                        'access_methods': dataset_info['access_methods'],
                        'source_url': dataset_info['source_url'],
                        'coordinate_system': dataset_info['coordinate_system'],
                        'bbox_west': west,
                        'bbox_south': south,
                        'bbox_east': east,
                        'bbox_north': north,
                        'geometry': gb_geometry,  # Simplified GB outline
                        'update_frequency': dataset_info['update_frequency'],
                        'resolution_meters': dataset_info.get('resolution_meters'),
                        'scale_denominator': dataset_info.get('scale_denominator'),
                        'quality_score': dataset_info['quality_score'],
                        'preview_wms_url': dataset_info.get('preview_wms_url', ''),
                        'last_updated': timezone.now(),
                        'harvest_status': 'active',
                        'is_public': True,
                        'is_available': True,
<<<<<<< HEAD
                        'contact_organization': 'Ordnance Survey',
=======
                        'contact_organisation': 'Ordnance Survey',
>>>>>>> origin/main
                        'contact_email': 'customerservices@ordnancesurvey.co.uk',
                        'contact_role': 'distributor',
                        'lineage_statement': 'Created and maintained by Ordnance Survey as part of the national geospatial infrastructure for Great Britain',
                        'purpose': 'National mapping and geographic information provision for Great Britain',
                        'metadata_completeness_score': 85.0
                    }
                )
                
                if created:
                    print(f"Created new dataset: {dataset.title}")
                else:
                    print(f"Updated existing dataset: {dataset.title}")
                
                processed_count += 1
                
            except Exception as e:
                print(f"Error processing dataset {dataset_info['external_id']}: {str(e)}")
                continue
        
        # Update data source last harvested time
        data_source.last_harvested = timezone.now()
        data_source.save(update_fields=['last_harvested'])
        
        return processed_count


def harvest_os_data() -> int:
    """
    Convenience function to harvest OS data
    Can be called from Django management commands
    """
    client = OSDataHubClient()
    return client.harvest_datasets()


# For testing purposes
if __name__ == "__main__":
    count = harvest_os_data()
    print(f"Successfully processed {count} OS datasets")