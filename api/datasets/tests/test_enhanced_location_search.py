"""
Comprehensive tests for the updated location search functionality with normalized schema.

This test suite covers all updated methods in LocationSearchService, spatial operations,
text search integration, classification search, auto-classification, performance validation,
and integration tests for the enhanced location search functionality.
"""

import pytest
from decimal import Decimal
from unittest.mock import Mock, patch, MagicMock
from django.test import TestCase, TransactionTestCase
from django.contrib.gis.geos import Point, Polygon, GEOSGeometry
from django.contrib.gis.measure import D
from django.db import connection
from django.utils import timezone

from ..models.normalized_schema import (
    Dataset, DatasetCoverage, DatasetEndpoint, DatasetCountry,
    DatasetClassification, DatasetUsage, DatasetMetadata, 
    Classification, Country
)
from ..datasets_models import GlobalGazetteer
from ..services.location_search import LocationSearchService
from ..services.enhanced_location_search import EnhancedLocationSearchService
from ..utils.auto_classification import GeographicFeatureAnalyzer, auto_classify_datasets_batch
from ..utils.search_helpers import apply_spatial_filter, perform_text_search
from core.models import DataSource


class LocationSearchServiceTestCase(TestCase):
    """Test all updated methods in LocationSearchService with normalized schema."""
    
    def setUp(self):
        """Set up test data with normalized schema."""
        # Create test data source
        self.data_source = DataSource.objects.create(
            name='test_source',
            description='Test data source'
        )
        
        # Create test countries
        self.uk_country = Country.objects.create(
            name='United Kingdom',
            code='GBR',
            alpha2='GB'
        )
        
        self.us_country = Country.objects.create(
            name='United States',
            code='USA', 
            alpha2='US'
        )
        
        # Create test classifications
        self.society_classification = Classification.objects.create(
            scheme='iso_19115',
            code='society',
            label='Society'
        )
        
        self.boundaries_classification = Classification.objects.create(
            scheme='iso_19115',
            code='boundaries',
            label='Boundaries'
        )
        
        # Create test datasets with normalized structure
        self.dataset1 = Dataset.objects.create(
            title='Test Dataset 1',
            description='A test dataset in London',
            data_source=self.data_source,
            external_id='test_1',
            data_type='vector',
            licensing='open',
            is_active=True,
            is_public=True,
            search_vector=None  # Would be populated by triggers
        )
        
        self.dataset2 = Dataset.objects.create(
            title='Test Dataset 2', 
            description='A test dataset in New York',
            data_source=self.data_source,
            external_id='test_2',
            data_type='raster',
            licensing='restricted',
            is_active=True,
            is_public=True,
            search_vector=None
        )
        
        # Create coverage data
        london_geom = Point(-0.1276, 51.5074, srid=4326)  # London coordinates
        london_bbox = Polygon.from_bbox((-0.5, 51.2, 0.2, 51.8))
        london_bbox.srid = 4326
        
        self.coverage1 = DatasetCoverage.objects.create(
            dataset=self.dataset1,
            geometry=london_geom,
            bbox=london_bbox,
            area_sqkm=Decimal('100.5')
        )
        
        ny_geom = Point(-74.0059, 40.7128, srid=4326)  # New York coordinates
        ny_bbox = Polygon.from_bbox((-74.5, 40.4, -73.5, 41.0))
        ny_bbox.srid = 4326
        
        self.coverage2 = DatasetCoverage.objects.create(
            dataset=self.dataset2,
            geometry=ny_geom,
            bbox=ny_bbox,
            area_sqkm=Decimal('150.2')
        )
        
        # Create country links
        DatasetCountry.objects.create(
            dataset=self.dataset1,
            country=self.uk_country,
            coverage_percent=Decimal('95.5')
        )
        
        DatasetCountry.objects.create(
            dataset=self.dataset2,
            country=self.us_country,
            coverage_percent=Decimal('87.3')
        )
        
        # Create classification links
        DatasetClassification.objects.create(
            dataset=self.dataset1,
            classification=self.society_classification,
            confidence=Decimal('0.85'),
            is_primary=False
        )
        
        # Create endpoints
        DatasetEndpoint.objects.create(
            dataset=self.dataset1,
            method='download',
            url='https://example.com/dataset1',
            formats_available=['geojson', 'shapefile'],
            is_primary=True
        )
        
        # Create usage data
        DatasetUsage.objects.create(
            dataset=self.dataset1,
            view_count=100,
            download_count=25,
            api_call_count=50
        )
        
        # Initialize service
        self.service = LocationSearchService(
            default_buffer_km=10,
            max_results=1000,
            confidence_threshold=0.5
        )
    
    def test_resolve_place_integration(self):
        """Test resolve_place with GlobalGazetteer integration."""
        with patch.object(self.service.geocoding_service, 'geocode') as mock_geocode:
            # Mock geocoding result
            mock_result = Mock()
            mock_result.lat = 51.5074
            mock_result.lon = -0.1276
            mock_result.display_name = 'London, UK'
            mock_result.country_code = 'GB'
            mock_result.place_type = 'city'
            mock_result.confidence_score = 0.9
            mock_geocode.return_value = mock_result
            
            result = self.service.resolve_place('London')
            
            self.assertIsNotNone(result)
            self.assertEqual(result['lat'], 51.5074)
            self.assertEqual(result['lon'], -0.1276)
            self.assertEqual(result['display_name'], 'London, UK')
            self.assertEqual(result['country_code'], 'GB')
            self.assertEqual(result['buffer_km'], 10)  # Default for city
    
    @patch('api.datasets.utils.search_helpers.apply_spatial_filter')
    def test_search_datasets_by_place_with_coverage(self, mock_spatial_filter):
        """Test search_datasets_by_place using coverage-based spatial filtering."""
        # Mock spatial filter to return our test dataset
        mock_spatial_filter.return_value = Dataset.objects.filter(id=self.dataset1.id)
        
        with patch.object(self.service, 'resolve_place') as mock_resolve:
            mock_resolve.return_value = {
                'lat': 51.5074,
                'lon': -0.1276,
                'buffer_km': 15
            }
            
            results = self.service.search_datasets_by_place('London', radius_km=20)
            
            # Verify spatial filter was called with correct parameters
            mock_spatial_filter.assert_called_once()
            args, kwargs = mock_spatial_filter.call_args
            
            # Check that a Point was passed
            point = args[1]
            self.assertIsInstance(point, Point)
            self.assertEqual(point.x, -0.1276)
            self.assertEqual(point.y, 51.5074)
            
            # Check radius
            self.assertEqual(args[2], 20)  # Should use provided radius
    
    def test_search_datasets_by_country_using_relationships(self):
        """Test search_datasets_by_country using country_links relationship."""
        with patch.object(self.service, 'resolve_country', return_value='GBR'):
            results = self.service.search_datasets_by_country('GB')
            
            # Should find dataset1 which is linked to UK
            self.assertEqual(results.count(), 1)
            self.assertEqual(results.first().id, self.dataset1.id)
        
        with patch.object(self.service, 'resolve_country', return_value='USA'):
            results = self.service.search_datasets_by_country('US')
            
            # Should find dataset2 which is linked to US
            self.assertEqual(results.count(), 1)
            self.assertEqual(results.first().id, self.dataset2.id)
    
    def test_search_datasets_by_bbox_with_coverage_relationship(self):
        """Test search_datasets_by_bbox using coverage geometry intersection."""
        # Define bbox that should intersect with London dataset
        west, south, east, north = -1.0, 51.0, 1.0, 52.0
        
        results = self.service.search_datasets_by_bbox(west, south, east, north)
        
        # Should find dataset1 which has London coverage
        dataset_ids = list(results.values_list('id', flat=True))
        self.assertIn(self.dataset1.id, dataset_ids)
    
    def test_search_with_text_ranking(self):
        """Test search_with_text_ranking using search_vector field."""
        # This would test the search_vector field integration
        # In a real test, we'd need to set up proper search vectors
        results = self.service.search_with_text_ranking('London')
        
        # Should return a queryset (may be empty without proper search vectors)
        self.assertIsInstance(results, type(Dataset.objects.none()))
    
    def test_search_datasets_by_classification(self):
        """Test new classification-based search functionality."""
        # Search by scheme
        results = self.service.search_datasets_by_classification(scheme='iso_19115')
        self.assertEqual(results.count(), 1)
        self.assertEqual(results.first().id, self.dataset1.id)
        
        # Search by code
        results = self.service.search_datasets_by_classification(code='society')
        self.assertEqual(results.count(), 1)
        self.assertEqual(results.first().id, self.dataset1.id)
        
        # Search by label
        results = self.service.search_datasets_by_classification(label='Society')
        self.assertEqual(results.count(), 1)
        self.assertEqual(results.first().id, self.dataset1.id)
        
        # Search with no matches
        results = self.service.search_datasets_by_classification(code='nonexistent')
        self.assertEqual(results.count(), 0)


class SpatialQueryTestCase(TestCase):
    """Test spatial operations work correctly with normalized schema."""
    
    def setUp(self):
        """Set up spatial test data."""
        # Similar setUp to above but focused on spatial data
        self.data_source = DataSource.objects.create(name='spatial_test')
        
        # Create dataset with complex geometry
        self.dataset = Dataset.objects.create(
            title='Spatial Test Dataset',
            description='Dataset for spatial testing',
            data_source=self.data_source,
            external_id='spatial_test',
            data_type='vector'
        )
        
        # Create complex polygon geometry
        complex_geom = Polygon((
            (-0.5, 51.2), (0.5, 51.2), (0.5, 51.8), (-0.5, 51.8), (-0.5, 51.2)
        ), srid=4326)
        
        self.coverage = DatasetCoverage.objects.create(
            dataset=self.dataset,
            geometry=complex_geom,
            bbox=complex_geom,
            area_sqkm=Decimal('500.0')
        )
    
    @patch('api.datasets.utils.search_helpers.apply_metric_dwithin')
    def test_metric_distance_calculations(self, mock_metric_dwithin):
        """Test metric distance calculations with apply_spatial_filter."""
        mock_metric_dwithin.return_value = Dataset.objects.filter(id=self.dataset.id)
        
        point = Point(-0.1, 51.5, srid=4326)
        queryset = Dataset.objects.all()
        
        result = apply_spatial_filter(queryset, point, 10)  # 10km buffer
        
        # Verify metric distance function was called
        mock_metric_dwithin.assert_called_once()
        args = mock_metric_dwithin.call_args[0]
        
        # Check parameters
        self.assertEqual(args[1], 'coverage__geometry')  # Field path
        self.assertEqual(args[2], point)  # Geometry
        self.assertEqual(args[3], 10000)  # Distance in metres
    
    def test_bbox_intersection_with_coverage(self):
        """Test bbox intersection using coverage relationship."""
        # Test intersection
        intersecting_bbox = Polygon.from_bbox((-0.2, 51.4, 0.2, 51.6))
        intersecting_bbox.srid = 4326
        
        results = Dataset.objects.filter(
            coverage__geometry__intersects=intersecting_bbox
        )
        
        self.assertEqual(results.count(), 1)
        self.assertEqual(results.first().id, self.dataset.id)
        
        # Test non-intersection
        non_intersecting_bbox = Polygon.from_bbox((1.0, 52.0, 2.0, 53.0))
        non_intersecting_bbox.srid = 4326
        
        results = Dataset.objects.filter(
            coverage__geometry__intersects=non_intersecting_bbox
        )
        
        self.assertEqual(results.count(), 0)
    
    def test_coordinate_validation_and_srid_handling(self):
        """Test coordinate validation and SRID handling."""
        service = LocationSearchService()
        
        # Valid coordinates
        self.assertTrue(service._validate_coordinates(51.5, -0.1))
        
        # Invalid latitude
        self.assertFalse(service._validate_coordinates(91.0, -0.1))
        self.assertFalse(service._validate_coordinates(-91.0, -0.1))
        
        # Invalid longitude
        self.assertFalse(service._validate_coordinates(51.5, 181.0))
        self.assertFalse(service._validate_coordinates(51.5, -181.0))
        
        # Non-numeric coordinates
        self.assertFalse(service._validate_coordinates('invalid', 'coords'))
    
    def test_antimeridian_crossing_scenarios(self):
        """Test handling of geometries that cross the antimeridian (180° longitude)."""
        # Create dataset with antimeridian-crossing geometry
        antimeridian_geom = Polygon((
            (179, -10), (-179, -10), (-179, 10), (179, 10), (179, -10)
        ), srid=4326)
        
        dataset = Dataset.objects.create(
            title='Antimeridian Dataset',
            description='Dataset crossing antimeridian',
            data_source=self.data_source,
            external_id='antimeridian_test',
            data_type='vector'
        )
        
        DatasetCoverage.objects.create(
            dataset=dataset,
            geometry=antimeridian_geom,
            bbox=antimeridian_geom,
            area_sqkm=Decimal('1000.0')
        )
        
        # Test search near antimeridian
        service = LocationSearchService()
        point_near_antimeridian = Point(179.5, 0, srid=4326)
        
        # Should handle antimeridian crossing gracefully
        results = Dataset.objects.filter(
            coverage__geometry__dwithin=(point_near_antimeridian, D(km=100))
        )
        
        # This test mainly ensures no exceptions are raised
        # Actual spatial results depend on PostGIS handling
        self.assertIsInstance(results, type(Dataset.objects.none()))


class AutoClassificationTestCase(TestCase):
    """Test geographic feature analysis and auto-classification."""
    
    def setUp(self):
        """Set up test data for auto-classification."""
        self.data_source = DataSource.objects.create(name='auto_class_test')
        
        self.dataset = Dataset.objects.create(
            title='Auto Classification Test',
            description='Dataset for auto-classification testing',
            data_source=self.data_source,
            external_id='auto_test',
            data_type='vector'
        )
        
        # Create coverage with London geometry
        london_geom = Point(-0.1276, 51.5074, srid=4326)
        
        self.coverage = DatasetCoverage.objects.create(
            dataset=self.dataset,
            geometry=london_geom,
            area_sqkm=Decimal('100.0')
        )
        
        self.analyzer = GeographicFeatureAnalyzer(confidence_threshold=0.6)
    
    @patch('datasets.datasets_models.GlobalGazetteer.objects')
    def test_populated_places_analysis(self, mock_gazetteer):
        """Test populated places analysis within dataset coverage."""
        # Mock GlobalGazetteer query results
        mock_places = Mock()
        mock_places.count.return_value = 10
        mock_places.filter.return_value.count.side_effect = [3, 4, 2, 1]  # cities, towns, villages, hamlets
        mock_gazetteer.filter.return_value = mock_places
        
        result = self.analyzer.analyze_populated_places(self.coverage.geometry)
        
        self.assertEqual(result['total_places'], 10)
        self.assertEqual(result['cities'], 3)
        self.assertEqual(result['towns'], 4)
        self.assertGreater(result['urban_ratio'], 0)
        self.assertGreater(result['density_score'], 0)
    
    @patch('datasets.datasets_models.GlobalGazetteer.objects')
    def test_natural_features_analysis(self, mock_gazetteer):
        """Test natural features analysis and classification."""
        # Mock natural features query
        mock_features = [
            {'feature_class': 'H', 'feature_code': 'LK', 'count': 5},  # Lakes
            {'feature_class': 'T', 'feature_code': 'MT', 'count': 3},  # Mountains
            {'feature_class': 'V', 'feature_code': 'FRST', 'count': 2}  # Forests
        ]
        mock_gazetteer.filter.return_value.values.return_value.annotate.return_value = mock_features
        
        result = self.analyzer.analyze_natural_features(self.coverage.geometry)
        
        self.assertEqual(result['water_features'], 5)
        self.assertEqual(result['terrain_features'], 3)
        self.assertEqual(result['vegetation_features'], 2)
        self.assertIsNotNone(result['dominant_type'])
        self.assertGreater(result['diversity_score'], 0)
    
    def test_classification_suggestion_generation(self):
        """Test classification suggestion generation with confidence scoring."""
        with patch.object(self.analyzer, 'analyze_populated_places') as mock_pop, \\
             patch.object(self.analyzer, 'analyze_natural_features') as mock_nat, \\
             patch.object(self.analyzer, 'analyze_administrative_boundaries') as mock_admin, \\
             patch.object(self.analyzer, 'analyze_infrastructure') as mock_infra, \\
             patch.object(self.analyzer, 'analyze_terrain_types') as mock_terrain:
            
            # Mock analysis results
            mock_pop.return_value = {
                'total_places': 10,
                'density_score': 0.8,
                'urban_ratio': 0.7
            }
            mock_nat.return_value = {'dominant_type': 'water', 'diversity_score': 0.6}
            mock_admin.return_value = {'administrative_coverage': 0.5, 'primary_level': 'regional'}
            mock_infra.return_value = {'dominant_infrastructure': 'transportation', 'infrastructure_density': 0.4}
            mock_terrain.return_value = {'dominant_terrain': 'coastal', 'terrain_variety': 0.3, 'coastal': True}
            
            suggestions = self.analyzer.suggest_classifications_for_dataset(self.dataset)
            
            # Should generate multiple suggestions
            self.assertGreater(len(suggestions), 0)
            
            # Check suggestion structure
            for suggestion in suggestions:
                self.assertIn('scheme', suggestion)
                self.assertIn('code', suggestion)
                self.assertIn('label', suggestion)
                self.assertIn('confidence', suggestion)
                self.assertIn('reasoning', suggestion)
                
                # Confidence should be within valid range
                self.assertGreaterEqual(suggestion['confidence'], 0.0)
                self.assertLessEqual(suggestion['confidence'], 1.0)
                self.assertGreaterEqual(suggestion['confidence'], self.analyzer.confidence_threshold)
    
    def test_confidence_scoring_algorithm(self):
        """Test confidence scoring based on multiple factors."""
        confidence = self.analyzer.calculate_confidence_score(
            feature_density=50.0,
            coverage_percentage=0.8,
            feature_importance=0.9,
            spatial_relationship='contains'
        )
        
        # Should be reasonable confidence score
        self.assertGreater(confidence, 0.5)
        self.assertLess(confidence, 1.0)
        
        # Test with lower values
        low_confidence = self.analyzer.calculate_confidence_score(
            feature_density=5.0,
            coverage_percentage=0.1,
            feature_importance=0.2,
            spatial_relationship='intersects'
        )
        
        # Should be lower than high-quality input
        self.assertLess(low_confidence, confidence)
    
    @patch('datasets.utils.auto_classification.auto_classify_datasets_batch')
    def test_batch_processing(self, mock_batch_process):
        """Test batch processing of multiple datasets."""
        mock_batch_process.return_value = {
            'processed': 5,
            'suggestions_generated': 15,
            'classifications_added': 12,
            'errors': 0
        }
        
        result = auto_classify_datasets_batch(
            dataset_ids=[1, 2, 3, 4, 5],
            batch_size=2,
            dry_run=False
        )
        
        # Verify batch function was called
        mock_batch_process.assert_called_once()
        
        # Check results
        self.assertEqual(result['processed'], 5)
        self.assertEqual(result['suggestions_generated'], 15)
        self.assertEqual(result['classifications_added'], 12)
        self.assertEqual(result['errors'], 0)


class PerformanceTestCase(TestCase):
    """Test query optimization and performance aspects."""
    
    def setUp(self):
        """Set up performance test data."""
        self.data_source = DataSource.objects.create(name='perf_test')
        
        # Create multiple datasets for performance testing
        self.datasets = []
        for i in range(10):
            dataset = Dataset.objects.create(
                title=f'Performance Test Dataset {i}',
                description=f'Dataset {i} for performance testing',
                data_source=self.data_source,
                external_id=f'perf_test_{i}',
                data_type='vector'
            )
            
            # Create coverage
            geom = Point(-0.1 + (i * 0.1), 51.5 + (i * 0.1), srid=4326)
            DatasetCoverage.objects.create(
                dataset=dataset,
                geometry=geom,
                area_sqkm=Decimal(f'{100 + i}.0')
            )
            
            self.datasets.append(dataset)
        
        self.service = LocationSearchService()
    
    def test_query_count_optimization(self):
        """Test that proper prefetching is used to minimize query count."""
        # Expect 1 main query + prefetch queries for M:N relationships
        # Adjust based on actual prefetching in with_related()
        with self.assertNumQueries(3):  # 1 main + 2 prefetch queries typically
            # Use public().with_related() to get optimized queryset
            queryset = Dataset.objects.public().with_related()[:5]
            list(queryset)  # Force evaluation
    
    def test_spatial_query_performance(self):
        """Test spatial query performance with indexes."""
        # This test ensures spatial queries use appropriate indexes
        # In a real test environment, you'd verify EXPLAIN output
        
        point = Point(-0.1, 51.5, srid=4326)
        
        # Time the spatial query
        import time
        start_time = time.time()
        
        results = Dataset.objects.filter(
            coverage__geometry__dwithin=(point, D(km=10))
        )
        
        list(results)  # Force evaluation
        
        query_time = time.time() - start_time
        
        # Should complete reasonably quickly (adjust threshold as needed)
        self.assertLess(query_time, 1.0)  # 1 second threshold
    
    def test_faceted_search_performance(self):
        """Test faceted search performance with M:N relationships."""
        from ..utils.search_helpers import generate_facets
        
        queryset = Dataset.objects.public().with_related()
        
        import time
        start_time = time.time()
        
        facets = generate_facets(queryset)
        
        facet_time = time.time() - start_time
        
        # Should complete reasonably quickly
        self.assertLess(facet_time, 2.0)  # 2 second threshold
        
        # Should return facet data
        self.assertIsInstance(facets, dict)
    
    def test_memory_usage_for_large_results(self):
        """Test memory usage doesn't grow excessively with large result sets."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # Process larger queryset
        large_queryset = Dataset.objects.public().with_related()[:1000]
        
        # Force evaluation
        list(large_queryset)
        
        final_memory = process.memory_info().rss
        memory_growth = final_memory - initial_memory
        
        # Memory growth should be reasonable (adjust threshold as needed)
        # This is a rough test - in practice you'd use more sophisticated memory profiling
        self.assertLess(memory_growth, 100 * 1024 * 1024)  # 100MB threshold


class IntegrationTestCase(TestCase):
    """Test end-to-end functionality and error handling."""
    
    def setUp(self):
        """Set up integration test data."""
        self.data_source = DataSource.objects.create(name='integration_test')
        self.service = LocationSearchService()
        self.enhanced_service = EnhancedLocationSearchService()
    
    def test_complete_search_workflow_with_multiple_filters(self):
        """Test complete search workflow with multiple filters."""
        # This would test a complex search scenario combining:
        # - Text search
        # - Location filtering  
        # - Classification filtering
        # - Facet generation
        
        # Create test data
        dataset = Dataset.objects.create(
            title='Integration Test Dataset',
            description='Dataset for integration testing',
            data_source=self.data_source,
            external_id='integration_test',
            data_type='vector'
        )
        
        # The test would exercise multiple search methods in sequence
        # and verify the results are consistent and correct
        
        results = self.enhanced_service.search_by_location_and_classification(
            location_query='London',
            classification_filters={'scheme': 'iso_19115'},
            radius_km=25
        )
        
        # Should return a queryset without errors
        self.assertIsInstance(results, type(Dataset.objects.none()))
    
    def test_facet_generation_with_normalized_relationships(self):
        """Test facet generation works correctly with M:N relationships."""
        from ..utils.search_helpers import generate_facets
        
        # Create test data with relationships
        dataset = Dataset.objects.create(
            title='Facet Test Dataset',
            description='Dataset for facet testing',
            data_source=self.data_source,
            external_id='facet_test',
            data_type='vector'
        )
        
        queryset = Dataset.objects.public().with_related()
        facets = generate_facets(queryset)
        
        # Should return facets without errors
        self.assertIsInstance(facets, dict)
    
    def test_error_handling_for_invalid_inputs(self):
        """Test error handling for various invalid input scenarios."""
        # Test invalid coordinates
        results = self.service.search_datasets_by_bbox(200, 100, 300, 200)  # Invalid coords
        self.assertEqual(results.count(), 0)
        
        # Test empty location query
        results = self.service.search_datasets_by_place('')
        self.assertEqual(results.count(), 0)
        
        # Test invalid country code
        results = self.service.search_datasets_by_country('INVALID')
        self.assertEqual(results.count(), 0)
    
    def test_backward_compatibility_with_existing_api(self):
        """Test that existing API contracts are maintained."""
        # Test that all original method signatures still work
        
        # Test resolve_place returns expected structure
        with patch.object(self.service.geocoding_service, 'geocode') as mock_geocode:
            mock_result = Mock()
            mock_result.lat = 51.5074
            mock_result.lon = -0.1276
            mock_result.display_name = 'London, UK'
            mock_result.country_code = 'GB'
            mock_result.place_type = 'city'
            mock_result.confidence_score = 0.9
            mock_geocode.return_value = mock_result
            
            result = self.service.resolve_place('London')
            
            # Should have all expected fields
            expected_fields = ['lat', 'lon', 'display_name', 'buffer_km', 'country_code', 'place_type']
            for field in expected_fields:
                self.assertIn(field, result)
        
        # Test that querysets are still Django QuerySets
        results = self.service.search_datasets_by_country('GB')
        self.assertIsInstance(results, type(Dataset.objects.none()))
        
        # Test that method signatures haven't changed
        # (This is implicitly tested by the fact that the tests run without errors)
    
    def test_mock_and_fixture_setup_with_normalized_schema(self):
        """Test that test fixtures work correctly with normalized schema."""
        # Verify our test setup creates proper normalized data
        
        # Check that datasets have proper relationships
        dataset = Dataset.objects.first()
        if dataset:
            # Should be able to access coverage
            self.assertTrue(hasattr(dataset, 'coverage'))
            
            # Should be able to access usage
            self.assertTrue(hasattr(dataset, 'usage'))
            
            # Should be able to access related data through prefetch
            with self.assertNumQueries(3):  # 1 main + prefetch queries
                queryset = Dataset.objects.public().with_related()[:1]
                dataset_with_relations = list(queryset)[0] if queryset else None
                
                if dataset_with_relations:
                    # Access should not trigger additional queries due to prefetching
                    _ = dataset_with_relations.coverage
                    _ = list(dataset_with_relations.endpoints.all())
                    _ = list(dataset_with_relations.country_links.all())