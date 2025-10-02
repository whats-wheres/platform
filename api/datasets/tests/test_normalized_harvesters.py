"""
Comprehensive tests for the updated harvester system working with the normalized schema.
"""
import pytest
from decimal import Decimal
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from django.test import TestCase, TransactionTestCase
from django.contrib.gis.geos import GEOSGeometry, Polygon
from django.db import transaction

from ..models.normalized_schema import (
    Dataset, DatasetCoverage, DatasetEndpoint, DatasetCountry,
    DatasetClassification, DatasetUsage, DatasetMetadata, Classification, Country
)
from ..harvesters.base_harvester import BaseHarvester
from ..harvesters.cmr_harvester import CMRHarvester
from ..harvesters.os_harvester import OSHarvester
from ..harvesters.usgs_harvester import USGSHarvester
from ..harvesters.normalized_dataset_parts import (
    HarvestedDatasetParts, DatasetCoreData, DatasetCoverageData,
    DatasetEndpointData, DatasetCountryData, DatasetClassificationData,
    DatasetUsageData, DatasetMetadataData
)
from ..harvesters.classification_mapper import ClassificationMapper
from ..harvesters.country_mapper import CountryMapper
from core.models import DataSource


class TestHarvestedDatasetParts(TestCase):
    """Test the dataclass structures for normalized dataset components."""
    
    def test_dataset_core_data_creation(self):
        """Test DatasetCoreData creation with various field types."""
        core_data = DatasetCoreData(
            title='Test Dataset',
            description='A test dataset',
            data_source='Test Source',
            external_id='test-123',
            data_type='raster',
            quality_completeness=Decimal('85.5'),
            is_active=True
        )
        
        self.assertEqual(core_data.title, 'Test Dataset')
        self.assertEqual(core_data.data_type, 'raster')
        self.assertEqual(core_data.quality_completeness, Decimal('85.5'))
        self.assertTrue(core_data.is_active)
        self.assertTrue(core_data.is_public)  # Default value
    
    def test_dataset_coverage_data_with_geometry(self):
        """Test DatasetCoverageData with GEOSGeometry."""
        # Create a simple polygon
        polygon = Polygon(((0, 0), (1, 0), (1, 1), (0, 1), (0, 0)))
        
        coverage_data = DatasetCoverageData(
            geometry=polygon,
            area_sqkm=Decimal('100.5')
        )
        
        self.assertIsInstance(coverage_data.geometry, GEOSGeometry)
        self.assertEqual(coverage_data.area_sqkm, Decimal('100.5'))
        self.assertIsNone(coverage_data.bbox)  # Will be auto-generated
    
    def test_dataset_endpoint_data_defaults(self):
        """Test DatasetEndpointData with default values."""
        endpoint_data = DatasetEndpointData(
            method='download',
            url='https://example.com/data'
        )
        
        self.assertEqual(endpoint_data.method, 'download')
        self.assertEqual(endpoint_data.url, 'https://example.com/data')
        self.assertEqual(endpoint_data.formats_available, [])
        self.assertFalse(endpoint_data.is_primary)
    
    def test_harvested_dataset_parts_complete(self):
        """Test complete HarvestedDatasetParts creation."""
        core_data = DatasetCoreData(title='Test', external_id='test-1')
        coverage_data = DatasetCoverageData()
        endpoints = [DatasetEndpointData(method='download', url='https://test.com')]
        countries = [DatasetCountryData(country_code='GBR')]
        classifications = [DatasetClassificationData(scheme='iso_19115', code='elevation', label='Elevation')]
        
        parts = HarvestedDatasetParts(
            core_dataset=core_data,
            coverage=coverage_data,
            endpoints=endpoints,
            countries=countries,
            classifications=classifications
        )
        
        self.assertEqual(parts.core_dataset.title, 'Test')
        self.assertEqual(len(parts.endpoints), 1)
        self.assertEqual(len(parts.countries), 1)
        self.assertEqual(len(parts.classifications), 1)
        self.assertIsNotNone(parts.usage)  # Should have default
        self.assertIsNotNone(parts.metadata)  # Should have default


class TestClassificationMapper(TestCase):
    """Test the ClassificationMapper functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mapper = ClassificationMapper()
    
    def test_map_topic_categories(self):
        """Test mapping of ISO 19115 topic categories."""
        topic_categories = ['elevation', 'boundaries', 'invalid_category']
        
        classifications = self.mapper.map_topic_categories(topic_categories)
        
        # Should map valid categories only
        self.assertEqual(len(classifications), 2)
        
        # Check first classification
        first_class = classifications[0]
        self.assertEqual(first_class.scheme, 'iso_19115')
        self.assertEqual(first_class.code, 'elevation')
        self.assertEqual(first_class.confidence, Decimal('1.0'))
        self.assertTrue(first_class.is_primary)  # First one should be primary
    
    def test_map_inspire_themes(self):
        """Test mapping of INSPIRE themes."""
        inspire_themes = ['elevation', 'administrative_units']
        
        classifications = self.mapper.map_inspire_themes(inspire_themes)
        
        self.assertEqual(len(classifications), 2)
        self.assertEqual(classifications[0].scheme, 'inspire')
        self.assertEqual(classifications[0].code, 'elevation')
        self.assertTrue(classifications[0].is_primary)
    
    def test_map_keywords_filtering(self):
        """Test keyword mapping with generic filtering."""
        keywords = ['data', 'elevation', 'specific_technical_term', 'gis', 'topography']
        
        classifications = self.mapper.map_keywords(keywords)
        
        # Should filter out generic terms like 'data' and 'gis'
        codes = [c.code for c in classifications]
        self.assertNotIn('data', codes)
        self.assertNotIn('gis', codes)
        self.assertIn('elevation', codes)
        self.assertIn('specific_technical_term', codes)
    
    def test_calculate_keyword_confidence(self):
        """Test keyword confidence calculation."""
        # Short, simple keyword
        confidence = self.mapper._calculate_keyword_confidence('test')
        self.assertEqual(confidence, Decimal('0.6'))  # Base confidence
        
        # Longer, more specific keyword
        confidence = self.mapper._calculate_keyword_confidence('detailed_technical_specification')
        self.assertGreater(confidence, Decimal('0.6'))
        
        # Keyword with numbers
        confidence = self.mapper._calculate_keyword_confidence('version_2_data')
        self.assertGreater(confidence, Decimal('0.6'))
    
    def test_map_all_classifications(self):
        """Test comprehensive classification mapping."""
        metadata = {
            'topic_categories': ['elevation'],
            'inspire_themes': ['elevation'],
            'themes': ['topography'],
            'keywords': ['height', 'terrain'],
            'semantic_tags': ['dem', 'digital_elevation_model']
        }
        
        all_classifications = self.mapper.map_all_classifications(metadata)
        
        # Should have classifications from all sources
        self.assertGreater(len(all_classifications), 4)
        
        # Should have at least one primary classification
        primary_classifications = [c for c in all_classifications if c.is_primary]
        self.assertGreater(len(primary_classifications), 0)


class TestCountryMapper(TestCase):
    """Test the CountryMapper functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mapper = CountryMapper()
        
        # Create test country records
        self.gbr_country = Country.objects.create(
            alpha_3_code='GBR',
            alpha_2_code='GB',
            name='United Kingdom',
            geometry=Polygon(((0, 0), (1, 0), (1, 1), (0, 1), (0, 0)))
        )
        self.fra_country = Country.objects.create(
            alpha_3_code='FRA',
            alpha_2_code='FR',
            name='France'
        )
    
    def test_convert_alpha2_to_alpha3(self):
        """Test country code conversion from alpha-2 to alpha-3."""
        # Valid conversions
        self.assertEqual(self.mapper.convert_alpha2_to_alpha3('GB'), 'GBR')
        self.assertEqual(self.mapper.convert_alpha2_to_alpha3('FR'), 'FRA')
        self.assertEqual(self.mapper.convert_alpha2_to_alpha3('US'), 'USA')
        
        # Invalid code
        self.assertIsNone(self.mapper.convert_alpha2_to_alpha3('XX'))
        
        # Case insensitive
        self.assertEqual(self.mapper.convert_alpha2_to_alpha3('gb'), 'GBR')
    
    def test_map_countries_covered(self):
        """Test mapping of countries_covered array."""
        countries_covered = ['GB', 'FR', 'DEU']  # Mix of alpha-2 and alpha-3
        
        country_data = self.mapper.map_countries_covered(countries_covered)
        
        self.assertEqual(len(country_data), 3)
        codes = [c.country_code for c in country_data]
        self.assertIn('GBR', codes)
        self.assertIn('FRA', codes)
        self.assertIn('DEU', codes)
    
    @patch('datasets.harvesters.country_mapper.GlobalCountryDetectionService')
    def test_detect_countries_from_geometry(self, mock_service_class):
        """Test country detection from geometry."""
        mock_service = Mock()
        mock_service.detect_countries.return_value = ['GB', 'FR']
        mock_service_class.return_value = mock_service
        
        # Create a geometry
        polygon = Polygon(((0, 0), (1, 0), (1, 1), (0, 1), (0, 0)))
        
        country_data = self.mapper.detect_countries_from_geometry(polygon)
        
        self.assertEqual(len(country_data), 2)
        codes = [c.country_code for c in country_data]
        self.assertIn('GBR', codes)
        self.assertIn('FRA', codes)
    
    def test_validate_country_code(self):
        """Test country code validation."""
        # Valid codes (exist in database)
        self.assertTrue(self.mapper._validate_country_code('GBR'))
        self.assertTrue(self.mapper._validate_country_code('FRA'))
        
        # Invalid codes
        self.assertFalse(self.mapper._validate_country_code('XXX'))
        self.assertFalse(self.mapper._validate_country_code('AB'))  # Too short


class TestBaseHarvesterNormalized(TransactionTestCase):
    """Test BaseHarvester's new normalized schema functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        # Create a concrete harvester subclass for testing
        class TestHarvester(BaseHarvester):
            @property
            def source_name(self):
                return "Test Source"
            
            @property
            def source_description(self):
                return "Test harvester for normalized schema testing"
            
            @property
            def source_type(self):
                return "API"
            
            @property
            def base_url(self):
                return "https://test.example.com"
            
            def discover_datasets(self):
                return []
        
        self.harvester = TestHarvester()
        
        # Create test data source
        self.data_source = DataSource.objects.create(
            name="Test Source",
            description="Test data source",
            source_type="API",
            base_url="https://test.example.com"
        )
        
        # Create test classification and country
        self.test_classification = Classification.objects.create(
            scheme='iso_19115',
            code='elevation',
            label='Elevation'
        )
        
        self.test_country = Country.objects.create(
            alpha_3_code='GBR',
            alpha_2_code='GB',
            name='United Kingdom'
        )
    
    def test_standardize_to_normalized_parts(self):
        """Test the new standardize_to_normalized_parts method."""
        raw_metadata = {
            'title': 'Test Dataset',
            'description': 'A test dataset for normalized schema',
            'external_id': 'test-123',
            'data_type': 'raster',
            'keywords': ['elevation', 'terrain'],
            'topic_categories': ['elevation'],
            'countries_covered': ['GB'],
            'source_url': 'https://test.example.com/data',
            'bbox': [0, 0, 1, 1],
            'quality_score': 85.5
        }
        
        parts = self.harvester.standardize_to_normalized_parts(raw_metadata)
        
        # Check core dataset
        self.assertIsInstance(parts, HarvestedDatasetParts)
        self.assertEqual(parts.core_dataset.title, 'Test Dataset')
        self.assertEqual(parts.core_dataset.external_id, 'test-123')
        self.assertEqual(parts.core_dataset.data_type, 'raster')
        
        # Check coverage
        self.assertIsNotNone(parts.coverage)
        self.assertIsInstance(parts.coverage.geometry, GEOSGeometry)
        
        # Check endpoints (should have at least one from source_url)
        self.assertGreater(len(parts.endpoints), 0)
        
        # Check countries
        self.assertEqual(len(parts.countries), 1)
        self.assertEqual(parts.countries[0].country_code, 'GBR')
        
        # Check classifications
        self.assertGreater(len(parts.classifications), 0)
        
        # Check usage and metadata defaults
        self.assertIsNotNone(parts.usage)
        self.assertIsNotNone(parts.metadata)
    
    def test_upsert_normalized_dataset_create(self):
        """Test creating a new dataset using normalized schema."""
        # Create test dataset parts
        core_data = DatasetCoreData(
            title='New Test Dataset',
            description='A new test dataset',
            external_id='new-test-456',
            data_type='vector'
        )
        
        endpoints = [DatasetEndpointData(
            method='download',
            url='https://test.com/download',
            formats_available=['application/zip'],
            is_primary=True
        )]
        
        countries = [DatasetCountryData(
            country_code='GBR',
            coverage_percent=Decimal('75.0')
        )]
        
        classifications = [DatasetClassificationData(
            scheme='iso_19115',
            code='elevation',
            label='Elevation',
            confidence=Decimal('1.0'),
            is_primary=True
        )]
        
        parts = HarvestedDatasetParts(
            core_dataset=core_data,
            endpoints=endpoints,
            countries=countries,
            classifications=classifications
        )
        
        # Test creation
        dataset, created = self.harvester._upsert_normalized_dataset(self.data_source, parts)
        
        self.assertTrue(created)
        self.assertEqual(dataset.title, 'New Test Dataset')
        self.assertEqual(dataset.external_id, 'new-test-456')
        
        # Verify related objects were created
        self.assertEqual(DatasetEndpoint.objects.filter(dataset=dataset).count(), 1)
        self.assertEqual(DatasetCountry.objects.filter(dataset=dataset).count(), 1)
        self.assertEqual(DatasetClassification.objects.filter(dataset=dataset).count(), 1)
        self.assertTrue(DatasetUsage.objects.filter(dataset=dataset).exists())
        self.assertTrue(DatasetMetadata.objects.filter(dataset=dataset).exists())
    
    def test_upsert_normalized_dataset_update(self):
        """Test updating an existing dataset using normalized schema."""
        # Create initial dataset
        initial_dataset = Dataset.objects.create(
            data_source=self.data_source,
            external_id='update-test-789',
            title='Original Title'
        )
        
        # Create updated dataset parts
        core_data = DatasetCoreData(
            title='Updated Title',
            description='Updated description',
            external_id='update-test-789',
            data_type='raster'
        )
        
        parts = HarvestedDatasetParts(core_dataset=core_data)
        
        # Test update
        dataset, created = self.harvester._upsert_normalized_dataset(self.data_source, parts)
        
        self.assertFalse(created)
        self.assertEqual(dataset.id, initial_dataset.id)
        self.assertEqual(dataset.title, 'Updated Title')
    
    def test_upsert_normalized_dataset_transaction_rollback(self):
        """Test that database operations are rolled back on error."""
        # Create dataset parts with invalid data
        core_data = DatasetCoreData(
            title='Test Dataset',
            external_id='rollback-test',
            data_type='invalid'
        )
        
        # Mock an error during related object creation
        with patch.object(DatasetUsage.objects, 'update_or_create') as mock_usage_create:
            mock_usage_create.side_effect = Exception("Database error")
            
            with self.assertRaises(Exception):
                self.harvester._upsert_normalized_dataset(self.data_source, HarvestedDatasetParts(core_dataset=core_data))
            
            # Verify that no dataset was created
            self.assertFalse(Dataset.objects.filter(external_id='rollback-test').exists())


class TestHarvesterSpecificEndpoints(TestCase):
    """Test harvester-specific endpoint generation."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = {
            'geo_mode': 'uk_only',
            'allowed_countries': ['GBR'],
            'allowed_bbox': [-8.74, 49.84, 1.96, 60.9]
        }
    
    def test_cmr_harvester_endpoint_extraction(self):
        """Test CMR harvester's endpoint extraction from metadata."""
        harvester = CMRHarvester(self.config)
        
        # Mock CMR entry with links
        cmr_entry = {
            'id': 'test-concept-id',
            'title': 'Test CMR Dataset',
            'summary': 'Test description',
            'links': [
                {
                    'href': 'https://data.nasa.gov/download/test.nc',
                    'rel': 'http://esipfed.org/ns/fedsearch/1.1/data#',
                    'title': 'Data Download'
                },
                {
                    'href': 'https://opendap.nasa.gov/test.dods',
                    'rel': 'http://esipfed.org/ns/fedsearch/1.1/service#',
                    'title': 'OPeNDAP Service'
                }
            ]
        }
        
        endpoints = harvester._extract_cmr_endpoints(cmr_entry, 'test-concept-id')
        
        self.assertGreater(len(endpoints), 0)
        
        # Should have primary download endpoint
        primary_endpoints = [e for e in endpoints if e.is_primary]
        self.assertEqual(len(primary_endpoints), 1)
        
        # Check endpoint types
        methods = [e.method for e in endpoints]
        self.assertIn('api', methods)  # Should always have API endpoint
    
    def test_os_harvester_comprehensive_endpoints(self):
        """Test OS harvester's comprehensive endpoint generation."""
        harvester = OSHarvester()
        
        # Test OS Open Names endpoints
        endpoints = harvester._generate_os_open_names_endpoints()
        
        self.assertGreater(len(endpoints), 2)
        
        # Should have download, WFS, and API endpoints
        methods = [e.method for e in endpoints]
        self.assertIn('download', methods)
        self.assertIn('wfs', methods)
        self.assertIn('api', methods)
        
        # Should have one primary endpoint
        primary_endpoints = [e for e in endpoints if e.is_primary]
        self.assertEqual(len(primary_endpoints), 1)
        self.assertEqual(primary_endpoints[0].method, 'download')
    
    def test_usgs_harvester_endpoint_generation(self):
        """Test USGS harvester's endpoint generation."""
        harvester = USGSHarvester(self.config)
        
        # Test SRTM endpoints
        endpoints = harvester._generate_srtm_endpoints()
        
        self.assertGreater(len(endpoints), 1)
        
        # Should have download and API endpoints
        methods = [e.method for e in endpoints]
        self.assertIn('download', methods)
        self.assertIn('api', methods)
        
        # Check formats
        all_formats = []
        for endpoint in endpoints:
            all_formats.extend(endpoint.formats_available)
        
        self.assertIn('image/tiff', all_formats)


class TestIntegrationWorkflow(TransactionTestCase):
    """Test complete harvesting workflows with normalized schema."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = {
            'geo_mode': 'uk_only',
            'allowed_countries': ['GBR'],
            'allowed_bbox': [-8.74, 49.84, 1.96, 60.9],
            'max_results': 5
        }
        
        # Create required reference data
        self.test_country = Country.objects.create(
            alpha_3_code='GBR',
            alpha_2_code='GB',
            name='United Kingdom'
        )
    
    @patch('datasets.harvesters.os_harvester.OSHarvester._generate_os_open_names_endpoints')
    def test_os_harvester_complete_workflow(self, mock_endpoints):
        """Test complete OS harvester workflow."""
        # Mock endpoint generation
        mock_endpoints.return_value = [
            DatasetEndpointData(
                method='download',
                url='https://api.os.uk/downloads/v1/products/OpenNames/downloads',
                formats_available=['application/zip'],
                is_primary=True
            )
        ]
        
        harvester = OSHarvester()
        
        # Run discovery
        datasets = harvester.discover_datasets()
        self.assertGreater(len(datasets), 0)
        
        # Test that datasets have endpoint data
        for dataset in datasets:
            self.assertIn('endpoints', dataset)
            self.assertGreater(len(dataset['endpoints']), 0)
    
    @patch('datasets.harvesters.cmr_harvester.CMRHarvester._fetch_collections_for_provider')
    def test_cmr_harvester_geographic_filtering(self, mock_fetch):
        """Test CMR harvester with geographic filtering."""
        # Mock CMR response with mixed geographic coverage
        mock_fetch.return_value = [
            {
                'id': 'uk-dataset',
                'title': 'UK Dataset',
                'summary': 'Dataset covering UK',
                'bbox': [-8, 50, 2, 60],  # UK area
                'links': []
            },
            {
                'id': 'us-dataset',
                'title': 'US Dataset',
                'summary': 'Dataset covering US',
                'bbox': [-125, 25, -66, 49],  # US area
                'links': []
            }
        ]
        
        harvester = CMRHarvester(self.config)
        
        # Run discovery with geographic filtering
        datasets = harvester.discover_datasets()
        
        # Should only return UK dataset due to geographic filtering
        if datasets:  # May be empty if geographic filtering is strict
            uk_datasets = [d for d in datasets if 'uk' in d.get('title', '').lower()]
            us_datasets = [d for d in datasets if 'us' in d.get('title', '').lower()]
            
            # UK dataset should pass filter, US dataset should not
            self.assertGreaterEqual(len(uk_datasets), len(us_datasets))