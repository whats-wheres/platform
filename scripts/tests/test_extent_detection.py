#!/usr/bin/env python3
"""
Test script for the Dataset Extent Detection System
Tests all detection strategies and validates correct extents for known datasets
"""

import os
import sys
import django
from typing import Dict, Any, List, Tuple

# Add the Django project to the Python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
api_path = os.path.join(project_root, 'gis_data_platform', 'api')
sys.path.insert(0, api_path)

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gis_data_platform.settings')
django.setup()

# Now import Django modules
from datasets.extent_detection import (
    ExtentDetectionService,
    detect_dataset_extent,
    create_geometry_from_detected_extent,
    EXTENT_DETECTION_CONFIG
)


def test_configuration_lookup():
    """Test configuration-based extent detection"""
    print("\n=== Testing Configuration Lookup Strategy ===")

    test_cases = [
        {
            'metadata': {
                'external_id': 'usgs-srtm-global-30m',
                'title': 'SRTM Global 30m DEM',
                'description': 'Global elevation data',
                'source': 'usgs'
            },
            'expected_extent': [-180.0, -56.0, 180.0, 60.0],
            'expected_method': 'configuration'
        },
        {
            'metadata': {
                'external_id': 'usgs-aster-gdem-v3',
                'title': 'ASTER Global DEM V3',
                'description': 'Global elevation model',
                'source': 'usgs'
            },
            'expected_extent': [-180.0, -83.0, 180.0, 83.0],
            'expected_method': 'configuration'
        },
        {
            'metadata': {
                'external_id': 'usgs-landsat-collection-2',
                'title': 'Landsat Collection 2',
                'description': 'Satellite imagery collection',
                'source': 'usgs'
            },
            'expected_extent': [-180.0, -82.0, 180.0, 82.0],
            'expected_method': 'configuration'
        }
    ]

    for i, test_case in enumerate(test_cases, 1):
        metadata = test_case['metadata']
        expected_extent = test_case['expected_extent']
        expected_method = test_case['expected_method']

        extent, method = detect_dataset_extent(metadata)

        print(f"Test {i}: {metadata['external_id']}")
        print(f"  Expected: {expected_extent} via {expected_method}")
        print(f"  Actual:   {extent} via {method}")

        if extent == expected_extent and method == expected_method:
            print(f"  ✅ PASS")
        else:
            print(f"  ❌ FAIL")
        print()


def test_keyword_detection():
    """Test keyword-based extent detection"""
    print("\n=== Testing Keyword Detection Strategy ===")

    test_cases = [
        {
            'metadata': {
                'external_id': 'test-global-dataset',
                'title': 'Global Temperature Data',
                'description': 'Worldwide temperature measurements',
                'source': 'test'
            },
            'expected_pattern': 'global',
            'expected_extent': [-180.0, -90.0, 180.0, 90.0]
        },
        {
            'metadata': {
                'external_id': 'test-srtm-data',
                'title': 'SRTM Elevation Model',
                'description': 'Terrain elevation from SRTM mission',
                'source': 'test'
            },
            'expected_pattern': 'srtm',
            'expected_extent': [-180.0, -56.0, 180.0, 60.0]
        },
        {
            'metadata': {
                'external_id': 'test-landsat-imagery',
                'title': 'Landsat Satellite Imagery',
                'description': 'Multispectral Landsat data',
                'source': 'test'
            },
            'expected_pattern': 'landsat',
            'expected_extent': [-180.0, -82.0, 180.0, 82.0]
        }
    ]

    for i, test_case in enumerate(test_cases, 1):
        metadata = test_case['metadata']
        expected_extent = test_case['expected_extent']
        expected_pattern = test_case['expected_pattern']

        extent, method = detect_dataset_extent(metadata)

        print(f"Test {i}: {metadata['external_id']} (pattern: {expected_pattern})")
        print(f"  Expected: {expected_extent} via keywords")
        print(f"  Actual:   {extent} via {method}")

        if extent == expected_extent and method == 'keywords':
            print(f"  ✅ PASS")
        else:
            print(f"  ❌ FAIL")
        print()


def test_provider_defaults():
    """Test provider-based default extent detection"""
    print("\n=== Testing Provider Default Strategy ===")

    test_cases = [
        {
            'metadata': {
                'external_id': 'test-nasa-dataset',
                'title': 'NASA Climate Data',
                'description': 'Climate measurements',
                'source': 'nasa',
                'source_name': 'NASA'
            },
            'expected_extent': [-180.0, -90.0, 180.0, 90.0]
        },
        {
            'metadata': {
                'external_id': 'test-esa-dataset',
                'title': 'ESA Satellite Data',
                'description': 'European satellite measurements',
                'source': 'esa',
                'source_name': 'ESA'
            },
            'expected_extent': [-180.0, -84.0, 180.0, 84.0]
        }
    ]

    for i, test_case in enumerate(test_cases, 1):
        metadata = test_case['metadata']
        expected_extent = test_case['expected_extent']

        extent, method = detect_dataset_extent(metadata)

        print(f"Test {i}: {metadata['external_id']} (provider: {metadata['source']})")
        print(f"  Expected: {expected_extent} via provider_default")
        print(f"  Actual:   {extent} via {method}")

        if extent == expected_extent and method == 'provider_default':
            print(f"  ✅ PASS")
        else:
            print(f"  ❌ FAIL")
        print()


def test_global_fallback():
    """Test global fallback strategy"""
    print("\n=== Testing Global Fallback Strategy ===")

    metadata = {
        'external_id': 'unknown-dataset',
        'title': 'Unknown Dataset',
        'description': 'Some random dataset',
        'source': 'unknown'
    }

    extent, method = detect_dataset_extent(metadata)
    expected_extent = [-180.0, -90.0, 180.0, 90.0]

    print(f"Test: {metadata['external_id']}")
    print(f"  Expected: {expected_extent} via global_fallback")
    print(f"  Actual:   {extent} via {method}")

    if extent == expected_extent and method == 'global_fallback':
        print(f"  ✅ PASS")
    else:
        print(f"  ❌ FAIL")
    print()


def test_geometry_creation():
    """Test WKT geometry creation from extents"""
    print("\n=== Testing Geometry Creation ===")

    test_cases = [
        {
            'extent': [-180.0, -90.0, 180.0, 90.0],
            'description': 'Global extent'
        },
        {
            'extent': [-180.0, -56.0, 180.0, 60.0],
            'description': 'SRTM extent'
        },
        {
            'extent': [-8.74, 49.84, 1.96, 60.9],
            'description': 'UK extent'
        }
    ]

    service = ExtentDetectionService()

    for i, test_case in enumerate(test_cases, 1):
        extent = test_case['extent']
        description = test_case['description']

        try:
            geometry = service.create_geometry_from_extent(extent)
            print(f"Test {i}: {description}")
            print(f"  Extent: {extent}")
            print(f"  Geometry: {geometry}")

            # Basic validation - should be a POLYGON string
            if geometry.startswith('POLYGON((') and geometry.endswith('))'):
                print(f"  ✅ PASS - Valid WKT format")
            else:
                print(f"  ❌ FAIL - Invalid WKT format")

        except Exception as e:
            print(f"Test {i}: {description}")
            print(f"  ❌ FAIL - Exception: {e}")
        print()


def test_end_to_end_with_real_usgs_data():
    """Test end-to-end with real USGS dataset metadata"""
    print("\n=== Testing End-to-End with Real USGS Data ===")

    # Simulate metadata that would come from USGS harvester
    usgs_datasets = [
        {
            'external_id': 'usgs-srtm-global-30m',
            'title': 'SRTM Global 30m Digital Elevation Model',
            'description': 'Global 30-meter resolution digital elevation model derived from NASA Shuttle Radar Topography Mission',
            'source': 'usgs',
            'source_name': 'USGS'
        },
        {
            'external_id': 'usgs-landsat-c2-l2',
            'title': 'Landsat Collection 2 Level-2 Surface Reflectance',
            'description': 'Landsat Collection 2 Level-2 surface reflectance products covering Global',
            'source': 'usgs',
            'source_name': 'USGS'
        },
        {
            'external_id': 'usgs-earthquake-global',
            'title': 'USGS Earthquake Catalog - Global',
            'description': 'Real-time and historical earthquake data for Global and surrounding regions',
            'source': 'usgs',
            'source_name': 'USGS'
        }
    ]

    for i, metadata in enumerate(usgs_datasets, 1):
        print(f"Test {i}: {metadata['external_id']}")

        try:
            # Test extent detection
            extent, method = detect_dataset_extent(metadata)
            print(f"  Extent: {extent} (detected via {method})")

            # Test geometry creation
            geometry, geom_method = create_geometry_from_detected_extent(metadata)
            print(f"  Geometry: {geometry[:50]}... (via {geom_method})")

            # Validate extent is reasonable (not UK-only bounds)
            west, south, east, north = extent
            if west <= -180 and east >= 180:  # Should be global or near-global
                print(f"  ✅ PASS - Global coverage detected")
            elif west >= -10 and east <= 5:  # UK-only bounds (should not happen)
                print(f"  ❌ FAIL - UK-only bounds detected for global dataset")
            else:
                print(f"  ⚠️  PARTIAL - Regional coverage detected")

        except Exception as e:
            print(f"  ❌ FAIL - Exception: {e}")
        print()


def test_configuration_completeness():
    """Test that our configuration covers the expected datasets"""
    print("\n=== Testing Configuration Completeness ===")

    config = EXTENT_DETECTION_CONFIG

    print("Dataset-specific extents configured:")
    for dataset_id, extent in config['dataset_extents'].items():
        print(f"  {dataset_id}: {extent}")

    print(f"\nTotal configured datasets: {len(config['dataset_extents'])}")

    print("\nKeyword patterns configured:")
    for pattern, extent in config['keyword_patterns'].items():
        print(f"  {pattern}: {extent}")

    print(f"\nTotal keyword patterns: {len(config['keyword_patterns'])}")

    print("\nProvider defaults configured:")
    for provider, extent in config['provider_defaults'].items():
        print(f"  {provider}: {extent}")

    print(f"\nTotal providers: {len(config['provider_defaults'])}")
    print()


def main():
    """Run all extent detection tests"""
    print("Dataset Extent Detection System Test Suite")
    print("=" * 50)

    try:
        test_configuration_completeness()
        test_configuration_lookup()
        test_keyword_detection()
        test_provider_defaults()
        test_global_fallback()
        test_geometry_creation()
        test_end_to_end_with_real_usgs_data()

        print("\n" + "=" * 50)
        print("Test suite completed!")
        print("Review results above to verify extent detection is working correctly.")

    except Exception as e:
        print(f"\n❌ Test suite failed with exception: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()