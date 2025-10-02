"""
Comprehensive tests for normalized API schema.

This module tests the API endpoints and functionality after the migration
from the wide 70+ field Dataset model to the normalized 8-table schema.
"""

import pytest
import json
from datetime import datetime, timezone
from decimal import Decimal
from django.test import TestCase, TransactionTestCase
from django.contrib.auth.models import User
from django.contrib.gis.geos import Point, Polygon
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from unittest.mock import patch

from .models.normalized_schema import (
    Dataset, DatasetEndpoint, DatasetUsage, DatasetMetadata, 
    DatasetCoverage, DatasetClassificationLink, DatasetCountryLink,
    Classification, Country
)
from core.models import DataSource
from .search_helpers import (
    SearchQueryBuilder, FacetGenerator, ResultProcessor, 
    QueryOptimizer, SearchMetrics
)


class NormalizedSchemaTestCase(TestCase):
    """Base test case with normalized schema test data."""
    
    def setUp(self):
        """Set up test data for normalized schema."""
        # Create data source
        self.data_source = DataSource.objects.create(
            name='Test Data Source',
            source_type='government',
            description='Test data source for testing'
        )
        
        # Create classifications
        self.theme_classification = Classification.objects.create(
            label='Environment',
            classification_type='theme',
            description='Environmental data'
        )
        
        self.keyword_classification = Classification.objects.create(
            label='Water Quality',
            classification_type='keyword',
            description='Water quality monitoring'
        )
        
        # Create countries
        self.uk_country = Country.objects.create(
            name='United Kingdom',
            iso_code='GBR',
            continent='Europe'
        )
        
        self.france_country = Country.objects.create(
            name='France',
            iso_code='FRA',
            continent='Europe'
        )
        
        # Create main dataset
        self.dataset = Dataset.objects.create(
            title='Test Water Quality Dataset',
            description='A comprehensive water quality monitoring dataset',
            data_source=self.data_source,
            data_type='vector',
            vector_type='point',
            licensing='open',
            coordinate_system='EPSG:4326',
            resolution_meters=Decimal('100.0'),
            scale_denominator=50000,
            temporal_start=datetime(2020, 1, 1, tzinfo=timezone.utc),
            temporal_end=datetime(2023, 12, 31, tzinfo=timezone.utc),
            quality_completeness=0.95,
            quality_accuracy=0.90,
            quality_currentness=0.85,
            is_public=True,
            is_available=True
        )
        
        # Create endpoints
        self.api_endpoint = DatasetEndpoint.objects.create(
            dataset=self.dataset,
            endpoint_type='api',
            url='https://api.example.com/water-quality',
            formats_available=['json', 'geojson'],
            description='REST API endpoint'
        )
        
        self.download_endpoint = DatasetEndpoint.objects.create(
            dataset=self.dataset,
            endpoint_type='download',
            url='https://data.example.com/water-quality.zip',
            formats_available=['shapefile', 'geopackage'],
            description='Download endpoint'
        )
        
        # Create usage records
        self.view_usage = DatasetUsage.objects.create(
            dataset=self.dataset,
            usage_type='view',
            count=150,
            period_start=datetime(2024, 1, 1, tzinfo=timezone.utc),
            period_end=datetime(2024, 1, 31, tzinfo=timezone.utc)
        )
        
        self.download_usage = DatasetUsage.objects.create(
            dataset=self.dataset,
            usage_type='download',
            count=45,
            period_start=datetime(2024, 1, 1, tzinfo=timezone.utc),
            period_end=datetime(2024, 1, 31, tzinfo=timezone.utc)
        )
        
        # Create coverage
        coverage_geom = Polygon.from_bbox((-2.0, 50.0, 1.0, 52.0))  # Rough UK bbox
        self.coverage = DatasetCoverage.objects.create(
            dataset=self.dataset,
            coverage_type='administrative',
            geometry=coverage_geom,
            area_sqkm=Decimal('50000.0'),
            description='UK coverage area'
        )
        
        # Create classification links
        self.theme_link = DatasetClassificationLink.objects.create(
            dataset=self.dataset,
            classification=self.theme_classification
        )
        
        self.keyword_link = DatasetClassificationLink.objects.create(
            dataset=self.dataset,
            classification=self.keyword_classification
        )
        
        # Create country links
        self.uk_link = DatasetCountryLink.objects.create(
            dataset=self.dataset,
            country=self.uk_country
        )
    
    def create_additional_dataset(self, title_suffix='2'):
        """Create additional dataset for testing."""
        dataset2 = Dataset.objects.create(
            title=f'Test Dataset {title_suffix}',
            description=f'Additional test dataset {title_suffix}',
            data_source=self.data_source,
            data_type='raster',
            licensing='commercial',
            quality_completeness=0.80,
            quality_accuracy=0.75,
            quality_currentness=0.70,
            is_public=True,
            is_available=True
        )
        
        # Create endpoint for additional dataset
        DatasetEndpoint.objects.create(
            dataset=dataset2,
            endpoint_type='wms',
            url=f'https://wms.example.com/dataset{title_suffix}',
            formats_available=['png', 'jpeg'],
            description=f'WMS endpoint for dataset {title_suffix}'
        )
        
        return dataset2


class DatasetAPITestCase(NormalizedSchemaTestCase, APITestCase):
    """Test dataset API endpoints with normalized schema."""
    
    def setUp(self):
        super().setUp()
        self.client = APIClient()
    
    def test_dataset_list_api(self):
        """Test dataset list endpoint returns correct data."""
        url = '/api/datasets/datasets/'
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Check structure
        self.assertIn('results', data)
        self.assertIn('count', data)
        
        # Check dataset data
        datasets = data['results']
        self.assertEqual(len(datasets), 1)
        
        dataset_data = datasets[0]
        self.assertEqual(dataset_data['title'], 'Test Water Quality Dataset')
        self.assertEqual(dataset_data['data_type'], 'vector')
        self.assertEqual(dataset_data['licensing'], 'open')
        
        # Check computed fields from normalized schema
        self.assertIn('quality_score', dataset_data)
        self.assertIn('download_count', dataset_data)
        self.assertIn('view_count', dataset_data)
        self.assertIn('formats_available', dataset_data)
        self.assertIn('access_methods', dataset_data)
        self.assertIn('keywords', dataset_data)
        
        # Verify computed values
        expected_quality = (0.95 + 0.90 + 0.85) / 3.0
        self.assertAlmostEqual(dataset_data['quality_score'], expected_quality, places=2)
        self.assertEqual(dataset_data['download_count'], 45)
        self.assertEqual(dataset_data['view_count'], 150)
        self.assertIn('json', dataset_data['formats_available'])
        self.assertIn('shapefile', dataset_data['formats_available'])
        self.assertIn('api', dataset_data['access_methods'])
        self.assertIn('download', dataset_data['access_methods'])
        self.assertIn('Water Quality', dataset_data['keywords'])
    
    def test_dataset_detail_api(self):
        """Test dataset detail endpoint."""
        url = f'/api/datasets/datasets/{self.dataset.id}/'
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Check basic fields
        self.assertEqual(data['title'], 'Test Water Quality Dataset')
        self.assertEqual(data['data_type'], 'vector')
        
        # Check relationships are properly serialized
        self.assertIn('endpoints', data)
        self.assertEqual(len(data['endpoints']), 2)
        
        # Check endpoint data
        endpoint_types = [ep['endpoint_type'] for ep in data['endpoints']]
        self.assertIn('api', endpoint_types)
        self.assertIn('download', endpoint_types)
    
    def test_search_endpoint_text_search(self):
        """Test search endpoint with text search."""
        url = '/api/datasets/datasets/search/'
        response = self.client.get(url, {'q': 'water quality'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        self.assertIn('results', data)
        self.assertIn('total_count', data)
        self.assertIn('facets', data)
        
        # Should find our dataset
        self.assertEqual(data['total_count'], 1)
        dataset = data['results'][0]
        self.assertEqual(dataset['title'], 'Test Water Quality Dataset')
    
    def test_search_endpoint_spatial_search(self):
        """Test search endpoint with spatial search."""
        url = '/api/datasets/datasets/search/'
        # Search within UK bbox
        response = self.client.get(url, {
            'bbox': '-2.5,49.5,1.5,52.5'
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Should find our dataset as it intersects with search area
        self.assertEqual(data['total_count'], 1)
    
    def test_search_endpoint_filters(self):
        """Test search endpoint with various filters."""
        # Create additional dataset for filter testing
        self.create_additional_dataset()
        
        url = '/api/datasets/datasets/search/'
        
        # Test data type filter
        response = self.client.get(url, {'data_type': 'vector'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['total_count'], 1)  # Only vector dataset
        
        # Test licensing filter
        response = self.client.get(url, {'licensing': 'open'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['total_count'], 1)  # Only open license dataset
    
    def test_faceted_search(self):
        """Test faceted search functionality."""
        # Create additional datasets for better facet testing
        self.create_additional_dataset()
        
        url = '/api/datasets/datasets/search/'
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Check facets structure
        self.assertIn('facets', data)
        facets = data['facets']
        
        self.assertIn('data_types', facets)
        self.assertIn('licensing', facets)
        self.assertIn('sources', facets)
        self.assertIn('formats', facets)
        
        # Verify facet data
        data_type_facets = facets['data_types']
        self.assertTrue(len(data_type_facets) >= 2)  # vector and raster
        
        # Check facet structure
        facet = data_type_facets[0]
        self.assertIn('data_type', facet)
        self.assertIn('count', facet)
    
    def test_statistics_endpoint(self):
        """Test statistics endpoint."""
        url = '/api/datasets/datasets/statistics/'
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        
        # Check required fields
        self.assertIn('total_datasets', data)
        self.assertIn('data_sources', data)
        self.assertIn('available_formats', data)
        self.assertIn('temporal_range', data)
        
        self.assertEqual(data['total_datasets'], 1)


class SearchHelpersTestCase(NormalizedSchemaTestCase):
    """Test search helper utilities."""
    
    def test_search_query_builder(self):
        """Test SearchQueryBuilder functionality."""
        queryset = Dataset.objects.all()
        
        # Test text search
        result = SearchQueryBuilder.build_text_search_query(queryset, 'water')
        self.assertTrue(result.exists())
        
        # Test quality filter
        result = SearchQueryBuilder.build_quality_filter(queryset, 0.8, 1.0)
        self.assertTrue(result.exists())
        
        # Test format filter
        result = SearchQueryBuilder.build_format_filter(queryset, ['json'])
        self.assertTrue(result.exists())
        
        # Test classification filter
        result = SearchQueryBuilder.build_classification_filter(queryset, ['Water Quality'])
        self.assertTrue(result.exists())
        
        # Test country filter
        result = SearchQueryBuilder.build_country_filter(queryset, ['GBR'])
        self.assertTrue(result.exists())
    
    def test_facet_generator(self):
        """Test FacetGenerator functionality."""
        queryset = Dataset.objects.all()
        
        # Test individual facet generation
        data_type_facets = FacetGenerator.generate_data_type_facets(queryset)
        self.assertEqual(len(data_type_facets), 1)
        self.assertEqual(data_type_facets[0]['data_type'], 'vector')
        self.assertEqual(data_type_facets[0]['count'], 1)
        
        # Test format facets
        format_facets = FacetGenerator.generate_format_facets(queryset)
        self.assertTrue(len(format_facets) >= 2)  # json, geojson, shapefile, geopackage
        
        # Test all facets
        all_facets = FacetGenerator.generate_all_facets(queryset)
        self.assertIn('data_types', all_facets)
        self.assertIn('formats', all_facets)
        self.assertIn('classifications', all_facets)
        self.assertIn('countries', all_facets)
    
    def test_result_processor(self):
        """Test ResultProcessor functionality."""
        # Test quality score calculation
        quality_score = ResultProcessor.calculate_quality_score(self.dataset)
        expected = (0.95 + 0.90 + 0.85) / 3.0
        self.assertAlmostEqual(quality_score, expected, places=2)
        
        # Test usage counts
        usage_counts = ResultProcessor.get_usage_counts(self.dataset)
        self.assertEqual(usage_counts['view'], 150)
        self.assertEqual(usage_counts['download'], 45)
        self.assertEqual(usage_counts['total'], 195)
        
        # Test formats
        formats = ResultProcessor.get_available_formats(self.dataset)
        self.assertIn('json', formats)
        self.assertIn('shapefile', formats)
        
        # Test access methods
        access_methods = ResultProcessor.get_access_methods(self.dataset)
        self.assertIn('api', access_methods)
        self.assertIn('download', access_methods)
        
        # Test coverage info
        coverage_info = ResultProcessor.get_coverage_info(self.dataset)
        self.assertEqual(len(coverage_info['geometries']), 1)
        self.assertEqual(coverage_info['total_area_sqkm'], 50000.0)
        
        # Test classifications
        classifications = ResultProcessor.get_classifications(self.dataset)
        self.assertIn('theme', classifications)
        self.assertIn('keyword', classifications)
        self.assertIn('Environment', classifications['theme'])
        
        # Test countries
        countries = ResultProcessor.get_countries(self.dataset)
        self.assertEqual(len(countries), 1)
        self.assertEqual(countries[0]['name'], 'United Kingdom')
        self.assertEqual(countries[0]['iso_code'], 'GBR')
    
    def test_query_optimizer(self):
        """Test QueryOptimizer functionality."""
        # Test different queryset types
        optimized_qs = QueryOptimizer.get_optimized_queryset()
        minimal_qs = QueryOptimizer.get_minimal_queryset()
        detailed_qs = QueryOptimizer.get_detailed_queryset()
        
        # All should return datasets
        self.assertTrue(optimized_qs.exists())
        self.assertTrue(minimal_qs.exists())
        self.assertTrue(detailed_qs.exists())
        
        # Test facet optimization
        facet_qs = QueryOptimizer.optimize_for_facets(Dataset.objects.all())
        self.assertTrue(facet_qs.exists())
    
    def test_search_metrics(self):
        """Test SearchMetrics functionality."""
        queryset = Dataset.objects.all()
        
        # Test search statistics
        stats = SearchMetrics.get_search_statistics(queryset)
        self.assertEqual(stats['total_datasets'], 1)
        self.assertAlmostEqual(stats['avg_quality_completeness'], 0.95, places=2)
        
        # Test quality distribution
        quality_dist = SearchMetrics.get_quality_distribution(queryset)
        self.assertIn('excellent', quality_dist)
        self.assertIn('good', quality_dist)
        self.assertIn('fair', quality_dist)
        self.assertIn('poor', quality_dist)


class DataModelIntegrityTestCase(NormalizedSchemaTestCase):
    """Test data model integrity and relationships."""
    
    def test_dataset_relationships(self):
        """Test that all relationships work correctly."""
        # Test forward relationships
        self.assertEqual(self.dataset.endpoints.count(), 2)
        self.assertEqual(self.dataset.usage.count(), 2)
        self.assertEqual(self.dataset.coverage.count(), 1)
        self.assertEqual(self.dataset.classification_links.count(), 2)
        self.assertEqual(self.dataset.country_links.count(), 1)
        
        # Test reverse relationships
        endpoint = self.dataset.endpoints.first()
        self.assertEqual(endpoint.dataset, self.dataset)
        
        usage = self.dataset.usage.first()
        self.assertEqual(usage.dataset, self.dataset)
        
        coverage = self.dataset.coverage.first()
        self.assertEqual(coverage.dataset, self.dataset)
    
    def test_model_managers(self):
        """Test custom model managers."""
        # Test public manager
        public_datasets = Dataset.objects.public()
        self.assertEqual(public_datasets.count(), 1)
        
        # Create private dataset
        private_dataset = Dataset.objects.create(
            title='Private Dataset',
            description='Private test dataset',
            data_source=self.data_source,
            data_type='vector',
            licensing='commercial',
            is_public=False,  # Private
            is_available=True
        )
        
        # Public manager should still return only 1
        self.assertEqual(Dataset.objects.public().count(), 1)
        
        # All manager should return 2
        self.assertEqual(Dataset.objects.all().count(), 2)
    
    def test_cascade_deletions(self):
        """Test that cascade deletions work properly."""
        dataset_id = self.dataset.id
        
        # Verify related objects exist
        self.assertTrue(DatasetEndpoint.objects.filter(dataset_id=dataset_id).exists())
        self.assertTrue(DatasetUsage.objects.filter(dataset_id=dataset_id).exists())
        self.assertTrue(DatasetCoverage.objects.filter(dataset_id=dataset_id).exists())
        
        # Delete dataset
        self.dataset.delete()
        
        # Verify related objects are also deleted
        self.assertFalse(DatasetEndpoint.objects.filter(dataset_id=dataset_id).exists())
        self.assertFalse(DatasetUsage.objects.filter(dataset_id=dataset_id).exists())
        self.assertFalse(DatasetCoverage.objects.filter(dataset_id=dataset_id).exists())


class PerformanceTestCase(NormalizedSchemaTestCase):
    """Test performance aspects of normalized schema."""
    
    def setUp(self):
        super().setUp()
        # Create multiple datasets for performance testing
        for i in range(10):
            self.create_additional_dataset(f'perf_{i}')
    
    @pytest.mark.performance
    def test_search_query_performance(self):
        """Test search query performance."""
        import time
        
        queryset = Dataset.objects.all()
        
        start_time = time.time()
        
        # Perform complex search with multiple filters
        result = SearchQueryBuilder.build_text_search_query(queryset, 'test')
        result = SearchQueryBuilder.build_quality_filter(result, 0.5, 1.0)
        
        # Force evaluation
        list(result)
        
        end_time = time.time()
        query_time = end_time - start_time
        
        # Should complete within reasonable time (adjust threshold as needed)
        self.assertLess(query_time, 1.0, "Search query took too long")
    
    @pytest.mark.performance
    def test_facet_generation_performance(self):
        """Test facet generation performance."""
        import time
        
        queryset = Dataset.objects.all()
        
        start_time = time.time()
        
        # Generate all facets
        facets = FacetGenerator.generate_all_facets(queryset)
        
        end_time = time.time()
        facet_time = end_time - start_time
        
        # Should complete within reasonable time
        self.assertLess(facet_time, 2.0, "Facet generation took too long")
        
        # Verify facets were generated
        self.assertIn('data_types', facets)
        self.assertIn('formats', facets)


class BackwardCompatibilityTestCase(NormalizedSchemaTestCase):
    """Test backward compatibility with existing API consumers."""
    
    def test_api_response_structure(self):
        """Test that API responses maintain expected structure."""
        url = '/api/datasets/datasets/'
        response = self.client.get(url)
        
        data = response.json()
        dataset = data['results'][0]
        
        # Check that expected fields are present (backward compatibility)
        expected_fields = [
            'id', 'title', 'description', 'data_type', 'licensing',
            'quality_score', 'download_count', 'view_count',
            'formats_available', 'access_methods', 'keywords',
            'created_at', 'updated_at'
        ]
        
        for field in expected_fields:
            self.assertIn(field, dataset, f"Missing expected field: {field}")
    
    def test_search_response_structure(self):
        """Test that search responses maintain expected structure."""
        url = '/api/datasets/datasets/search/'
        response = self.client.get(url)
        
        data = response.json()
        
        # Check top-level structure
        expected_keys = ['results', 'count', 'total_count', 'facets', 'query']
        for key in expected_keys:
            self.assertIn(key, data, f"Missing expected key: {key}")
        
        # Check facets structure
        facets = data['facets']
        expected_facet_types = ['data_types', 'licensing', 'sources', 'formats']
        for facet_type in expected_facet_types:
            self.assertIn(facet_type, facets, f"Missing expected facet: {facet_type}")


# Test utilities for running specific test groups
class TestRunner:
    """Utility class for running specific test groups."""
    
    @staticmethod
    def run_api_tests():
        """Run only API tests."""
        import subprocess
        subprocess.run([
            'python', 'manage.py', 'test', 
            'datasets.test_normalized_api.DatasetAPITestCase'
        ])
    
    @staticmethod
    def run_helper_tests():
        """Run only helper utility tests."""
        import subprocess
        subprocess.run([
            'python', 'manage.py', 'test', 
            'datasets.test_normalized_api.SearchHelpersTestCase'
        ])
    
    @staticmethod
    def run_performance_tests():
        """Run only performance tests."""
        import subprocess
        subprocess.run([
            'python', 'manage.py', 'test', 
            'datasets.test_normalized_api.PerformanceTestCase',
            '--settings=settings.test_performance'
        ])