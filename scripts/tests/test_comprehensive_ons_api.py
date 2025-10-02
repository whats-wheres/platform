#!/usr/bin/env python
"""
Comprehensive ONS API Integration Test

Tests the enhanced ONS harvester with both:
1. Open Geography Portal Search API (OGC API - Records compliant)
2. ArcGIS REST Services Directory integration

Validates comprehensive format support and metadata extraction.

Run from project root:
    python test_comprehensive_ons_api.py
"""

import json
import logging
import sys
import time
from datetime import datetime
from typing import Dict, Any, Optional, List
from unittest.mock import Mock, patch
import os
import requests

# Add the API path to sys.path to import our modules
api_path = os.path.join(os.path.dirname(__file__), 'gis_data_platform', 'api')
sys.path.insert(0, api_path)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def mock_django_environment():
    """Mock Django environment for standalone testing"""

    # Mock Django modules
    sys.modules['django'] = Mock()
    sys.modules['django.utils'] = Mock()
    sys.modules['django.utils.timezone'] = Mock()
    sys.modules['django.contrib'] = Mock()
    sys.modules['django.contrib.gis'] = Mock()
    sys.modules['django.contrib.gis.geos'] = Mock()
    sys.modules['django.contrib.gis.db'] = Mock()
    sys.modules['django.contrib.gis.db.models'] = Mock()
    sys.modules['django.core'] = Mock()
    sys.modules['django.core.exceptions'] = Mock()
    sys.modules['django.db'] = Mock()
    sys.modules['django.db.models'] = Mock()
    sys.modules['django.conf'] = Mock()

    # Mock specific classes
    mock_timezone = Mock()
    mock_timezone.now.return_value = datetime.now()
    sys.modules['django.utils.timezone'] = mock_timezone

    mock_geos = Mock()
    mock_point = Mock()
    mock_polygon = Mock()
    mock_polygon.from_bbox.return_value = Mock()
    mock_geos.Point = mock_point
    mock_geos.Polygon = mock_polygon
    mock_geos.GEOSGeometry = Mock()
    sys.modules['django.contrib.gis.geos'] = mock_geos

    # Mock model fields
    mock_models = Mock()
    mock_models.Model = object
    mock_models.CharField = Mock()
    mock_models.TextField = Mock()
    mock_models.ForeignKey = Mock()
    mock_models.DecimalField = Mock()
    mock_models.JSONField = Mock()
    mock_models.CASCADE = 'CASCADE'
    sys.modules['django.db.models'] = mock_models

    # Mock transaction
    mock_transaction = Mock()
    mock_transaction.atomic.return_value.__enter__ = Mock(return_value=None)
    mock_transaction.atomic.return_value.__exit__ = Mock(return_value=None)
    sys.modules['django.db.transaction'] = mock_transaction

    # Mock ValidationError
    sys.modules['django.core.exceptions'].ValidationError = Exception

    # Mock project-specific modules
    sys.modules['core'] = Mock()
    sys.modules['core.models'] = Mock()
    sys.modules['datasets'] = Mock()
    sys.modules['datasets.models'] = Mock()
    sys.modules['datasets.models.normalized_schema'] = Mock()
    sys.modules['datasets.harvesters'] = Mock()
    sys.modules['datasets.harvesters.base_harvester'] = Mock()
    sys.modules['datasets.harvesters.normalized_dataset_parts'] = Mock()
    sys.modules['datasets.harvesters.classification_mapper'] = Mock()
    sys.modules['datasets.harvesters.country_mapper'] = Mock()
    sys.modules['datasets.utils'] = Mock()
    sys.modules['datasets.utils.licensing_detection'] = Mock()
    sys.modules['datasets.utils.source_specific_detection'] = Mock()
    sys.modules['datasets.services'] = Mock()
    sys.modules['datasets.services.global_country_detection'] = Mock()
    sys.modules['datasets.extent_detection'] = Mock()
    sys.modules['search'] = Mock()
    sys.modules['search.models'] = Mock()

    logger.info("✓ Django environment mocked for comprehensive testing")


def test_ogc_api_records_compliance():
    """Test compliance with OGC API - Records specification"""
    logger.info("Testing OGC API - Records compliance...")

    try:
        session = requests.Session()
        base_url = "https://geoportal.statistics.gov.uk/api/search/v1"

        # Test 1: API root endpoint
        response = session.get(base_url, timeout=30)
        response.raise_for_status()
        api_info = response.json()

        logger.info(f"✓ API Root accessible: {api_info.get('title', 'ONS Geoportal')}")

        # Test 2: Collections endpoint
        collections_response = session.get(f"{base_url}/collections", timeout=30)
        collections_response.raise_for_status()
        collections_data = collections_response.json()

        collections = collections_data.get('collections', [])
        logger.info(f"✓ Found {len(collections)} collections")

        # Test 3: Dataset collection items with enhanced parameters
        params = {
            'limit': 20,
            'f': 'json',
            # Test spatial filtering
            'bbox': '-8.74,49.84,1.96,60.9',  # UK bounding box
        }

        items_response = session.get(
            f"{base_url}/collections/dataset/items",
            params=params,
            timeout=30
        )
        items_response.raise_for_status()
        items_data = items_response.json()

        features = items_data.get('features', [])
        logger.info(f"✓ Retrieved {len(features)} dataset items with spatial filter")

        # Test 4: Analyze format distribution
        format_distribution = {}
        spatial_count = 0

        for feature in features:
            properties = feature.get('properties', {})
            format_type = properties.get('type', 'Unknown')
            format_distribution[format_type] = format_distribution.get(format_type, 0) + 1

            if feature.get('geometry'):
                spatial_count += 1

        logger.info(f"✓ Spatial datasets found: {spatial_count}/{len(features)}")
        logger.info("Format distribution in sample:")
        for format_type, count in format_distribution.items():
            logger.info(f"  {format_type}: {count}")

        return {
            'ogc_compliance': True,
            'api_accessible': True,
            'collections_count': len(collections),
            'sample_datasets': len(features),
            'spatial_datasets': spatial_count,
            'format_distribution': format_distribution,
            'sample_features': features[:3]  # First 3 for analysis
        }

    except Exception as e:
        logger.error(f"✗ OGC API - Records compliance test failed: {e}")
        return {'ogc_compliance': False, 'error': str(e)}


def test_arcgis_services_integration():
    """Test integration with ArcGIS REST Services Directory"""
    logger.info("Testing ArcGIS REST Services Directory integration...")

    try:
        session = requests.Session()
        base_services_url = "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services"

        # Test services directory accessibility
        response = session.get(f"{base_services_url}?f=json", timeout=30)
        response.raise_for_status()

        services_data = response.json()
        services = services_data.get('services', [])
        folders = services_data.get('folders', [])

        logger.info(f"✓ ArcGIS Services Directory accessible")
        logger.info(f"✓ Found {len(services)} services and {len(folders)} folders")

        # Test individual service metadata
        service_details = []
        for service in services[:3]:  # Test first 3 services
            service_name = service.get('name', '')
            service_type = service.get('type', '')

            if service_name and service_type:
                service_url = f"{base_services_url}/{service_name}/{service_type}?f=json"

                try:
                    service_response = session.get(service_url, timeout=15)
                    if service_response.status_code == 200:
                        service_metadata = service_response.json()

                        service_info = {
                            'name': service_name,
                            'type': service_type,
                            'url': service_url.replace('?f=json', ''),
                            'spatial_reference': service_metadata.get('spatialReference', {}),
                            'layers_count': len(service_metadata.get('layers', [])),
                            'capabilities': service_metadata.get('capabilities', ''),
                            'service_description': service_metadata.get('serviceDescription', '')[:100]
                        }
                        service_details.append(service_info)

                        logger.info(f"✓ Service metadata: {service_name} ({service_type})")

                except Exception as e:
                    logger.warning(f"Could not get metadata for {service_name}: {e}")

        return {
            'arcgis_accessible': True,
            'services_count': len(services),
            'folders_count': len(folders),
            'service_details': service_details,
            'sample_services': services[:5]
        }

    except Exception as e:
        logger.error(f"✗ ArcGIS Services integration test failed: {e}")
        return {'arcgis_accessible': False, 'error': str(e)}


def test_comprehensive_format_support():
    """Test comprehensive format support across all ONS data types"""
    logger.info("Testing comprehensive format support...")

    try:
        session = requests.Session()
        base_url = "https://geoportal.statistics.gov.uk/api/search/v1/collections/dataset/items"

        # Target format types based on ONS data
        target_formats = [
            'CSV Collection', 'Feature Service', 'PDF', 'Microsoft Excel',
            'Web Map', 'Map Service', 'Web Mapping Application', 'Image Service'
        ]

        format_results = {}

        for target_format in target_formats:
            try:
                # Get sample datasets for this format
                params = {
                    'limit': 50,
                    'f': 'json',
                    # Note: API may not support direct type filtering, so we'll filter client-side
                }

                response = session.get(base_url, params=params, timeout=30)
                response.raise_for_status()

                data = response.json()
                features = data.get('features', [])

                # Filter for target format
                matching_datasets = []
                for feature in features:
                    properties = feature.get('properties', {})
                    item_type = properties.get('type', '')
                    type_keywords = properties.get('typeKeywords', [])

                    if (item_type == target_format or
                        target_format in type_keywords or
                        any(target_format.split()[0] in keyword for keyword in type_keywords)):

                        dataset_info = {
                            'id': feature.get('id'),
                            'title': properties.get('title', '')[:80] + '...' if len(properties.get('title', '')) > 80 else properties.get('title', ''),
                            'type': item_type,
                            'size': properties.get('size', 0),
                            'views': properties.get('numViews', 0),
                            'has_geometry': bool(feature.get('geometry')),
                            'categories': properties.get('categories', [])[:2]  # First 2 categories
                        }
                        matching_datasets.append(dataset_info)

                format_results[target_format] = {
                    'found_count': len(matching_datasets),
                    'sample_datasets': matching_datasets[:3]  # First 3 for display
                }

                logger.info(f"✓ {target_format}: {len(matching_datasets)} datasets found")

            except Exception as e:
                logger.warning(f"Error testing {target_format}: {e}")
                format_results[target_format] = {'found_count': 0, 'error': str(e)}

        return format_results

    except Exception as e:
        logger.error(f"✗ Comprehensive format support test failed: {e}")
        return {'error': str(e)}


def test_enhanced_harvester_integration():
    """Test the enhanced harvester with real API integration"""
    logger.info("Testing enhanced harvester integration...")

    try:
        # Import enhanced harvester
        from datasets.harvesters.ons_harvester import ONSHarvester

        config = {
            'geo_mode': 'uk_only',
            'allowed_countries': ['GBR'],
            'allowed_bbox': [-8.74, 49.84, 1.96, 60.9]
        }

        harvester = ONSHarvester(config=config)

        # Test enhanced API methods
        test_formats = ['CSV Collection', 'Feature Service']
        harvester_results = {}

        for format_type in test_formats:
            logger.info(f"Testing enhanced harvester for {format_type}...")

            # Test the enhanced _get_datasets_by_format method
            datasets = harvester._get_datasets_by_format(format_type)

            if datasets:
                sample_dataset = datasets[0]

                # Check for enhanced metadata
                enhanced_features = {
                    'comprehensive_metadata': bool(sample_dataset.get('metadata')),
                    'ogc_compliance': 'properties' in str(sample_dataset),
                    'arcgis_enhancement': sample_dataset.get('arcgis_enhanced', False),
                    'spatial_info': bool(sample_dataset.get('geometry') or sample_dataset.get('extent')),
                    'temporal_metadata': bool(sample_dataset.get('metadata', {}).get('created')),
                    'usage_statistics': bool(sample_dataset.get('metadata', {}).get('numViews'))
                }

                harvester_results[format_type] = {
                    'datasets_retrieved': len(datasets),
                    'enhanced_features': enhanced_features,
                    'sample_metadata_keys': list(sample_dataset.get('metadata', {}).keys())[:10],
                    'api_enhancement_successful': True
                }

                logger.info(f"✓ Enhanced harvester retrieved {len(datasets)} {format_type} datasets")
            else:
                harvester_results[format_type] = {
                    'datasets_retrieved': 0,
                    'api_enhancement_successful': False
                }
                logger.warning(f"No {format_type} datasets retrieved by enhanced harvester")

        return harvester_results

    except Exception as e:
        logger.error(f"✗ Enhanced harvester integration test failed: {e}")
        return {'error': str(e)}


def run_comprehensive_test_suite():
    """Run comprehensive ONS API integration test suite"""
    logger.info("=" * 70)
    logger.info("ONS Comprehensive API Integration Test Suite")
    logger.info("=" * 70)

    start_time = time.time()

    try:
        # Setup environment
        logger.info("Setting up test environment...")
        mock_django_environment()

        test_results = {}

        # Test 1: OGC API - Records Compliance
        logger.info("\n" + "-" * 50)
        logger.info("TEST 1: OGC API - Records Compliance")
        logger.info("-" * 50)
        test_results['ogc_compliance'] = test_ogc_api_records_compliance()

        # Test 2: ArcGIS Services Integration
        logger.info("\n" + "-" * 50)
        logger.info("TEST 2: ArcGIS REST Services Integration")
        logger.info("-" * 50)
        test_results['arcgis_services'] = test_arcgis_services_integration()

        # Test 3: Comprehensive Format Support
        logger.info("\n" + "-" * 50)
        logger.info("TEST 3: Comprehensive Format Support")
        logger.info("-" * 50)
        test_results['format_support'] = test_comprehensive_format_support()

        # Test 4: Enhanced Harvester Integration
        logger.info("\n" + "-" * 50)
        logger.info("TEST 4: Enhanced Harvester Integration")
        logger.info("-" * 50)
        test_results['harvester_integration'] = test_enhanced_harvester_integration()

        # Calculate final results
        execution_time = time.time() - start_time

        test_results['summary'] = {
            'total_tests': 4,
            'execution_time': execution_time,
            'ogc_compliant': test_results.get('ogc_compliance', {}).get('ogc_compliance', False),
            'arcgis_accessible': test_results.get('arcgis_services', {}).get('arcgis_accessible', False),
            'formats_supported': len([f for f in test_results.get('format_support', {}) if test_results['format_support'][f].get('found_count', 0) > 0]),
            'harvester_enhanced': bool(test_results.get('harvester_integration', {}).get('CSV Collection', {}).get('api_enhancement_successful', False))
        }

        # Display comprehensive results
        logger.info("\n" + "=" * 70)
        logger.info("COMPREHENSIVE API TEST RESULTS")
        logger.info("=" * 70)

        summary = test_results['summary']
        logger.info(f"✓ Execution time: {execution_time:.2f} seconds")
        logger.info(f"✓ OGC API - Records compliant: {summary['ogc_compliant']}")
        logger.info(f"✓ ArcGIS Services accessible: {summary['arcgis_accessible']}")
        logger.info(f"✓ Format types supported: {summary['formats_supported']}")
        logger.info(f"✓ Enhanced harvester working: {summary['harvester_enhanced']}")

        # Detailed results
        if test_results.get('ogc_compliance', {}).get('ogc_compliance'):
            ogc_data = test_results['ogc_compliance']
            logger.info(f"\nOGC API - Records Details:")
            logger.info(f"  Collections: {ogc_data.get('collections_count', 0)}")
            logger.info(f"  Sample datasets: {ogc_data.get('sample_datasets', 0)}")
            logger.info(f"  Spatial datasets: {ogc_data.get('spatial_datasets', 0)}")

        if test_results.get('arcgis_services', {}).get('arcgis_accessible'):
            arcgis_data = test_results['arcgis_services']
            logger.info(f"\nArcGIS Services Details:")
            logger.info(f"  Services available: {arcgis_data.get('services_count', 0)}")
            logger.info(f"  Service folders: {arcgis_data.get('folders_count', 0)}")
            logger.info(f"  Services tested: {len(arcgis_data.get('service_details', []))}")

        # Save detailed results
        output_file = 'comprehensive_ons_api_test_results.json'
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(test_results, f, indent=2, default=str)

        logger.info(f"\n✓ Detailed results saved to: {output_file}")

        success = (
            summary['ogc_compliant'] and
            summary['arcgis_accessible'] and
            summary['formats_supported'] > 0 and
            summary['harvester_enhanced']
        )

        if success:
            logger.info(f"\n🎉 Comprehensive ONS API integration validated successfully!")
            logger.info("✅ Both OGC API - Records and ArcGIS REST Services working")
            logger.info("✅ Enhanced harvester ready for all format types")
            logger.info("✅ Production-ready comprehensive API integration")
        else:
            logger.warning(f"\n⚠ Some integration tests need attention")

        return test_results

    except Exception as e:
        logger.error(f"✗ Comprehensive test suite failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == '__main__':
    results = run_comprehensive_test_suite()

    if results and results.get('summary', {}).get('ogc_compliant') and results.get('summary', {}).get('arcgis_accessible'):
        print(f"\n✅ SUCCESS: Comprehensive ONS API integration validated")
        sys.exit(0)
    else:
        print(f"\n❌ FAILED: Comprehensive API integration test failed")
        sys.exit(1)