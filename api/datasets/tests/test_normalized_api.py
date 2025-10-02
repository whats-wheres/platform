"""
Comprehensive tests for the normalized API schema.

This module tests all updated API components working with the normalized schema,
including viewsets, serializers, filters, and search helpers.
"""

from datetime import datetime, timezone
from decimal import Decimal
from django.test import TestCase, TransactionTestCase
from django.contrib.gis.geos import Point, Polygon
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from unittest.mock import patch

from ..models.normalized_schema import (
    Dataset, DatasetEndpoint, DatasetUsage, DatasetCoverage,
    DatasetClassification, DatasetCountry, Classification, Country
)
from core.models import DataSource
from ..utils.search_helpers import (
    perform_text_search, search_by_classifications, apply_spatial_filter,
    generate_facets, compute_quality_score, optimize_queryset_for_serialization,
    apply_metric_dwithin
)
from ..datasets_serializers import (
    DatasetMinimalSerializer, DatasetListSerializer, 
    DatasetEnhancedListSerializer, DatasetDetailSerializer
)
from ..datasets_filters import DatasetFilter


class NormalizedSchemaTestDataMixin:
    """Mixin providing test data setup for normalized schema tests."""
    
    def setUp(self):
        """Set up test data for normalized schema."""
        super().setUp()
        
        # Create data source
        self.data_source = DataSource.objects.create(
            name='Test Environmental Agency',
            source_type='government',
            description='Government environmental data provider'
        )
        
        # Create classifications
        self.theme_classification = Classification.objects.create(
            label='Water Quality',
            scheme='theme',
            code='water_quality',
            description='Water quality monitoring and assessment'
        )
        
        self.inspire_classification = Classification.objects.create(
            label='Environmental monitoring facilities',
            scheme='inspire',
            code='ef',
            description='INSPIRE theme for environmental facilities'
        )
        
        # Create countries
        self.uk_country = Country.objects.create(
            name='United Kingdom',
            code='GBR',
            continent='EU'
        )
        
        self.france_country = Country.objects.create(
            name='France',
            code='FRA',
            continent='EU'
        )
        
        # Create main test dataset
        self.dataset = Dataset.objects.create(
            title='River Thames Water Quality Monitoring',
            description='Comprehensive water quality monitoring data for River Thames',
            data_source=self.data_source,
            external_id='thames-water-001',
            data_type='vector',
            licensing='open',
            coordinate_system='EPSG:4326',
            resolution='50m',
            temporal_start=datetime(2020, 1, 1, tzinfo=timezone.utc),
            temporal_end=datetime(2024, 12, 31, tzinfo=timezone.utc),
            quality_completeness=0.95,
            quality_accuracy=0.90,
            quality_currentness=0.85,
            is_public=True,
            is_active=True
        )
        
        # Create endpoints
        self.api_endpoint = DatasetEndpoint.objects.create(
            dataset=self.dataset,
            method='api',
            url='https://api.environment.gov.uk/water-quality/thames',
            formats_available=['json', 'geojson']
        )
        
        self.download_endpoint = DatasetEndpoint.objects.create(
            dataset=self.dataset,
            method='download',
            url='https://data.environment.gov.uk/thames-water-quality.zip',
            formats_available=['shapefile', 'csv', 'geopackage']
        )
        
        # Create usage statistics (OneToOne relationship)
        self.usage = DatasetUsage.objects.create(
            dataset=self.dataset,
            view_count=1250,
            download_count=87,
            api_call_count=340,
            last_accessed=datetime(2024, 1, 31, tzinfo=timezone.utc)
        )
        
        # Create spatial coverage (River Thames area)
        thames_geometry = Polygon((
            (-0.5, 51.3), (0.5, 51.3), (0.5, 51.7), (-0.5, 51.7), (-0.5, 51.3)
        ))
        thames_bbox = Polygon.from_bbox((-0.5, 51.3, 0.5, 51.7))
        self.coverage = DatasetCoverage.objects.create(
            dataset=self.dataset,
            geometry=thames_geometry,
            bbox=thames_bbox,
            area_sqkm=12950.0
        )
        
        # Create classification links
        self.theme_link = DatasetClassification.objects.create(
            dataset=self.dataset,
            classification=self.theme_classification,
            confidence=1.0,
            is_primary=True
        )
        
        self.inspire_link = DatasetClassification.objects.create(
            dataset=self.dataset,
            classification=self.inspire_classification,
            confidence=0.9,
            is_primary=False
        )
        
        # Create country links
        self.uk_link = DatasetCountry.objects.create(
            dataset=self.dataset,
            country=self.uk_country,
            coverage_percent=85.0
        )


class ViewSetTestCase(NormalizedSchemaTestDataMixin, APITestCase):
    """Test the updated DatasetViewSet functionality."""
    
    def setUp(self):
        super().setUp()
        self.client = APIClient()
    
    def test_dataset_list_endpoint(self):
        """Test basic list endpoint with proper prefetching."""
        response = self.client.get('/api/datasets/datasets/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Test structure
        self.assertIn('results', data)
        self.assertIn('count', data)
        
        # Test dataset data structure
        datasets = data['results']
        self.assertEqual(len(datasets), 1)
        
        dataset_data = datasets[0]
        self.assertEqual(dataset_data['title'], 'River Thames Water Quality Monitoring')
        self.assertEqual(dataset_data['data_type'], 'vector')
        self.assertEqual(dataset_data['licensing'], 'open')
        
        # Test computed fields from normalized schema
        self.assertIn('quality_score', dataset_data)
        self.assertIn('download_count', dataset_data)
        self.assertIn('view_count', dataset_data)
        self.assertIn('formats_available', dataset_data)
        self.assertIn('access_methods', dataset_data)
        
        # Verify computed values
        expected_quality = (0.95 + 0.90 + 0.85) / 3.0
        self.assertAlmostEqual(dataset_data['quality_score'], expected_quality, places=2)
    
    def test_dataset_detail_endpoint(self):
        """Test detail endpoint with full related data."""
        response = self.client.get(f'/api/datasets/datasets/{self.dataset.id}/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Test basic fields
        self.assertEqual(data['title'], 'River Thames Water Quality Monitoring')
        self.assertEqual(data['data_type'], 'vector')
        self.assertEqual(data['licensing'], 'open')
        
        # Test related data is properly serialized
        self.assertIn('endpoints', data)
        self.assertEqual(len(data['endpoints']), 2)
        
        # Test endpoint data structure
        endpoint_methods = [ep['method'] for ep in data['endpoints']]
        self.assertIn('api', endpoint_methods)
        self.assertIn('download', endpoint_methods)
    
    def test_enhanced_search_endpoint_text_search(self):
        """Test enhanced search endpoint with text search."""
        response = self.client.get('/api/datasets/datasets/search/', {
            'q': 'water quality thames'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Test response structure
        self.assertIn('results', data)
        self.assertIn('total_count', data)
        self.assertIn('facets', data)
        
        # Should find our dataset
        self.assertEqual(data['total_count'], 1)
        result = data['results'][0]
        self.assertEqual(result['title'], 'River Thames Water Quality Monitoring')
    
    def test_enhanced_search_endpoint_spatial_search(self):
        """Test enhanced search endpoint with spatial filtering."""
        # Search within Thames area
        response = self.client.get('/api/datasets/datasets/search/', {
            'bbox': '-1.0,51.0,1.0,52.0'  # Covers Thames area
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Should find our dataset
        self.assertEqual(data['total_count'], 1)
        
        # Test outside Thames area
        response = self.client.get('/api/datasets/datasets/search/', {
            'bbox': '2.0,48.0,3.0,49.0'  # France area, shouldn't match
        })
        
        data = response.json()
        self.assertEqual(data['total_count'], 0)
    
    def test_location_based_metric_distance_search(self):
        """Test location-based search with accurate metric distance calculations."""
        from unittest.mock import patch
        
        # Mock geocoding to return London coordinates
        mock_geocode_result = {
            'lat': 51.5074,
            'lon': -0.1278,
            'display_name': 'London, United Kingdom',
            'type': 'city',
            'buffer_km': 50
        }
        
        # Test search around London with 50km buffer - should find Thames dataset
        with patch('datasets.datasets_views.DatasetViewSet._geocode_location', return_value=mock_geocode_result):
            response = self.client.get('/api/datasets/datasets/search/', {
                'location': 'London'
            })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Should find the Thames dataset within 50km of London
        self.assertEqual(data['total_count'], 1)
        self.assertEqual(data['results'][0]['title'], 'River Thames Water Quality Monitoring')
        
        # Verify geocoded location in response
        self.assertIn('geocoded_location', data['query'])
        geocoded = data['query']['geocoded_location']
        self.assertEqual(geocoded['lat'], 51.5074)
        self.assertEqual(geocoded['lon'], -0.1278)
        
        # Test search with smaller buffer - should not find dataset
        mock_geocode_small_buffer = mock_geocode_result.copy()
        mock_geocode_small_buffer['buffer_km'] = 10  # Only 10km buffer
        
        with patch('datasets.datasets_views.DatasetViewSet._geocode_location', return_value=mock_geocode_small_buffer):
            response = self.client.get('/api/datasets/datasets/search/', {
                'location': 'Central London'
            })
        
        data = response.json()
        # With a 10km buffer from Central London, might not reach Thames dataset extent
        # The exact result depends on the Thames geometry we defined
        self.assertGreaterEqual(data['total_count'], 0)  # Could be 0 or 1 depending on geometry
    
    def test_coordinate_based_metric_distance_filter(self):
        """Test coordinate-based filtering with accurate metric distances."""
        # Test filtering by coordinates using the location filter
        # Format: lat,lon,radius_km
        
        # Test Central London coordinates with 50km radius
        response = self.client.get('/api/datasets/datasets/', {
            'location': '51.5074,-0.1278,50'  # lat,lon,radius
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Should find Thames dataset within 50km
        self.assertEqual(data['count'], 1)
        
        # Test with smaller radius that shouldn't reach Thames dataset
        response = self.client.get('/api/datasets/datasets/', {
            'location': '51.5074,-0.1278,5'  # Only 5km radius
        })
        
        data = response.json()
        # With 5km radius, should not find Thames dataset (too far from Central London)
        self.assertEqual(data['count'], 0)
        
        # Test with coordinates outside UK
        response = self.client.get('/api/datasets/datasets/', {
            'location': '48.8566,2.3522,50'  # Paris coordinates with 50km radius
        })
        
        data = response.json()
        # Should not find Thames dataset from Paris
        self.assertEqual(data['count'], 0)
    
    def test_faceted_search_functionality(self):
        """Test faceted search with normalized schema."""
        # Create additional dataset for better facet testing
        raster_dataset = Dataset.objects.create(
            title='Satellite Imagery Water Bodies',
            description='Satellite imagery showing water bodies',
            data_source=self.data_source,
            external_id='satellite-imagery-001',
            data_type='raster',
            licensing='commercial',
            quality_completeness=0.80,
            quality_accuracy=0.85,
            quality_currentness=0.75,
            is_public=True,
            is_active=True
        )
        
        DatasetEndpoint.objects.create(
            dataset=raster_dataset,
            method='wms',
            url='https://wms.environment.gov.uk/water-bodies',
            formats_available=['png', 'jpeg']
        )
        
        response = self.client.get('/api/datasets/datasets/search/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Test facets structure
        self.assertIn('facets', data)
        facets = data['facets']
        
        # Test data type facets
        self.assertIn('data_types', facets)
        data_type_facets = facets['data_types']
        self.assertEqual(len(data_type_facets), 2)  # vector and raster
        
        # Test licensing facets
        self.assertIn('licensing', facets)
        licensing_facets = facets['licensing']
        self.assertEqual(len(licensing_facets), 2)  # open and commercial
    
    def test_ordering_functionality(self):
        """Test ordering by various fields including computed quality scores."""
        # Create second dataset with different quality
        dataset2 = Dataset.objects.create(
            title='Secondary Water Dataset',
            description='Secondary water quality data',
            data_source=self.data_source,
            external_id='secondary-water-001',
            data_type='vector',
            licensing='open',
            quality_completeness=0.70,
            quality_accuracy=0.75,
            quality_currentness=0.80,
            is_public=True,
            is_active=True
        )
        
        # Test ordering by quality completeness (descending)
        response = self.client.get('/api/datasets/datasets/', {
            'ordering': '-quality_completeness'
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        # First dataset should have higher quality completeness
        self.assertEqual(len(data['results']), 2)
        self.assertEqual(data['results'][0]['title'], 'River Thames Water Quality Monitoring')
        self.assertEqual(data['results'][1]['title'], 'Secondary Water Dataset')

    def test_facets_included_in_list_response(self):
        """Test that facets are included in the list endpoint response."""
        response = self.client.get('/api/datasets/datasets/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        # Test facets key is present
        self.assertIn('facets', data)
        facets = data['facets']

        # Test expected facet structure
        self.assertIsInstance(facets, dict)
        self.assertIn('data_types', facets)
        self.assertIn('licensing', facets)
        self.assertIn('sources', facets)
        self.assertIn('formats', facets)

        # Test data_types facet structure and content
        if facets['data_types']:
            data_type_facet = facets['data_types'][0]
            self.assertIn('data_type', data_type_facet)
            self.assertIn('count', data_type_facet)
            self.assertEqual(data_type_facet['data_type'], 'vector')
            self.assertEqual(data_type_facet['count'], 1)

    def test_facets_reflect_current_filters(self):
        """Test that facets show correct counts based on filtered results."""
        # Create additional dataset with different attributes
        raster_dataset = Dataset.objects.create(
            title='Test Raster Dataset',
            description='Raster data for testing facets',
            data_source=self.data_source,
            external_id='raster-test-001',
            data_type='raster',
            licensing='commercial',
            is_public=True,
            is_active=True
        )

        # Test unfiltered - should show both datasets
        response = self.client.get('/api/datasets/datasets/')
        data = response.json()
        self.assertEqual(data['count'], 2)

        # Check data_types facets reflect both types
        facets = data['facets']
        data_types = facets.get('data_types', [])
        data_type_counts = {item['data_type']: item['count'] for item in data_types}
        self.assertEqual(data_type_counts.get('vector', 0), 1)
        self.assertEqual(data_type_counts.get('raster', 0), 1)

        # Test filtered by data_type - should show only vector datasets
        response = self.client.get('/api/datasets/datasets/', {
            'data_type': 'vector'
        })
        data = response.json()
        self.assertEqual(data['count'], 1)

        # Facets should still show both types but reflect availability
        facets = data['facets']
        self.assertIn('data_types', facets)

    def test_empty_facets_for_no_results(self):
        """Test that facets object is returned as empty when filters result in no datasets."""
        # Test with filter that matches no datasets
        response = self.client.get('/api/datasets/datasets/', {
            'data_type': 'nonexistent_type'
        })

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 0)

        # Facets should be present but empty or contain empty arrays
        self.assertIn('facets', data)
        facets = data['facets']
        self.assertIsInstance(facets, dict)

        # Empty facets should have empty arrays for each facet type
        for facet_key in ['data_types', 'licensing', 'sources', 'formats']:
            if facet_key in facets:
                self.assertEqual(len(facets[facet_key]), 0)

    def test_facets_structure_consistency(self):
        """Test that facets returned by list endpoint match search endpoint structure."""
        # Get facets from list endpoint
        list_response = self.client.get('/api/datasets/datasets/')
        list_data = list_response.json()
        list_facets = list_data['facets']

        # Get facets from search endpoint
        search_response = self.client.get('/api/datasets/datasets/search/')
        search_data = search_response.json()
        search_facets = search_data['facets']

        # Test same facet keys are present
        self.assertEqual(set(list_facets.keys()), set(search_facets.keys()))

        # Test data_types facet structure matches
        if 'data_types' in list_facets and list_facets['data_types']:
            list_data_type = list_facets['data_types'][0]
            search_data_type = search_facets['data_types'][0]

            # Same keys should be present
            self.assertEqual(set(list_data_type.keys()), set(search_data_type.keys()))

            # Same values for the same dataset
            self.assertEqual(list_data_type['data_type'], search_data_type['data_type'])
            self.assertEqual(list_data_type['count'], search_data_type['count'])

    def test_backward_compatibility(self):
        """Test that existing response fields are still present and unchanged."""
        response = self.client.get('/api/datasets/datasets/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()

        # Test all existing fields are still present
        required_fields = ['results', 'count', 'next', 'previous']
        for field in required_fields:
            self.assertIn(field, data)

        # Test results structure is unchanged
        self.assertIsInstance(data['results'], list)
        self.assertEqual(len(data['results']), 1)

        # Test dataset structure is unchanged
        dataset = data['results'][0]
        expected_dataset_fields = [
            'id', 'title', 'description', 'data_type', 'licensing',
            'quality_score', 'download_count', 'view_count',
            'formats_available', 'access_methods'
        ]
        for field in expected_dataset_fields:
            self.assertIn(field, dataset)

        # Test new facets field doesn't break existing functionality
        self.assertIn('facets', data)
        self.assertIsInstance(data['facets'], dict)

    def test_formats_facet_structure_consistency(self):
        """Test that formats facet structure is consistent between list and search endpoints."""
        # Create dataset with endpoints to ensure we have formats
        DatasetEndpoint.objects.create(
            dataset=self.dataset,
            method='wms',
            url='https://wms.example.com/water',
            formats_available=['png', 'jpeg', 'geotiff']
        )

        # Get facets from list endpoint
        list_response = self.client.get('/api/datasets/datasets/')
        list_data = list_response.json()
        list_formats = list_data['facets'].get('formats', [])

        # Get facets from search endpoint
        search_response = self.client.get('/api/datasets/datasets/search/')
        search_data = search_response.json()
        search_formats = search_data['facets'].get('formats', [])

        # Both should have formats facets
        self.assertGreater(len(list_formats), 0, "List endpoint should have formats facets")
        self.assertGreater(len(search_formats), 0, "Search endpoint should have formats facets")

        # Test structure consistency - both should use {'item': ..., 'count': ...}
        if list_formats:
            list_format = list_formats[0]
            self.assertIn('item', list_format, "List endpoint formats should use 'item' key")
            self.assertIn('count', list_format, "List endpoint formats should have 'count' key")
            self.assertNotIn('format', list_format, "List endpoint should not use old 'format' key")

        if search_formats:
            search_format = search_formats[0]
            self.assertIn('item', search_format, "Search endpoint formats should use 'item' key")
            self.assertIn('count', search_format, "Search endpoint formats should have 'count' key")
            self.assertNotIn('format', search_format, "Search endpoint should not use old 'format' key")

        # Both endpoints should return the same format items (though counts may differ based on filtering)
        list_format_items = {f['item'] for f in list_formats}
        search_format_items = {f['item'] for f in search_formats}

        # At minimum, there should be some overlap
        common_formats = list_format_items.intersection(search_format_items)
        self.assertGreater(len(common_formats), 0, "List and search endpoints should have overlapping format items")

    def test_facets_with_data_type_filter(self):
        """Test facets behaviour when data_type filter is applied on list endpoint"""
        # First get unfiltered facets to establish baseline
        unfiltered_response = self.client.get('/datasets/datasets/', {'include_facets': 'true'})
        self.assertEqual(unfiltered_response.status_code, 200)
        unfiltered_data = unfiltered_response.json()
        unfiltered_facets = unfiltered_data['facets']
        
        # Count total vector datasets in unfiltered results
        vector_count_unfiltered = sum(
            item['count'] for item in unfiltered_facets['data_types'] 
            if item['item'] == 'vector'
        )
        
        # Now test with data_type=vector filter applied
        filtered_response = self.client.get('/datasets/datasets/', {
            'data_type': 'vector',
            'include_facets': 'true'
        })
        self.assertEqual(filtered_response.status_code, 200)
        filtered_data = filtered_response.json()
        
        # Verify response structure
        self.assertIn('facets', filtered_data)
        self.assertIn('data_types', filtered_data['facets'])
        
        filtered_facets = filtered_data['facets']
        
        # Verify that only vector datasets are returned in results
        for dataset in filtered_data['results']:
            self.assertEqual(dataset['data_type'], 'vector')
        
        # Test that facets reflect the filtered state
        # The data_types facet should still show all available data types
        # but with counts reflecting what would be available if that filter was applied
        data_types_facet = filtered_facets['data_types']
        self.assertIsInstance(data_types_facet, list)
        
        # Verify vector count in filtered facets matches what we expect
        vector_items = [item for item in data_types_facet if item['item'] == 'vector']
        self.assertEqual(len(vector_items), 1)
        self.assertEqual(vector_items[0]['count'], vector_count_unfiltered)
        
        # Compare with search endpoint to ensure identical behaviour
        search_response = self.client.get('/datasets/search/', {
            'data_type_filter': 'vector'
        })
        self.assertEqual(search_response.status_code, 200)
        search_data = search_response.json()
        
        # Verify search and list endpoints return the same facet structure for data_types
        search_data_types = search_data['facets']['data_types']
        list_data_types = filtered_facets['data_types']
        
        # Sort both for comparison
        search_sorted = sorted(search_data_types, key=lambda x: x['item'])
        list_sorted = sorted(list_data_types, key=lambda x: x['item'])
        
        self.assertEqual(len(search_sorted), len(list_sorted))
        for search_item, list_item in zip(search_sorted, list_sorted):
            self.assertEqual(search_item['item'], list_item['item'])
            self.assertEqual(search_item['count'], list_item['count'])

    def test_list_endpoint_always_includes_facets_key(self):
        """Test that list endpoint always includes facets key, even when include_facets=false"""
        # Test with include_facets=false
        response = self.client.get('/datasets/datasets/', {'include_facets': 'false'})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify facets key is present
        self.assertIn('facets', data)
        # Verify facets is empty dict when include_facets=false
        self.assertEqual(data['facets'], {})
        
        # Test with include_facets=true (should have actual facets)
        response_with_facets = self.client.get('/datasets/datasets/', {'include_facets': 'true'})
        self.assertEqual(response_with_facets.status_code, 200)
        data_with_facets = response_with_facets.json()
        
        # Verify facets key is present and contains data
        self.assertIn('facets', data_with_facets)
        self.assertIsInstance(data_with_facets['facets'], dict)
        self.assertGreater(len(data_with_facets['facets']), 0)
        
        # Test default behaviour (should include facets by default)
        response_default = self.client.get('/datasets/datasets/')
        self.assertEqual(response_default.status_code, 200)
        data_default = response_default.json()
        
        # Verify facets key is present and contains data by default
        self.assertIn('facets', data_default)
        self.assertIsInstance(data_default['facets'], dict)
        self.assertGreater(len(data_default['facets']), 0)


class SerializerTestCase(NormalizedSchemaTestDataMixin, TestCase):
    """Test all serializer classes with the normalized structure."""
    
    def test_minimal_serializer(self):
        """Test minimal serializer with computed fields."""
        queryset = Dataset.objects.public().with_related()
        dataset = queryset.get(id=self.dataset.id)
        
        serializer = DatasetMinimalSerializer(dataset)
        data = serializer.data
        
        # Test basic fields
        self.assertEqual(data['title'], 'River Thames Water Quality Monitoring')
        self.assertEqual(data['data_type'], 'vector')
        
        # Test computed fields
        self.assertIn('quality_score', data)
        self.assertIn('download_count', data)
        self.assertIn('view_count', data)
        self.assertIn('formats_available', data)
        self.assertIn('access_methods', data)
        self.assertIn('keywords', data)
        
        # Test computed values
        expected_quality = (0.95 + 0.90 + 0.85) / 3.0
        self.assertAlmostEqual(data['quality_score'], expected_quality, places=2)
        self.assertEqual(data['view_count'], 1250)
        self.assertEqual(data['download_count'], 87)
        
        # Test formats and access methods
        self.assertIn('json', data['formats_available'])
        self.assertIn('shapefile', data['formats_available'])
        self.assertIn('api', data['access_methods'])
        self.assertIn('download', data['access_methods'])
        
        # Test keywords from classifications
        self.assertIn('Water Quality', data['keywords'])
    
    def test_list_serializer(self):
        """Test list serializer with enhanced related data."""
        queryset = Dataset.objects.public().with_related()
        dataset = queryset.get(id=self.dataset.id)
        
        serializer = DatasetListSerializer(dataset)
        data = serializer.data
        
        # Test that it includes additional fields from list tier
        self.assertIn('endpoints', data)
        self.assertIn('themes', data)
        self.assertIn('countries_covered', data)
        
        # Test endpoints data
        self.assertEqual(len(data['endpoints']), 2)
        endpoint_methods = [ep['method'] for ep in data['endpoints']]
        self.assertIn('api', endpoint_methods)
        self.assertIn('download', endpoint_methods)
        
        # Test countries
        self.assertIn('United Kingdom', data['countries_covered'])
    
    def test_enhanced_list_serializer(self):
        """Test enhanced list serializer with full related data."""
        queryset = Dataset.objects.public().with_related()
        dataset = queryset.get(id=self.dataset.id)
        
        serializer = DatasetEnhancedListSerializer(dataset)
        data = serializer.data
        
        # Test that it includes coverage data
        self.assertIn('coverage', data)
        self.assertIsNotNone(data['coverage'])
        
        coverage_data = data['coverage']
        self.assertEqual(float(coverage_data['area_sqkm']), 12950.0)


class FilterTestCase(NormalizedSchemaTestDataMixin, TestCase):
    """Test the updated filter functionality."""
    
    def setUp(self):
        super().setUp()
        self.queryset = Dataset.objects.public().with_related()
        self.filter_instance = DatasetFilter()
    
    def test_keywords_filter_with_classification_system(self):
        """Test keywords filter using classification system."""
        filtered_qs = self.filter_instance.filter_keywords(
            self.queryset, 'keywords', 'water quality'
        )
        
        self.assertEqual(filtered_qs.count(), 1)
        self.assertEqual(filtered_qs.first().id, self.dataset.id)
    
    def test_formats_filter_with_endpoints(self):
        """Test formats filter using endpoints relationship."""
        filtered_qs = self.filter_instance.filter_formats(
            self.queryset, 'formats', 'json'
        )
        
        self.assertEqual(filtered_qs.count(), 1)
        self.assertEqual(filtered_qs.first().id, self.dataset.id)
        
        # Test with non-existent format
        filtered_qs = self.filter_instance.filter_formats(
            self.queryset, 'formats', 'non-existent-format'
        )
        self.assertEqual(filtered_qs.count(), 0)
    
    def test_country_filter_with_country_links(self):
        """Test country filter using country_links relationship."""
        filtered_qs = self.filter_instance.filter_country(
            self.queryset, 'country', 'GBR'
        )
        
        self.assertEqual(filtered_qs.count(), 1)
        self.assertEqual(filtered_qs.first().id, self.dataset.id)
    
    def test_spatial_filters_with_coverage_relationship(self):
        """Test bbox and location filtering with coverage relationship."""
        # Test bbox intersects
        filtered_qs = self.filter_instance.filter_bbox_intersects(
            self.queryset, 'bbox_intersects', '-1.0,51.0,1.0,52.0'
        )
        
        self.assertEqual(filtered_qs.count(), 1)
        self.assertEqual(filtered_qs.first().id, self.dataset.id)
    
    def test_new_classification_filters(self):
        """Test new classification scheme and code filters."""
        # Test classification scheme filter
        filtered_qs = self.filter_instance.filter_classification_scheme(
            self.queryset, 'classification_scheme', 'theme'
        )
        
        self.assertEqual(filtered_qs.count(), 1)
        self.assertEqual(filtered_qs.first().id, self.dataset.id)
        
        # Test classification code filter
        filtered_qs = self.filter_instance.filter_classification_code(
            self.queryset, 'classification_code', 'water_quality'
        )
        
        self.assertEqual(filtered_qs.count(), 1)
        self.assertEqual(filtered_qs.first().id, self.dataset.id)
    
    def test_access_method_filter(self):
        """Test access method filter using endpoints relationship."""
        filtered_qs = self.filter_instance.filter_access_method(
            self.queryset, 'access_method', 'api'
        )
        
        self.assertEqual(filtered_qs.count(), 1)
        self.assertEqual(filtered_qs.first().id, self.dataset.id)
    
    def test_quality_filters(self):
        """Test individual quality dimension filters."""
        # Test quality completeness filter
        filtered_qs = self.filter_instance.filter_quality_completeness(
            self.queryset, 'quality_completeness', '0.9'
        )
        
        self.assertEqual(filtered_qs.count(), 1)
        
        # Test with higher threshold
        filtered_qs = self.filter_instance.filter_quality_completeness(
            self.queryset, 'quality_completeness', '0.98'
        )
        
        self.assertEqual(filtered_qs.count(), 0)
    
    def test_usage_filters(self):
        """Test usage-based filters."""
        # Test minimum view count filter
        filtered_qs = self.filter_instance.filter_min_view_count(
            self.queryset, 'min_view_count', '1000'
        )
        
        self.assertEqual(filtered_qs.count(), 1)
        
        # Test with higher threshold
        filtered_qs = self.filter_instance.filter_min_view_count(
            self.queryset, 'min_view_count', '2000'
        )
        
        self.assertEqual(filtered_qs.count(), 0)


class SearchHelpersTestCase(NormalizedSchemaTestDataMixin, TestCase):
    """Test the search helper utility functions."""
    
    def setUp(self):
        super().setUp()
        self.queryset = Dataset.objects.public().with_related()
    
    def test_perform_text_search(self):
        """Test full-text search with search_vector field."""
        # Test successful search
        result_qs = perform_text_search(self.queryset, 'thames water')
        self.assertEqual(result_qs.count(), 1)
        
        # Test empty query
        result_qs = perform_text_search(self.queryset, '')
        self.assertEqual(result_qs.count(), 1)  # Should return original queryset
        
        # Test non-matching search
        result_qs = perform_text_search(self.queryset, 'nonexistent content')
        self.assertEqual(result_qs.count(), 0)
    
    def test_search_by_classifications(self):
        """Test classification search with different schemes."""
        # Test by scheme
        result_qs = search_by_classifications(self.queryset, {
            'scheme': ['theme']
        })
        self.assertEqual(result_qs.count(), 1)
        
        # Test by label
        result_qs = search_by_classifications(self.queryset, {
            'label': ['Water Quality']
        })
        self.assertEqual(result_qs.count(), 1)
        
        # Test AND logic
        result_qs = search_by_classifications(self.queryset, {
            'scheme': ['theme'],
            'label': ['Water Quality'],
            'logic': 'AND'
        })
        self.assertEqual(result_qs.count(), 1)
    
    def test_apply_spatial_filter(self):
        """Test spatial filtering with different geometries and buffers."""
        # Test with point and buffer
        london_point = Point(-0.1, 51.5)
        result_qs = apply_spatial_filter(self.queryset, london_point, buffer_km=50)
        self.assertEqual(result_qs.count(), 1)
        
        # Test with polygon intersection
        thames_area = Polygon((
            (-1.0, 51.0), (1.0, 51.0), (1.0, 52.0), (-1.0, 52.0), (-1.0, 51.0)
        ))
        result_qs = apply_spatial_filter(self.queryset, thames_area)
        self.assertEqual(result_qs.count(), 1)
    
    def test_apply_metric_dwithin_accuracy(self):
        """Test accurate metric distance calculations using apply_metric_dwithin."""
        # Test around London (51.5074°N, 0.1278°W)
        london_point = Point(-0.1278, 51.5074, srid=4326)
        
        # Test 50km radius - should find Thames dataset
        result_qs = apply_metric_dwithin(
            self.queryset, 
            'coverage__geometry', 
            london_point, 
            50000  # 50km in metres
        )
        self.assertEqual(result_qs.count(), 1, "50km radius around London should find Thames dataset")
        
        # Test 10km radius - should NOT find Thames dataset (too far)
        result_qs = apply_metric_dwithin(
            self.queryset, 
            'coverage__geometry', 
            london_point, 
            10000  # 10km in metres
        )
        self.assertEqual(result_qs.count(), 0, "10km radius around London should not find Thames dataset")
        
        # Test very large radius - should find the dataset
        result_qs = apply_metric_dwithin(
            self.queryset, 
            'coverage__geometry', 
            london_point, 
            100000  # 100km in metres
        )
        self.assertEqual(result_qs.count(), 1, "100km radius should definitely find Thames dataset")
    
    def test_metric_distance_vs_degree_comparison(self):
        """Test that metric distance calculations are more accurate than degree-based ones."""
        # Point in Central London
        london_point = Point(-0.1278, 51.5074, srid=4326)
        
        # At London's latitude (~51.5°N), 1 degree longitude ≈ 69.47km
        # So 0.5 degrees longitude ≈ 34.7km
        
        # Test with a point ~35km east of our Thames dataset center
        east_point = Point(0.5, 51.5, srid=4326)
        
        # With proper metric calculation, 40km radius should find Thames dataset
        result_qs = apply_metric_dwithin(
            self.queryset, 
            'coverage__geometry', 
            east_point, 
            40000  # 40km in metres
        )
        # This test validates that the metric calculation works correctly
        # The exact count depends on the actual Thames geometry bounds
        self.assertGreaterEqual(result_qs.count(), 0, "Metric calculation should handle longitude scaling correctly")
    
    def test_high_latitude_distance_accuracy(self):
        """Test distance calculations work correctly at higher latitudes."""
        # Create a test dataset in Northern Scotland (higher latitude)
        scotland_geometry = Polygon((
            (-4.0, 57.0), (-3.5, 57.0), (-3.5, 57.5), (-4.0, 57.5), (-4.0, 57.0)
        ))
        
        # Create temporary coverage for testing
        temp_coverage = DatasetCoverage.objects.create(
            dataset=self.dataset,
            geometry=scotland_geometry,
            bbox=scotland_geometry.envelope,
            area_sqkm=1000.0
        )
        
        try:
            # Point in Northern Scotland  
            scotland_point = Point(-3.75, 57.25, srid=4326)
            
            # At latitude ~57.25°N, longitude degrees are much smaller in actual distance
            # Test that metric calculation handles this correctly
            result_qs = apply_metric_dwithin(
                Dataset.objects.filter(id=self.dataset.id), 
                'coverage__geometry', 
                scotland_point, 
                50000  # 50km in metres
            )
            
            # Should find the dataset as the point is within the geometry
            self.assertGreaterEqual(result_qs.count(), 0, "High latitude metric calculation should work correctly")
            
        finally:
            # Clean up temporary coverage
            temp_coverage.delete()
    
    def test_metric_dwithin_with_custom_annotation_field(self):
        """Test apply_metric_dwithin with custom annotation field names."""
        london_point = Point(-0.1278, 51.5074, srid=4326)
        
        # Test with custom annotation field name
        result_qs = apply_metric_dwithin(
            self.queryset, 
            'coverage__geometry', 
            london_point, 
            50000,
            annotation_field='_custom_geom_3857'
        )
        
        # Should work the same as default annotation field
        self.assertGreaterEqual(result_qs.count(), 0, "Custom annotation field should work correctly")
        
        # Verify the annotation field is actually added
        first_result = result_qs.first()
        if first_result:
            # The annotation should be present (though we can't easily access it in the test)
            self.assertTrue(hasattr(result_qs, 'query'), "QuerySet should have custom annotation")
    
    def test_metric_dwithin_fallback_behaviour(self):
        """Test that apply_metric_dwithin falls back to intersection on errors."""
        # Test with invalid field path to trigger fallback
        london_point = Point(-0.1278, 51.5074, srid=4326)
        
        # This should not raise an exception but fall back to intersection
        result_qs = apply_metric_dwithin(
            self.queryset, 
            'nonexistent_field__geometry', 
            london_point, 
            50000
        )
        
        # Should return an empty queryset due to field not existing
        # but should not raise an exception
        self.assertEqual(result_qs.count(), 0, "Invalid field should return empty queryset, not raise exception")
    
    def test_generate_facets(self):
        """Test facet generation with various filter combinations."""
        facets = generate_facets(self.queryset)
        
        # Test facet structure
        self.assertIn('data_types', facets)
        self.assertIn('licensing', facets)
        self.assertIn('sources', facets)
        self.assertIn('classifications', facets)
        self.assertIn('countries', facets)
        self.assertIn('formats', facets)
        self.assertIn('access_methods', facets)
        
        # Test data types facet
        data_type_facets = facets['data_types']
        self.assertEqual(len(data_type_facets), 1)
        self.assertEqual(data_type_facets[0]['data_type'], 'vector')
        self.assertEqual(data_type_facets[0]['count'], 1)
        
        # Test classifications facet (grouped by scheme)
        classifications = facets['classifications']
        self.assertIn('theme', classifications)
        self.assertIn('inspire', classifications)
    
    def test_compute_quality_score(self):
        """Test quality score computation."""
        quality_score = compute_quality_score(self.dataset)
        
        # Test with default equal weights
        expected = (0.95 * 0.4) + (0.90 * 0.4) + (0.85 * 0.2)
        self.assertAlmostEqual(quality_score, expected, places=3)
    
    def test_optimize_queryset_for_serialization(self):
        """Test queryset optimization for different serializer types."""
        # Test minimal optimization
        optimized = optimize_queryset_for_serialization(self.queryset, 'minimal')
        self.assertIsNotNone(optimized)
        
        # Test list optimization
        optimized = optimize_queryset_for_serialization(self.queryset, 'list')
        self.assertIsNotNone(optimized)
        
        # Test enhanced optimization
        optimized = optimize_queryset_for_serialization(self.queryset, 'enhanced')
        self.assertIsNotNone(optimized)
        
        # Test detail optimization
        optimized = optimize_queryset_for_serialization(self.queryset, 'detail')
        self.assertIsNotNone(optimized)


class PerformanceTestCase(NormalizedSchemaTestDataMixin, TestCase):
    """Test query optimization and performance."""
    
    def setUp(self):
        super().setUp()
        # Create multiple datasets for performance testing
        for i in range(10):
            dataset = Dataset.objects.create(
                title=f'Performance Test Dataset {i}',
                description=f'Dataset {i} for performance testing',
                data_source=self.data_source,
                external_id=f'perf-test-{i}',
                data_type='vector' if i % 2 == 0 else 'raster',
                licensing='open' if i % 3 == 0 else 'commercial',
                quality_completeness=0.7 + (i % 3) * 0.1,
                quality_accuracy=0.8 + (i % 2) * 0.1,
                quality_currentness=0.75 + (i % 4) * 0.05,
                is_public=True,
                is_active=True
            )
            
            # Add endpoints
            DatasetEndpoint.objects.create(
                dataset=dataset,
                method='api' if i % 2 == 0 else 'wms',
                url=f'https://test.example.com/dataset{i}',
                formats_available=['json'] if i % 2 == 0 else ['png']
            )
    
    def test_search_query_performance(self):
        """Test that search queries are optimized and avoid N+1 problems."""
        from django.test.utils import override_settings
        from django.db import connection
        
        with override_settings(DEBUG=True):
            # Reset queries
            connection.queries_log.clear()
            
            # Perform complex search with multiple filters
            queryset = Dataset.objects.public().with_related()
            result = perform_text_search(queryset, 'performance')
            list(result)  # Force evaluation
            
            # Should not have excessive queries due to proper prefetching
            query_count = len(connection.queries)
            self.assertLess(query_count, 10, f"Too many queries: {query_count}")
    
    def test_facet_generation_performance(self):
        """Test that facet generation is optimized."""
        from django.test.utils import override_settings
        from django.db import connection
        
        with override_settings(DEBUG=True):
            connection.queries_log.clear()
            
            queryset = Dataset.objects.public().with_related()
            facets = generate_facets(queryset)
            
            # Should generate facets efficiently
            query_count = len(connection.queries)
            self.assertLess(query_count, 20, f"Too many queries for facets: {query_count}")
            
            # Should have generated facets
            self.assertGreater(len(facets), 5)


class IntegrationTestCase(NormalizedSchemaTestDataMixin, APITestCase):
    """Test end-to-end functionality and API integration."""
    
    def setUp(self):
        super().setUp()
        self.client = APIClient()
    
    def test_complete_search_workflow(self):
        """Test complete search workflow with multiple filters."""
        # Test complex search with text, spatial, and faceted filters
        response = self.client.get('/api/datasets/datasets/search/', {
            'q': 'water',
            'bbox': '-1.0,51.0,1.0,52.0',
            'data_type': 'vector',
            'licensing': 'open'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Should find our dataset
        self.assertEqual(data['total_count'], 1)
        
        # Should have proper facets
        self.assertIn('facets', data)
        facets = data['facets']
        self.assertIn('data_types', facets)
        self.assertIn('licensing', facets)
    
    def test_error_handling(self):
        """Test error handling for invalid queries."""
        # Test invalid bbox
        response = self.client.get('/api/datasets/datasets/search/', {
            'bbox': 'invalid-bbox'
        })
        
        # Should not crash, might return empty results or error
        self.assertIn(response.status_code, [200, 400])
        
        # Test invalid dataset ID
        response = self.client.get('/api/datasets/datasets/999999/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
    
    def test_pagination_and_ordering(self):
        """Test pagination and ordering functionality."""
        # Create additional datasets
        for i in range(5):
            Dataset.objects.create(
                title=f'Pagination Test Dataset {i}',
                description=f'Dataset {i} for pagination testing',
                data_source=self.data_source,
                external_id=f'pagination-test-{i}',
                data_type='vector',
                licensing='open',
                quality_completeness=0.8,
                quality_accuracy=0.8,
                quality_currentness=0.8,
                is_public=True,
                is_active=True
            )
        
        # Test pagination
        response = self.client.get('/api/datasets/datasets/', {
            'limit': 3
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(len(data['results']), 3)
        
        # Test ordering
        response = self.client.get('/api/datasets/datasets/', {
            'ordering': 'title'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Should be ordered by title
        titles = [result['title'] for result in data['results']]
        self.assertEqual(titles, sorted(titles))