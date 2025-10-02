"""
CSW Discovery Integration Tests

Comprehensive test suite for CSW discovery functionality integrated with
existing DataSource and HarvestJob models.
"""
import json
import uuid
from datetime import timedelta
from unittest.mock import patch, Mock, MagicMock

from django.test import TestCase
from django.utils import timezone

from ...core.models import DataSource, HarvestJob, HarvestJobLog
from ..models.normalized_schema import ProcessingLog
from ..services.csw_discovery_engine import CSWDiscoveryEngine
from ..harvesters.auto_harvester_factory import AutoHarvesterFactory
from ..harvesters.registry import HarvesterRegistry


class CSWDiscoveryEngineTests(TestCase):
    """Test CSW Discovery Engine integration with existing models"""

    def setUp(self):
        self.engine = CSWDiscoveryEngine()

    def test_discover_domain_creates_harvest_job(self):
        """Test that domain discovery creates a HarvestJob for tracking"""
        with patch.object(self.engine, '_scan_common_paths', return_value=[]):
            with patch.object(self.engine, '_bulk_validate_endpoints', return_value=[]):
                # Test domain discovery
                result = self.engine.discover_domain_csw_endpoints('test.example.com')

                # Verify HarvestJob was created
                harvest_jobs = HarvestJob.objects.filter(
                    harvest_config__operation_type='csw_discovery'
                )
                self.assertEqual(harvest_jobs.count(), 1)

                job = harvest_jobs.first()
                self.assertEqual(job.status, 'COMPLETED')
                self.assertEqual(job.harvest_config['domain'], 'test.example.com')

    def test_validate_endpoint_with_valid_csw(self):
        """Test endpoint validation with a mocked valid CSW response"""
        test_url = 'https://test.example.com/csw'

        # Mock a valid CSW capabilities response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b'''<?xml version="1.0" encoding="UTF-8"?>
<csw:Capabilities version="2.0.2" xmlns:csw="http://www.opengis.net/cat/csw/2.0.2">
    <ows:ServiceIdentification xmlns:ows="http://www.opengis.net/ows">
        <ows:Title>Test CSW Service</ows:Title>
        <ows:Abstract>Test CSW service for testing</ows:Abstract>
        <ows:Keywords>
            <ows:Keyword>metadata</ows:Keyword>
            <ows:Keyword>catalog</ows:Keyword>
        </ows:Keywords>
    </ows:ServiceIdentification>
</csw:Capabilities>'''

        with patch.object(self.engine.session, 'get', return_value=mock_response):
            result = self.engine.validate_endpoint(test_url)

            self.assertIsNotNone(result)
            self.assertEqual(result['status'], 'valid')
            self.assertEqual(result['endpoint_url'], test_url)
            self.assertEqual(result['title'], 'Test CSW Service')
            self.assertEqual(result['description'], 'Test CSW service for testing')
            self.assertIn('metadata', result['keywords'])

    def test_validate_endpoint_with_invalid_response(self):
        """Test endpoint validation with invalid response"""
        test_url = 'https://invalid.example.com/csw'

        mock_response = Mock()
        mock_response.status_code = 404

        with patch.object(self.engine.session, 'get', return_value=mock_response):
            result = self.engine.validate_endpoint(test_url)
            self.assertIsNone(result)

    def test_create_data_source_from_validation(self):
        """Test that validated endpoints create DataSource objects"""
        test_url = 'https://test.example.com/csw'
        validation_result = {
            'title': 'Test CSW Service',
            'description': 'A test CSW service',
            'keywords': ['test', 'metadata'],
            'status': 'valid'
        }

        # Create DataSource
        data_source = self.engine._create_or_update_data_source(test_url, validation_result)

        self.assertIsNotNone(data_source)
        self.assertEqual(data_source.source_type, 'CSW')
        self.assertEqual(data_source.base_url, test_url)
        self.assertEqual(data_source.name, 'Test CSW Service')
        self.assertEqual(data_source.description, 'A test CSW service')
        self.assertTrue(data_source.is_active)

        # Verify ProcessingLog was created
        logs = ProcessingLog.objects.filter(operation='csw_discovery')
        self.assertEqual(logs.count(), 1)

    def test_update_existing_data_source(self):
        """Test updating an existing DataSource instead of creating duplicate"""
        test_url = 'https://test.example.com/csw'

        # Create existing DataSource
        existing = DataSource.objects.create(
            name='Old Name',
            description='Old description',
            source_type='CSW',
            base_url=test_url,
            is_active=False
        )

        validation_result = {
            'title': 'Updated CSW Service',
            'description': 'Updated description',
            'status': 'valid'
        }

        # Update DataSource
        updated = self.engine._create_or_update_data_source(test_url, validation_result)

        # Should be the same object, just updated
        self.assertEqual(updated.id, existing.id)
        self.assertEqual(updated.description, 'Updated description')
        self.assertTrue(updated.is_active)

        # Should not create duplicate
        csw_sources = DataSource.objects.filter(source_type='CSW')
        self.assertEqual(csw_sources.count(), 1)


class AutoHarvesterFactoryTests(TestCase):
    """Test Auto Harvester Factory integration"""

    def setUp(self):
        self.factory = AutoHarvesterFactory()
        self.data_source = DataSource.objects.create(
            name='Test CSW Service',
            description='A test CSW endpoint for INSPIRE metadata',
            source_type='CSW',
            base_url='https://inspire.example.com/csw',
            is_active=True
        )

    def test_generate_harvester_config(self):
        """Test generating harvester configuration from DataSource"""
        config = self.factory.generate_harvester_config(self.data_source)

        self.assertIsNotNone(config)
        self.assertEqual(config['csw_endpoint'], 'https://inspire.example.com/csw')
        self.assertEqual(config['data_source_id'], str(self.data_source.id))
        self.assertTrue(config['auto_generated'])

        # Should detect INSPIRE compliance
        self.assertEqual(config['geo_mode'], 'regional_europe')

        # Verify ProcessingLog was created
        logs = ProcessingLog.objects.filter(operation='auto_harvester_config_generation')
        self.assertEqual(logs.count(), 1)

    def test_template_selection_inspire(self):
        """Test that INSPIRE endpoints get the right template"""
        inspire_source = DataSource.objects.create(
            name='INSPIRE Geoportal',
            description='INSPIRE compliant spatial data infrastructure',
            source_type='CSW',
            base_url='https://inspire.ec.europa.eu/csw'
        )

        template = self.factory._select_harvester_template(inspire_source)
        self.assertEqual(template, 'inspire_compliant')

    def test_template_selection_geonetwork(self):
        """Test that GeoNetwork endpoints get the right template"""
        gn_source = DataSource.objects.create(
            name='GeoNetwork Catalog',
            description='GeoNetwork catalog service',
            source_type='CSW',
            base_url='https://catalog.example.com/geonetwork/srv/en/csw'
        )

        template = self.factory._select_harvester_template(gn_source)
        self.assertEqual(template, 'geonetwork_standard')

    def test_create_dynamic_harvester_class(self):
        """Test creating a dynamic harvester class"""
        config = {
            'csw_endpoint': self.data_source.base_url,
            'geo_mode': 'global',
            'batch_size': 100
        }

        harvester_class = self.factory.create_dynamic_harvester_class(self.data_source, config)

        self.assertIsNotNone(harvester_class)
        self.assertTrue(hasattr(harvester_class, '__init__'))
        self.assertTrue(hasattr(harvester_class, 'source_name'))

        # Test instantiation
        instance = harvester_class(config)
        self.assertEqual(instance.source_name, 'Test CSW Service')
        self.assertEqual(instance.data_source_id, self.data_source.id)
        self.assertTrue(instance.is_auto_generated)

    def test_batch_generate_configs_with_harvest_job(self):
        """Test batch config generation creates HarvestJob tracking"""
        # Create multiple CSW sources
        sources = [
            DataSource.objects.create(
                name=f'CSW Service {i}',
                source_type='CSW',
                base_url=f'https://csw{i}.example.com/csw',
                is_active=True
            )
            for i in range(3)
        ]

        configs = self.factory.batch_generate_configs(sources)

        # Should generate configs for all sources
        self.assertEqual(len(configs), 3)

        # Should create HarvestJob for tracking
        harvest_jobs = HarvestJob.objects.filter(
            harvest_config__operation_type='batch_config_generation'
        )
        self.assertEqual(harvest_jobs.count(), 1)

        job = harvest_jobs.first()
        self.assertEqual(job.status, 'COMPLETED')
        self.assertEqual(job.records_processed, 3)
        self.assertEqual(job.records_created, 3)

    def test_quality_config_in_templates(self):
        """Test that CSW templates include proper quality configuration"""
        inspire_source = DataSource.objects.create(
            name='INSPIRE Geoportal',
            description='INSPIRE compliant spatial data infrastructure',
            source_type='CSW',
            base_url='https://inspire.example.com/csw',
            is_active=True
        )

        config = self.factory.generate_harvester_config(inspire_source)

        self.assertIsNotNone(config)
        self.assertIn('quality_config', config)
        quality_config = config['quality_config']

        # INSPIRE should have high quality defaults
        self.assertEqual(quality_config['default_accuracy_score'], 85.0)
        self.assertEqual(quality_config['metadata_completeness_boost'], 15.0)
        self.assertEqual(quality_config['temporal_currency_threshold_days'], 365)
        self.assertEqual(quality_config['coordinate_system_bonus'], 10.0)


class HarvesterRegistryIntegrationTests(TestCase):
    """Test HarvesterRegistry integration with auto-discovered harvesters"""

    def setUp(self):
        self.registry = HarvesterRegistry()

        # Create test CSW DataSource
        self.csw_source = DataSource.objects.create(
            name='Test Registry CSW',
            description='CSW service for registry testing',
            source_type='CSW',
            base_url='https://registry.example.com/csw',
            is_active=True
        )

    def test_load_auto_discovered_harvesters(self):
        """Test loading auto-discovered harvesters from DataSource model"""
        # Mock the AutoHarvesterFactory to avoid creating actual classes
        with patch('datasets.harvesters.registry.AutoHarvesterFactory') as MockFactory:
            mock_factory = MockFactory.return_value
            mock_factory.generate_harvester_config.return_value = {'test': 'config'}
            mock_factory.create_dynamic_harvester_class.return_value = Mock()

            # Load harvesters
            self.registry._load_auto_discovered_harvesters()

            # Verify factory was called
            mock_factory.generate_harvester_config.assert_called_with(self.csw_source)
            mock_factory.create_dynamic_harvester_class.assert_called()

    def test_get_available_harvesters_includes_auto_discovered(self):
        """Test that get_available_harvesters includes auto-discovered ones"""
        # Mock auto-discovered harvester loading
        with patch.object(self.registry, '_load_auto_discovered_harvesters'):
            self.registry._load_auto_discovered_harvesters.return_value = None

            # Add a mock auto-harvester to the registry
            from ..harvesters.registry import HarvesterInfo
            from ..harvesters.base_harvester import BaseHarvester

            mock_info = HarvesterInfo(
                code='auto_test_csw',
                name='Test Auto CSW',
                description='Auto-discovered test CSW',
                source_type='CSW',
                base_url='https://test.com/csw',
                harvester_class=BaseHarvester,
                supported_regions=['GLOBAL'],
                data_categories=['general'],
                requires_auth=False,
                rate_limits={},
                update_frequency='daily'
            )
            self.registry._harvesters['auto_test_csw'] = mock_info

            available = self.registry.get_available_harvesters()
            self.assertIn('auto_test_csw', available)

    def test_generate_auto_harvester_code(self):
        """Test generating unique codes for auto-discovered harvesters"""
        code = self.registry._generate_auto_harvester_code(self.csw_source)

        self.assertTrue(code.startswith('auto_'))
        self.assertTrue(code.endswith('_csw'))
        self.assertIn('registry', code)  # Should include domain part


class IntegrationWorkflowTests(TestCase):
    """Test complete end-to-end workflow integration"""

    def test_discovery_to_registry_workflow(self):
        """Test complete workflow from discovery to registry integration"""
        # Mock external requests
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b'''<?xml version="1.0" encoding="UTF-8"?>
<csw:Capabilities version="2.0.2" xmlns:csw="http://www.opengis.net/cat/csw/2.0.2">
    <ows:ServiceIdentification xmlns:ows="http://www.opengis.net/ows">
        <ows:Title>Integration Test CSW</ows:Title>
        <ows:Abstract>CSW for integration testing</ows:Abstract>
    </ows:ServiceIdentification>
</csw:Capabilities>'''

        with patch('requests.Session.get', return_value=mock_response):
            # 1. Discover endpoints
            engine = CSWDiscoveryEngine()

            # Mock the path scanning to return our test endpoint
            with patch.object(engine, '_scan_common_paths') as mock_scan:
                mock_scan.return_value = ['https://integration.example.com/csw']

                discovered = engine.discover_domain_csw_endpoints('integration.example.com')

        # 2. Verify DataSource was created
        self.assertEqual(len(discovered), 1)
        data_source = discovered[0]
        self.assertEqual(data_source.source_type, 'CSW')
        self.assertEqual(data_source.name, 'Integration Test CSW')

        # 3. Generate harvester configuration
        factory = AutoHarvesterFactory()
        config = factory.generate_harvester_config(data_source)
        self.assertIsNotNone(config)

        # 4. Create dynamic harvester class
        harvester_class = factory.create_dynamic_harvester_class(data_source, config)
        self.assertIsNotNone(harvester_class)

        # 5. Register in harvester registry
        registry = HarvesterRegistry()

        # Mock the loading to avoid complications
        with patch.object(registry, '_discover_harvesters'):
            registry._load_auto_discovered_harvesters()

        # 6. Verify HarvestJob tracking throughout
        harvest_jobs = HarvestJob.objects.all()
        self.assertGreater(harvest_jobs.count(), 0)

        # Check that at least one job was for discovery
        discovery_jobs = harvest_jobs.filter(
            harvest_config__operation_type='csw_discovery'
        )
        self.assertEqual(discovery_jobs.count(), 1)

        # 7. Verify ProcessingLog entries
        processing_logs = ProcessingLog.objects.all()
        self.assertGreater(processing_logs.count(), 0)


class CSWDiscoveryErrorHandlingTests(TestCase):
    """Test error handling and edge cases in CSW discovery"""

    def setUp(self):
        self.engine = CSWDiscoveryEngine()

    def test_discovery_handles_network_errors(self):
        """Test that discovery gracefully handles network errors"""
        with patch.object(self.engine.session, 'get', side_effect=ConnectionError("Network error")):
            result = self.engine.discover_domain_csw_endpoints('unreachable.example.com')

            # Should return empty list, not raise exception
            self.assertEqual(result, [])

            # Should create failed HarvestJob
            harvest_jobs = HarvestJob.objects.filter(status='FAILED')
            self.assertEqual(harvest_jobs.count(), 1)

    def test_invalid_xml_handling(self):
        """Test handling of invalid XML responses"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b'<invalid-xml>not well formed'

        with patch.object(self.engine.session, 'get', return_value=mock_response):
            result = self.engine.validate_endpoint('https://invalid.example.com/csw')
            self.assertIsNone(result)

    def test_non_csw_source_handling(self):
        """Test that AutoHarvesterFactory handles non-CSW sources correctly"""
        non_csw_source = DataSource.objects.create(
            name='REST API',
            source_type='REST',
            base_url='https://api.example.com',
            is_active=True
        )

        factory = AutoHarvesterFactory()
        config = factory.generate_harvester_config(non_csw_source)

        self.assertIsNone(config)

    def test_duplicate_data_source_handling(self):
        """Test handling of duplicate DataSource creation attempts"""
        test_url = 'https://duplicate.example.com/csw'
        validation_result = {
            'title': 'Test Service',
            'description': 'Test description',
            'status': 'valid'
        }

        # Create first DataSource
        first = self.engine._create_or_update_data_source(test_url, validation_result)
        self.assertIsNotNone(first)

        # Attempt to create duplicate
        second = self.engine._create_or_update_data_source(test_url, validation_result)

        # Should return the same object (updated)
        self.assertEqual(first.id, second.id)

        # Should not create duplicate records
        duplicates = DataSource.objects.filter(base_url=test_url, source_type='CSW')
        self.assertEqual(duplicates.count(), 1)


class CSWDiscoveryPerformanceTests(TestCase):
    """Test performance characteristics of CSW discovery system"""

    def setUp(self):
        self.engine = CSWDiscoveryEngine()

    def test_concurrent_endpoint_validation(self):
        """Test that multiple endpoints can be validated concurrently"""
        test_urls = [
            'https://test1.example.com/csw',
            'https://test2.example.com/csw',
            'https://test3.example.com/csw'
        ]

        # Mock responses for all URLs
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b'''<?xml version="1.0" encoding="UTF-8"?>
<csw:Capabilities version="2.0.2" xmlns:csw="http://www.opengis.net/cat/csw/2.0.2">
    <ows:ServiceIdentification xmlns:ows="http://www.opengis.net/ows">
        <ows:Title>Concurrent Test CSW</ows:Title>
    </ows:ServiceIdentification>
</csw:Capabilities>'''

        with patch.object(self.engine.session, 'get', return_value=mock_response):
            start_time = timezone.now()
            results = self.engine._bulk_validate_endpoints(test_urls)
            end_time = timezone.now()

            # Should validate all endpoints
            self.assertEqual(len(results), 3)

            # Should complete reasonably quickly (concurrent processing)
            duration = (end_time - start_time).total_seconds()
            self.assertLess(duration, 30)  # Should not take more than 30 seconds

    def test_large_batch_config_generation(self):
        """Test generating configurations for many DataSources efficiently"""
        # Create many CSW sources
        sources = []
        for i in range(20):
            sources.append(
                DataSource.objects.create(
                    name=f'Batch CSW Service {i}',
                    source_type='CSW',
                    base_url=f'https://batch{i}.example.com/csw',
                    is_active=True
                )
            )

        factory = AutoHarvesterFactory()

        start_time = timezone.now()
        configs = factory.batch_generate_configs(sources)
        end_time = timezone.now()

        # Should generate all configurations
        self.assertEqual(len(configs), 20)

        # Should complete efficiently
        duration = (end_time - start_time).total_seconds()
        self.assertLess(duration, 60)  # Should not take more than 1 minute

        # Should track in HarvestJob
        batch_jobs = HarvestJob.objects.filter(
            harvest_config__operation_type='batch_config_generation'
        )
        self.assertEqual(batch_jobs.count(), 1)

        job = batch_jobs.first()
        self.assertEqual(job.records_processed, 20)


class CSWDiscoverySchedulerIntegrationTests(TestCase):
    """Test scheduler integration with discovery system"""

    def test_scheduled_discovery_creates_harvest_jobs(self):
        """Test that scheduled discovery operations create proper HarvestJob tracking"""
        from ..services.discovery_scheduler import DiscoveryScheduler

        scheduler = DiscoveryScheduler()

        # Mock the discovery engine to avoid external calls
        with patch('datasets.services.discovery_scheduler.CSWDiscoveryEngine') as MockEngine:
            mock_engine = MockEngine.return_value
            mock_engine.discover_domain_csw_endpoints.return_value = []

            # Run scheduled discovery
            scheduler.run_domain_discovery(['test.example.com'], deep_scan=False)

            # Should create scheduler HarvestJob
            scheduler_jobs = HarvestJob.objects.filter(
                harvest_config__operation_type='scheduled_discovery'
            )
            self.assertEqual(scheduler_jobs.count(), 1)

    def test_scheduled_harvester_refresh(self):
        """Test scheduled refresh of auto-discovered harvesters"""
        from ..services.discovery_scheduler import DiscoveryScheduler
        from ..harvesters.registry import get_harvester_registry

        # Create some CSW sources to refresh from
        DataSource.objects.create(
            name='Refresh Test CSW',
            source_type='CSW',
            base_url='https://refresh.example.com/csw',
            is_active=True
        )

        scheduler = DiscoveryScheduler()
        registry = get_harvester_registry()

        # Mock the registry refresh to avoid complications
        with patch.object(registry, 'refresh_auto_discovered_harvesters') as mock_refresh:
            scheduler.refresh_auto_harvesters()

            # Should call registry refresh
            mock_refresh.assert_called_once()


class CSWDiscoveryGeographicFilteringTests(TestCase):
    """Test geographic filtering and regional harvesting integration"""

    def setUp(self):
        self.factory = AutoHarvesterFactory()

    def test_european_inspire_detection(self):
        """Test detection of European INSPIRE services"""
        inspire_source = DataSource.objects.create(
            name='INSPIRE Geoportal Deutschland',
            description='German INSPIRE spatial data infrastructure',
            source_type='CSW',
            base_url='https://gdk.gdi-de.org/gdi-de/srv/ger/csw',
            is_active=True
        )

        config = self.factory.generate_harvester_config(inspire_source)

        self.assertIsNotNone(config)
        self.assertEqual(config['geo_mode'], 'regional_europe')
        self.assertIn('EPSG:4258', config['target_projections'])  # ETRS89
        self.assertTrue(config['inspire_compliant'])

    def test_uk_ordnance_survey_detection(self):
        """Test detection of UK Ordnance Survey services"""
        os_source = DataSource.objects.create(
            name='Ordnance Survey Data Hub',
            description='UK national mapping agency data portal',
            source_type='CSW',
            base_url='https://catalogue.os.uk/csw',
            is_active=True
        )

        config = self.factory.generate_harvester_config(os_source)

        self.assertIsNotNone(config)
        self.assertEqual(config['geo_mode'], 'regional_uk')
        self.assertIn('EPSG:27700', config['target_projections'])  # British National Grid

    def test_usgs_global_detection(self):
        """Test detection of US/global services"""
        usgs_source = DataSource.objects.create(
            name='USGS Science Data Catalog',
            description='US Geological Survey data and metadata portal',
            source_type='CSW',
            base_url='https://data.usgs.gov/csw',
            is_active=True
        )

        config = self.factory.generate_harvester_config(usgs_source)

        self.assertIsNotNone(config)
        self.assertEqual(config['geo_mode'], 'global')
        self.assertIn('EPSG:4326', config['target_projections'])  # WGS84

    def test_bbox_filter_generation(self):
        """Test generation of appropriate bounding box filters"""
        # European service should get European bbox
        eu_source = DataSource.objects.create(
            name='EEA Data Service',
            description='European Environment Agency data',
            source_type='CSW',
            base_url='https://sdi.eea.europa.eu/csw',
            is_active=True
        )

        config = self.factory.generate_harvester_config(eu_source)
        bbox = config.get('geographic_filter', {}).get('bbox')

        self.assertIsNotNone(bbox)
        # European bbox should roughly cover Europe
        self.assertAlmostEqual(bbox[0], -10, delta=5)  # Western longitude
        self.assertAlmostEqual(bbox[2], 40, delta=10)   # Eastern longitude
        self.assertAlmostEqual(bbox[1], 35, delta=5)    # Southern latitude
        self.assertAlmostEqual(bbox[3], 75, delta=5)    # Northern latitude


class CSWDatasetQualityIntegrationTests(TestCase):
    """Test integration with existing Dataset quality scoring systems"""

    def setUp(self):
        self.factory = AutoHarvesterFactory()

    def test_inspire_template_quality_configuration(self):
        """Test that INSPIRE templates provide high-quality configuration"""
        inspire_source = DataSource.objects.create(
            name='INSPIRE Geoportal Deutschland',
            description='German INSPIRE spatial data infrastructure',
            source_type='CSW',
            base_url='https://gdk.gdi-de.org/gdi-de/srv/ger/csw',
            is_active=True
        )

        config = self.factory.generate_harvester_config(inspire_source)
        quality_config = config.get('quality_config', {})

        # INSPIRE should have high accuracy defaults for metadata standards
        self.assertEqual(quality_config['default_accuracy_score'], 85.0)
        self.assertGreater(quality_config['metadata_completeness_boost'], 10.0)

        # INSPIRE has annual update requirements
        self.assertEqual(quality_config['temporal_currency_threshold_days'], 365)

    def test_dublin_core_template_quality_configuration(self):
        """Test that Dublin Core templates reflect lower metadata quality"""
        dc_source = DataSource.objects.create(
            name='Basic Dublin Core Catalog',
            description='Simple catalog with basic Dublin Core metadata',
            source_type='CSW',
            base_url='https://basic.example.com/csw',
            is_active=True
        )

        config = self.factory.generate_harvester_config(dc_source)
        quality_config = config.get('quality_config', {})

        # Dublin Core should have lower accuracy due to limited metadata fields
        self.assertEqual(quality_config['default_accuracy_score'], 60.0)
        self.assertEqual(quality_config['metadata_completeness_boost'], 5.0)

        # Dublin Core lacks spatial precision
        self.assertEqual(quality_config['coordinate_system_bonus'], 0.0)

    def test_quality_config_passed_to_harvester_instances(self):
        """Test that quality configuration is properly passed to harvester instances"""
        geonetwork_source = DataSource.objects.create(
            name='GeoNetwork Catalog',
            description='GeoNetwork open source catalog',
            source_type='CSW',
            base_url='https://catalog.example.com/geonetwork/srv/eng/csw',
            is_active=True
        )

        config = self.factory.generate_harvester_config(geonetwork_source)
        harvester_class = self.factory.create_dynamic_harvester_class(geonetwork_source, config)

        # Create instance and verify quality config is accessible
        instance = harvester_class(config)

        self.assertTrue(hasattr(instance, 'quality_config'))
        quality_config = getattr(instance, 'quality_config', {})

        # Should have GeoNetwork-specific quality settings
        self.assertEqual(quality_config['default_accuracy_score'], 75.0)

    def test_quality_dimensions_integration_with_existing_system(self):
        """Test that CSW harvesters will integrate with existing quality_completeness, quality_accuracy, quality_currentness fields"""
        from ..datasets_serializers import DatasetNormalizedMixin
        from ..search_helpers import ResultProcessor

        # Verify that existing quality calculation methods are available
        mixin = DatasetNormalizedMixin()
        self.assertTrue(hasattr(mixin, 'get_quality_score'))

        processor = ResultProcessor()
        self.assertTrue(hasattr(processor, 'calculate_quality_score'))

        # These methods should work with the three quality dimensions that
        # CSW harvesters will populate through the base harvester system

    def test_template_selection_affects_quality_expectations(self):
        """Test that different CSW endpoint types get appropriate quality configurations"""
        templates_quality_expectations = [
            ('inspire.example.com', 'inspire_compliant', 85.0),
            ('geonetwork.example.com', 'geonetwork_standard', 75.0),
            ('basic.example.com', 'dublin_core_basic', 60.0),
            ('unknown.example.com', 'generic_csw', 50.0)
        ]

        for domain, expected_template, expected_accuracy in templates_quality_expectations:
            with self.subTest(domain=domain):
                source = DataSource.objects.create(
                    name=f'Test {domain} CSW',
                    source_type='CSW',
                    base_url=f'https://{domain}/csw',
                    is_active=True
                )

                template_name = self.factory._select_harvester_template(source)
                self.assertEqual(template_name, expected_template)

                config = self.factory.generate_harvester_config(source)
                quality_config = config.get('quality_config', {})
                self.assertEqual(quality_config['default_accuracy_score'], expected_accuracy)