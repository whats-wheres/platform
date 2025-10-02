"""
Comprehensive tests for normalized dataset models.

Tests all aspects of the new normalized Dataset model structure
including relationships, managers, querysets, and backward compatibility.
"""

from django.test import TestCase, TransactionTestCase
from django.db import IntegrityError, transaction
from django.contrib.gis.geos import Point, Polygon
from django.utils import timezone
from datetime import timedelta
import json

from core.models import DataSource
from datasets.models import (
    # Normalized schema models
    Dataset, Country, DatasetCoverage, DatasetEndpoint,
    DatasetCountry, Classification, DatasetClassification,
    DatasetUsage, DatasetMetadata, ProcessingLog,
    
    # Legacy and related models
    GlobalGazetteer, DatasetAsset, DatasetCollection, DatasetViewHistory
)
from datasets.tests.factories import (
    DatasetFactory, CountryFactory, DatasetCoverageFactory,
    DatasetEndpointFactory, DatasetUsageFactory, DatasetMetadataFactory,
    ClassificationFactory, DatasetClassificationFactory, DatasetCountryFactory,
    DataSourceFactory, GlobalGazetteerFactory, ProcessingLogFactory,
    DatasetWithRelatedFactory, create_test_dataset_with_coverage
)


class DatasetModelTest(TestCase):
    """Test the core Dataset model functionality."""
    
    def setUp(self):
        self.data_source = DataSourceFactory()
    
    def test_dataset_creation(self):
        """Test basic dataset creation and string representation."""
        dataset = DatasetFactory(title='Test Dataset')
        
        self.assertEqual(str(dataset), 'Test Dataset')
        self.assertIsInstance(dataset.id, type(dataset.id))  # UUID field
        self.assertTrue(dataset.is_active)
        self.assertTrue(dataset.is_public)
    
    def test_dataset_unique_constraint(self):
        """Test that datasets must be unique per data source and external_id."""
        dataset1 = DatasetFactory(
            data_source=self.data_source,
            external_id='test-123'
        )
        
        with self.assertRaises(IntegrityError):
            DatasetFactory(
                data_source=self.data_source,
                external_id='test-123'
            )
    
    def test_temporal_range_constraint(self):
        """Test that temporal_end must be >= temporal_start."""
        # Valid range
        start = timezone.now()
        end = start + timedelta(days=1)
        dataset = DatasetFactory(temporal_start=start, temporal_end=end)
        self.assertIsNotNone(dataset.id)
        
        # Invalid range should raise IntegrityError
        with self.assertRaises(IntegrityError):
            DatasetFactory(
                temporal_start=timezone.now(),
                temporal_end=timezone.now() - timedelta(days=1)
            )
    
    def test_quality_score_bounds(self):
        """Test that quality scores are properly bounded between 0 and 1."""
        dataset = DatasetFactory(
            quality_completeness=0.8,
            quality_accuracy=0.9,
            quality_currentness=0.7
        )
        
        self.assertGreaterEqual(dataset.quality_completeness, 0.0)
        self.assertLessEqual(dataset.quality_completeness, 1.0)
    
    def test_globalgazetteer_foreign_keys(self):
        """Test optional GlobalGazetteer foreign key relationships."""
        location = GlobalGazetteerFactory(name='London')
        city = GlobalGazetteerFactory(name='Manchester')
        
        dataset = DatasetFactory(
            primary_location=location,
            nearest_city=city
        )
        
        self.assertEqual(dataset.primary_location.name, 'London')
        self.assertEqual(dataset.nearest_city.name, 'Manchester')
        
        # Test SET_NULL on delete
        location.delete()
        dataset.refresh_from_db()
        self.assertIsNone(dataset.primary_location)
        self.assertEqual(dataset.nearest_city.name, 'Manchester')


class DatasetManagerTest(TestCase):
    """Test the custom Dataset manager and queryset methods."""
    
    def setUp(self):
        self.active_dataset = DatasetFactory(is_active=True, is_public=True)
        self.inactive_dataset = DatasetFactory(is_active=False, is_public=True)
        self.private_dataset = DatasetFactory(is_active=True, is_public=False)
    
    def test_active_filter(self):
        """Test the active() queryset method."""
        active_datasets = Dataset.objects.active()
        
        self.assertIn(self.active_dataset, active_datasets)
        self.assertNotIn(self.inactive_dataset, active_datasets)
        self.assertIn(self.private_dataset, active_datasets)  # Active but private
    
    def test_public_filter(self):
        """Test the public() queryset method."""
        public_datasets = Dataset.objects.public()
        
        self.assertIn(self.active_dataset, public_datasets)
        self.assertIn(self.inactive_dataset, public_datasets)  # Inactive but public
        self.assertNotIn(self.private_dataset, public_datasets)
    
    def test_data_type_filter(self):
        """Test the by_data_type() queryset method."""
        vector_dataset = DatasetFactory(data_type='vector')
        raster_dataset = DatasetFactory(data_type='raster')
        
        vector_datasets = Dataset.objects.by_data_type('vector')
        
        self.assertIn(vector_dataset, vector_datasets)
        self.assertNotIn(raster_dataset, vector_datasets)
    
    def test_licensing_filter(self):
        """Test the by_licensing() queryset method."""
        open_dataset = DatasetFactory(licensing='open')
        commercial_dataset = DatasetFactory(licensing='commercial')
        
        open_datasets = Dataset.objects.by_licensing('open')
        
        self.assertIn(open_dataset, open_datasets)
        self.assertNotIn(commercial_dataset, open_datasets)
    
    def test_increment_view_count(self):
        """Test atomic view count increment."""
        dataset = DatasetFactory()
        initial_count = 0
        
        # Test increment when usage doesn't exist
        new_count = Dataset.objects.increment_view_count(dataset.id)
        self.assertEqual(new_count, 1)
        
        # Verify usage record was created
        usage = DatasetUsage.objects.get(dataset=dataset)
        self.assertEqual(usage.view_count, 1)
        self.assertIsNotNone(usage.last_accessed)
    
    def test_increment_download_count(self):
        """Test atomic download count increment."""
        dataset = DatasetFactory()
        
        new_count = Dataset.objects.increment_download_count(dataset.id)
        self.assertEqual(new_count, 1)
        
        usage = DatasetUsage.objects.get(dataset=dataset)
        self.assertEqual(usage.download_count, 1)


class DatasetQuerySetTest(TestCase):
    """Test the custom DatasetQuerySet methods."""
    
    def setUp(self):
        self.dataset = DatasetWithRelatedFactory()
    
    def test_with_related_prefetch(self):
        """Test that with_related() properly prefetches related data."""
        # Get dataset with related data prefetched
        dataset = Dataset.objects.with_related().get(id=self.dataset.id)
        
        # These should not trigger additional queries due to prefetch
        with self.assertNumQueries(0):
            _ = dataset.coverage
            _ = dataset.usage
            _ = dataset.metadata
            _ = dataset.data_source
            _ = list(dataset.endpoints.all())
    
    def test_within_bbox_filter(self):
        """Test spatial bounding box filtering."""
        # Create dataset with specific coverage
        dataset = create_test_dataset_with_coverage()
        
        # Test bbox that intersects
        datasets = Dataset.objects.within_bbox(-2, 50, 1, 53)
        self.assertIn(dataset, datasets)
        
        # Test bbox that doesn't intersect
        datasets = Dataset.objects.within_bbox(10, 20, 20, 30)
        self.assertNotIn(dataset, datasets)
    
    def test_within_temporal_range_filter(self):
        """Test temporal range filtering."""
        now = timezone.now()
        
        # Dataset with specific temporal range
        dataset = DatasetFactory(
            temporal_start=now - timedelta(days=10),
            temporal_end=now + timedelta(days=10)
        )
        
        # Test range that overlaps
        datasets = Dataset.objects.within_temporal_range(
            start=now - timedelta(days=5),
            end=now + timedelta(days=5)
        )
        self.assertIn(dataset, datasets)
        
        # Test range that doesn't overlap
        datasets = Dataset.objects.within_temporal_range(
            start=now + timedelta(days=20),
            end=now + timedelta(days=30)
        )
        self.assertNotIn(dataset, datasets)


class DatasetBackwardCompatibilityTest(TestCase):
    """Test backward compatibility properties and methods."""
    
    def test_geometry_property(self):
        """Test that geometry property returns coverage geometry."""
        dataset = DatasetFactory()
        coverage = DatasetCoverageFactory(
            dataset=dataset,
            geometry=Polygon.from_bbox((-1, 50, 1, 52))
        )
        
        # Refresh to ensure relationship is loaded
        dataset.refresh_from_db()
        
        # Test geometry property
        geometry = dataset.geometry
        self.assertEqual(geometry, coverage.geometry)
    
    def test_bbox_property(self):
        """Test that bbox property returns [west, south, east, north] format."""
        dataset = DatasetFactory()
        bbox_geom = Polygon.from_bbox((-2, 50, 2, 54))
        DatasetCoverageFactory(
            dataset=dataset,
            bbox=bbox_geom
        )
        
        dataset.refresh_from_db()
        bbox = dataset.bbox
        
        self.assertIsInstance(bbox, list)
        self.assertEqual(len(bbox), 4)
        # Check approximate values (allowing for floating point precision)
        self.assertAlmostEqual(bbox[0], -2, places=1)  # west
        self.assertAlmostEqual(bbox[1], 50, places=1)  # south
        self.assertAlmostEqual(bbox[2], 2, places=1)   # east
        self.assertAlmostEqual(bbox[3], 54, places=1)  # north
    
    def test_geojson_footprint_property(self):
        """Test GeoJSON footprint generation."""
        dataset = DatasetFactory(title='Test Dataset')
        DatasetCoverageFactory(
            dataset=dataset,
            geometry=Polygon.from_bbox((-1, 50, 1, 52))
        )
        
        dataset.refresh_from_db()
        geojson = dataset.geojson_footprint
        
        self.assertIsInstance(geojson, dict)
        self.assertEqual(geojson['type'], 'Feature')
        self.assertEqual(geojson['properties']['title'], 'Test Dataset')
        self.assertIn('geometry', geojson)
    
    def test_increment_view_count_method(self):
        """Test dataset instance method for incrementing view count."""
        dataset = DatasetFactory()
        
        # Test instance method
        count = dataset.increment_view_count()
        self.assertEqual(count, 1)
        
        # Verify usage was updated
        usage = DatasetUsage.objects.get(dataset=dataset)
        self.assertEqual(usage.view_count, 1)
    
    def test_increment_download_count_method(self):
        """Test dataset instance method for incrementing download count."""
        dataset = DatasetFactory()
        
        count = dataset.increment_download_count()
        self.assertEqual(count, 1)
        
        usage = DatasetUsage.objects.get(dataset=dataset)
        self.assertEqual(usage.download_count, 1)


class RelatedModelsTest(TestCase):
    """Test the normalized related models."""
    
    def test_dataset_coverage_creation(self):
        """Test DatasetCoverage model."""
        dataset = DatasetFactory()
        geometry = Polygon.from_bbox((-1, 50, 1, 52))
        
        coverage = DatasetCoverageFactory(
            dataset=dataset,
            geometry=geometry,
            area_sqkm=1000.0
        )
        
        self.assertEqual(coverage.dataset, dataset)
        self.assertEqual(coverage.geometry, geometry)
        self.assertEqual(coverage.area_sqkm, 1000.0)
        self.assertEqual(str(coverage), f"Coverage for {dataset.title}")
    
    def test_dataset_endpoint_creation(self):
        """Test DatasetEndpoint model."""
        dataset = DatasetFactory()
        endpoint = DatasetEndpointFactory(
            dataset=dataset,
            method='wms',
            url='https://example.com/wms',
            is_primary=True
        )
        
        self.assertEqual(endpoint.dataset, dataset)
        self.assertEqual(endpoint.method, 'wms')
        self.assertTrue(endpoint.is_primary)
    
    def test_dataset_usage_creation(self):
        """Test DatasetUsage model."""
        dataset = DatasetFactory()
        usage = DatasetUsageFactory(
            dataset=dataset,
            view_count=100,
            download_count=10
        )
        
        self.assertEqual(usage.dataset, dataset)
        self.assertEqual(usage.view_count, 100)
        self.assertEqual(usage.download_count, 10)
        self.assertEqual(str(usage), f"Usage stats for {dataset.title}")
    
    def test_dataset_metadata_creation(self):
        """Test DatasetMetadata model."""
        dataset = DatasetFactory()
        metadata = DatasetMetadataFactory(
            dataset=dataset,
            processing_level='L2',
            platform='satellite'
        )
        
        self.assertEqual(metadata.dataset, dataset)
        self.assertEqual(metadata.processing_level, 'L2')
        self.assertEqual(metadata.platform, 'satellite')
        self.assertEqual(str(metadata), f"Metadata for {dataset.title}")
    
    def test_classification_hierarchy(self):
        """Test Classification hierarchical relationships."""
        parent = ClassificationFactory(
            scheme='iso19115',
            code='parent',
            label='Parent Classification'
        )
        
        child = ClassificationFactory(
            scheme='iso19115',
            code='child',
            label='Child Classification',
            parent=parent
        )
        
        self.assertEqual(child.parent, parent)
        self.assertIn(child, parent.children.all())
    
    def test_dataset_classification_relationship(self):
        """Test DatasetClassification many-to-many relationship."""
        dataset = DatasetFactory()
        classification = ClassificationFactory()
        
        dataset_classification = DatasetClassificationFactory(
            dataset=dataset,
            classification=classification,
            confidence=0.8,
            is_primary=True
        )
        
        self.assertEqual(dataset_classification.dataset, dataset)
        self.assertEqual(dataset_classification.classification, classification)
        self.assertEqual(dataset_classification.confidence, 0.8)
        self.assertTrue(dataset_classification.is_primary)
    
    def test_dataset_country_relationship(self):
        """Test DatasetCountry many-to-many relationship."""
        dataset = DatasetFactory()
        country = CountryFactory(name='Test Country')
        
        dataset_country = DatasetCountryFactory(
            dataset=dataset,
            country=country,
            coverage_percent=75.5
        )
        
        self.assertEqual(dataset_country.dataset, dataset)
        self.assertEqual(dataset_country.country, country)
        self.assertEqual(dataset_country.coverage_percent, 75.5)
        self.assertIn('Test Country', str(dataset_country))


class CountryModelTest(TestCase):
    """Test the Country reference model."""
    
    def test_country_creation(self):
        """Test Country model creation and constraints."""
        country = CountryFactory(
            code='GBR',
            alpha2='GB',
            name='United Kingdom',
            continent='EU'
        )
        
        self.assertEqual(str(country), 'United Kingdom (GBR)')
        self.assertEqual(country.code, 'GBR')
        self.assertEqual(country.alpha2, 'GB')
    
    def test_country_unique_constraints(self):
        """Test Country unique constraints."""
        CountryFactory(code='GBR', alpha2='GB')
        
        # Duplicate code should fail
        with self.assertRaises(IntegrityError):
            CountryFactory(code='GBR', alpha2='UK')
        
        # Duplicate alpha2 should fail
        with self.assertRaises(IntegrityError):
            CountryFactory(code='UKG', alpha2='GB')


class ProcessingLogTest(TestCase):
    """Test the ProcessingLog model."""
    
    def test_processing_log_creation(self):
        """Test ProcessingLog creation and string representation."""
        dataset = DatasetFactory()
        log = ProcessingLogFactory(
            operation='test_operation',
            dataset=dataset,
            message='Test processing completed successfully'
        )
        
        self.assertEqual(log.operation, 'test_operation')
        self.assertEqual(log.dataset, dataset)
        self.assertIn('test_operation', str(log))
    
    def test_processing_log_without_dataset(self):
        """Test ProcessingLog creation without associated dataset."""
        log = ProcessingLogFactory(
            operation='system_maintenance',
            dataset=None,
            message='System maintenance completed'
        )
        
        self.assertIsNone(log.dataset)
        self.assertEqual(log.operation, 'system_maintenance')


class ModelIntegrationTest(TransactionTestCase):
    """Integration tests for model relationships and constraints."""
    
    def test_cascade_deletion(self):
        """Test cascade deletion behavior."""
        dataset = DatasetFactory()
        coverage = DatasetCoverageFactory(dataset=dataset)
        endpoint = DatasetEndpointFactory(dataset=dataset)
        
        # Delete dataset should cascade to related objects
        dataset_id = dataset.id
        dataset.delete()
        
        with self.assertRaises(DatasetCoverage.DoesNotExist):
            DatasetCoverage.objects.get(dataset_id=dataset_id)
        
        with self.assertRaises(DatasetEndpoint.DoesNotExist):
            DatasetEndpoint.objects.get(dataset=dataset_id)
    
    def test_foreign_key_set_null(self):
        """Test SET_NULL behavior for optional foreign keys."""
        gazetteer_entry = GlobalGazetteerFactory()
        dataset = DatasetFactory(primary_location=gazetteer_entry)
        
        # Delete gazetteer entry
        gazetteer_entry.delete()
        
        # Dataset should still exist with null primary_location
        dataset.refresh_from_db()
        self.assertIsNone(dataset.primary_location)
    
    @transaction.atomic
    def test_concurrent_view_count_updates(self):
        """Test that view count updates are atomic and don't cause race conditions."""
        dataset = DatasetFactory()
        
        # Simulate concurrent updates
        count1 = Dataset.objects.increment_view_count(dataset.id)
        count2 = Dataset.objects.increment_view_count(dataset.id)
        count3 = Dataset.objects.increment_view_count(dataset.id)
        
        self.assertEqual(count1, 1)
        self.assertEqual(count2, 2)
        self.assertEqual(count3, 3)
        
        # Verify final count
        usage = DatasetUsage.objects.get(dataset=dataset)
        self.assertEqual(usage.view_count, 3)

    def test_concurrent_usage_creation_race_condition(self):
        """Test that concurrent DatasetUsage creation is handled properly with retry logic."""
        import threading
        import time
        from django.db import IntegrityError
        
        dataset = DatasetFactory()
        results = []
        errors = []
        
        def increment_view_count():
            try:
                count = Dataset.objects.increment_view_count(dataset.id)
                results.append(count)
            except Exception as e:
                errors.append(e)
        
        def increment_download_count():
            try:
                count = Dataset.objects.increment_download_count(dataset.id)
                results.append(count)
            except Exception as e:
                errors.append(e)
        
        # Start multiple threads simultaneously to create race condition
        threads = []
        for i in range(5):
            t1 = threading.Thread(target=increment_view_count)
            t2 = threading.Thread(target=increment_download_count)
            threads.extend([t1, t2])
        
        # Start all threads at nearly the same time
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Should have no errors due to retry logic
        self.assertEqual(len(errors), 0, f"Unexpected errors: {errors}")
        
        # Should have results from all threads
        self.assertEqual(len(results), 10)  # 5 view + 5 download increments
        
        # Verify final counts
        usage = DatasetUsage.objects.get(dataset=dataset)
        self.assertEqual(usage.view_count, 5)
        self.assertEqual(usage.download_count, 5)
    
    def test_get_or_create_race_condition_simulation(self):
        """Test handling of IntegrityError during get_or_create operations."""
        from unittest.mock import patch, MagicMock
        from django.db import IntegrityError
        
        dataset = DatasetFactory()
        
        # Mock get_or_create to raise IntegrityError on first call, succeed on second
        original_get_or_create = DatasetUsage.objects.get_or_create
        call_count = 0
        
        def mock_get_or_create(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # First call simulates race condition
                raise IntegrityError("duplicate key value violates unique constraint")
            else:
                # Second call succeeds by fetching existing record
                usage, created = DatasetUsage.objects.get(dataset_id=kwargs['dataset_id']), False
                return usage, created
        
        # Create the usage record first so the retry can find it
        DatasetUsage.objects.create(dataset=dataset, view_count=0, download_count=0)
        
        with patch.object(DatasetUsage.objects, 'get_or_create', side_effect=mock_get_or_create):
            # This should succeed despite the IntegrityError on first attempt
            count = Dataset.objects.increment_view_count(dataset.id)
            self.assertEqual(count, 1)
            
        # Verify the retry mechanism was triggered
        self.assertEqual(call_count, 2)
    
    def test_complete_dataset_workflow(self):
        """Test a complete dataset creation workflow with all relationships."""
        # Create supporting data
        country = CountryFactory(name='Test Country')
        classification = ClassificationFactory(scheme='iso19115', label='Test Theme')
        gazetteer_location = GlobalGazetteerFactory(name='Test Location')
        
        # Create dataset with all relationships
        dataset = DatasetFactory(
            title='Complete Test Dataset',
            primary_location=gazetteer_location
        )
        
        # Add spatial coverage
        coverage = DatasetCoverageFactory(dataset=dataset)
        
        # Add endpoints
        primary_endpoint = DatasetEndpointFactory(dataset=dataset, is_primary=True)
        secondary_endpoint = DatasetEndpointFactory(dataset=dataset, is_primary=False)
        
        # Add usage stats
        usage = DatasetUsageFactory(dataset=dataset)
        
        # Add metadata
        metadata = DatasetMetadataFactory(dataset=dataset)
        
        # Add country coverage
        country_coverage = DatasetCountryFactory(
            dataset=dataset,
            country=country,
            coverage_percent=85.0
        )
        
        # Add classification
        dataset_classification = DatasetClassificationFactory(
            dataset=dataset,
            classification=classification,
            is_primary=True
        )
        
        # Verify all relationships work
        dataset_with_related = Dataset.objects.with_related().get(id=dataset.id)
        
        self.assertEqual(dataset_with_related.title, 'Complete Test Dataset')
        self.assertEqual(dataset_with_related.primary_location.name, 'Test Location')
        self.assertIsNotNone(dataset_with_related.coverage)
        self.assertEqual(dataset_with_related.endpoints.count(), 2)
        self.assertIsNotNone(dataset_with_related.usage)
        self.assertIsNotNone(dataset_with_related.metadata)
        
        # Test that we can navigate relationships without additional queries
        with self.assertNumQueries(0):
            self.assertEqual(dataset_with_related.coverage.area_sqkm, coverage.area_sqkm)
            self.assertEqual(dataset_with_related.usage.view_count, usage.view_count)
            self.assertEqual(dataset_with_related.metadata.platform, metadata.platform)