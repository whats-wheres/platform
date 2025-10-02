"""
Django management command to validate the complete CSW discovery workflow
with controlled live testing.

This command performs end-to-end validation of the CSW discovery system:
- Discovery → DataSource creation → HarvestJob tracking → Registry integration
- Quality system integration validation
- Performance and reliability testing

Usage examples:
    python manage.py validate_csw_workflow --safe-test
    python manage.py validate_csw_workflow --single-endpoint https://demo.geonetwork-opensource.org/geonetwork/srv/eng/csw
    python manage.py validate_csw_workflow --integration-test
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction
from typing import List, Dict, Any, Optional
import logging
import time
from datetime import timedelta

from datasets.services.csw_discovery_engine import CSWDiscoveryEngine
from datasets.harvesters.auto_harvester_factory import AutoHarvesterFactory
from datasets.harvesters.registry import get_harvester_registry
from core.models import DataSource, HarvestJob, HarvestJobLog
from datasets.models.normalized_schema import ProcessingLog

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = """
    Validate the complete CSW discovery workflow with controlled live testing.

    Performs end-to-end validation to ensure all components work together:
    - CSW endpoint discovery and validation
    - DataSource creation and management
    - HarvestJob tracking throughout the process
    - Auto-harvester generation and registry integration
    - Quality system integration
    """

    # Safe test endpoints that are reliable and won't mind validation requests
    SAFE_TEST_ENDPOINTS = {
        'geonetwork_demo': {
            'url': 'https://demo.geonetwork-opensource.org/geonetwork/srv/eng/csw',
            'description': 'GeoNetwork Demo Instance - Safe for testing',
            'expected_template': 'geonetwork_standard',
            'safe_for_testing': True
        },
        'inspire_geoportal': {
            'url': 'https://inspire-geoportal.ec.europa.eu/GeoportalProxyWebServices/resources/CSW',
            'description': 'INSPIRE Geoportal - European official endpoint',
            'expected_template': 'inspire_compliant',
            'safe_for_testing': True
        }
    }

    def __init__(self):
        super().__init__()
        self.discovery_engine = CSWDiscoveryEngine()
        self.factory = AutoHarvesterFactory()
        self.registry = get_harvester_registry()
        self.test_results = {}

    def add_arguments(self, parser):
        parser.add_argument(
            '--safe-test',
            action='store_true',
            help='Perform safe end-to-end testing with known reliable endpoints'
        )
        parser.add_argument(
            '--single-endpoint',
            type=str,
            help='Test workflow with a single CSW endpoint URL'
        )
        parser.add_argument(
            '--integration-test',
            action='store_true',
            help='Test integration with existing harvester infrastructure'
        )
        parser.add_argument(
            '--cleanup',
            action='store_true',
            help='Clean up test data after validation (recommended)'
        )
        parser.add_argument(
            '--timeout',
            type=int,
            default=30,
            help='Request timeout in seconds (default: 30)'
        )

    def handle(self, *args, **options):
        # Configure discovery engine
        self.discovery_engine.timeout_seconds = options['timeout']

        self.stdout.write(self.style.SUCCESS("🔬 CSW Workflow Validation"))
        self.stdout.write("=" * 50)

        try:
            if options['single_endpoint']:
                self._validate_single_endpoint_workflow(options['single_endpoint'], options.get('cleanup', False))
            elif options['safe_test']:
                self._validate_safe_workflow(options.get('cleanup', False))
            elif options['integration_test']:
                self._validate_integration()
            else:
                self._print_usage()

        except Exception as e:
            logger.exception("Error in CSW workflow validation")
            self.stdout.write(self.style.ERROR(f"Validation failed: {str(e)}"))

    def _validate_single_endpoint_workflow(self, endpoint_url, cleanup=False):
        """Validate complete workflow with a single endpoint"""
        self.stdout.write(f"\n🎯 Single Endpoint Workflow Validation")
        self.stdout.write(f"Endpoint: {endpoint_url}")
        self.stdout.write("-" * 50)

        test_session_id = f"workflow_test_{int(time.time())}"

        try:
            # Step 1: Discovery and Validation
            self.stdout.write(f"\n1️⃣  Discovery and Validation")
            validation_result = self._test_discovery_step(endpoint_url)

            if not validation_result['success']:
                self.stdout.write(self.style.ERROR("❌ Discovery failed - cannot continue"))
                return

            # Step 2: DataSource Creation
            self.stdout.write(f"\n2️⃣  DataSource Creation")
            datasource_result = self._test_datasource_creation(endpoint_url, validation_result['data'], test_session_id)

            if not datasource_result['success']:
                self.stdout.write(self.style.ERROR("❌ DataSource creation failed"))
                return

            # Step 3: Harvester Configuration
            self.stdout.write(f"\n3️⃣  Harvester Configuration Generation")
            config_result = self._test_configuration_generation(datasource_result['data_source'])

            # Step 4: Registry Integration
            self.stdout.write(f"\n4️⃣  Registry Integration")
            registry_result = self._test_registry_integration(datasource_result['data_source'])

            # Step 5: Quality System Integration
            self.stdout.write(f"\n5️⃣  Quality System Integration")
            quality_result = self._test_quality_integration(datasource_result['data_source'])

            # Step 6: HarvestJob Tracking
            self.stdout.write(f"\n6️⃣  HarvestJob Tracking Validation")
            tracking_result = self._test_harvest_tracking(test_session_id)

            # Summary
            self._print_workflow_summary({
                'discovery': validation_result,
                'datasource': datasource_result,
                'configuration': config_result,
                'registry': registry_result,
                'quality': quality_result,
                'tracking': tracking_result
            })

        finally:
            if cleanup:
                self._cleanup_test_data(test_session_id)

    def _validate_safe_workflow(self, cleanup=False):
        """Validate workflow with known safe endpoints"""
        self.stdout.write(f"\n🛡️  Safe Workflow Validation")
        self.stdout.write(f"Testing {len(self.SAFE_TEST_ENDPOINTS)} safe endpoints...")
        self.stdout.write("-" * 50)

        test_session_id = f"safe_test_{int(time.time())}"
        overall_results = {}

        try:
            for endpoint_key, endpoint_info in self.SAFE_TEST_ENDPOINTS.items():
                self.stdout.write(f"\n📍 Testing {endpoint_key}")
                self.stdout.write(f"   {endpoint_info['description']}")

                endpoint_results = self._run_complete_workflow_test(
                    endpoint_info['url'],
                    endpoint_key,
                    test_session_id
                )
                overall_results[endpoint_key] = endpoint_results

            # Overall summary
            self._print_safe_test_summary(overall_results)

        finally:
            if cleanup:
                self._cleanup_test_data(test_session_id)

    def _validate_integration(self):
        """Validate integration with existing harvester infrastructure"""
        self.stdout.write(f"\n🔗 Integration Validation")
        self.stdout.write("-" * 50)

        # Test harvester registry
        self.stdout.write(f"\n📋 Harvester Registry Integration")
        registry_status = self._test_registry_status()

        # Test existing DataSource integration
        self.stdout.write(f"\n💾 DataSource Model Integration")
        datasource_status = self._test_datasource_integration()

        # Test HarvestJob integration
        self.stdout.write(f"\n📊 HarvestJob Integration")
        harvestjob_status = self._test_harvestjob_integration()

        # Test quality system integration
        self.stdout.write(f"\n⭐ Quality System Integration")
        quality_status = self._test_quality_system_integration()

        # Summary
        integration_results = {
            'registry': registry_status,
            'datasource': datasource_status,
            'harvestjob': harvestjob_status,
            'quality': quality_status
        }
        self._print_integration_summary(integration_results)

    def _test_discovery_step(self, endpoint_url):
        """Test the discovery and validation step"""
        try:
            start_time = time.time()
            validation_result = self.discovery_engine.validate_endpoint(endpoint_url)
            duration = time.time() - start_time

            if validation_result:
                self.stdout.write(f"   ✅ Endpoint validated ({duration:.2f}s)")
                self.stdout.write(f"   📋 Title: {validation_result.get('title', 'Unknown')}")
                return {
                    'success': True,
                    'duration': duration,
                    'data': validation_result
                }
            else:
                self.stdout.write(f"   ❌ Endpoint validation failed")
                return {'success': False, 'error': 'Validation failed'}

        except Exception as e:
            self.stdout.write(f"   ⚠️  Discovery error: {e}")
            return {'success': False, 'error': str(e)}

    def _test_datasource_creation(self, endpoint_url, validation_data, session_id):
        """Test DataSource creation from discovery results"""
        try:
            # Use the discovery engine's method to create/update DataSource
            data_source = self.discovery_engine._create_or_update_data_source(endpoint_url, validation_data)

            if data_source:
                # Mark it as a test entry by adding a comment to description
                original_description = data_source.description
                data_source.description = f"{original_description} [TEST_{session_id}]"
                data_source.save()

                self.stdout.write(f"   ✅ DataSource created/updated: {data_source.name}")
                self.stdout.write(f"   🆔 ID: {data_source.id}")

                return {
                    'success': True,
                    'data_source': data_source
                }
            else:
                self.stdout.write(f"   ❌ DataSource creation failed")
                return {'success': False, 'error': 'Creation failed'}

        except Exception as e:
            self.stdout.write(f"   ⚠️  DataSource creation error: {e}")
            return {'success': False, 'error': str(e)}

    def _test_configuration_generation(self, data_source):
        """Test harvester configuration generation"""
        try:
            config = self.factory.generate_harvester_config(data_source)

            if config:
                template = config.get('template_used', 'unknown')
                quality_config = config.get('quality_config', {})

                self.stdout.write(f"   ✅ Configuration generated")
                self.stdout.write(f"   🏷️  Template: {template}")
                self.stdout.write(f"   ⭐ Quality accuracy: {quality_config.get('default_accuracy_score', 'N/A')}")

                return {
                    'success': True,
                    'template': template,
                    'config': config
                }
            else:
                self.stdout.write(f"   ❌ Configuration generation failed")
                return {'success': False, 'error': 'Generation failed'}

        except Exception as e:
            self.stdout.write(f"   ⚠️  Configuration error: {e}")
            return {'success': False, 'error': str(e)}

    def _test_registry_integration(self, data_source):
        """Test integration with harvester registry"""
        try:
            # Refresh registry to pick up new DataSource
            self.registry.refresh_auto_discovered_harvesters()

            # Check if our DataSource appears in auto-discovered harvesters
            auto_harvesters = self.registry.get_auto_discovered_harvesters()

            # Look for harvesters with our DataSource URL
            found_harvester = None
            for code, harvester_info in auto_harvesters.items():
                if harvester_info.base_url == data_source.base_url:
                    found_harvester = code
                    break

            if found_harvester:
                self.stdout.write(f"   ✅ Registry integration successful")
                self.stdout.write(f"   🔧 Harvester code: {found_harvester}")

                return {
                    'success': True,
                    'harvester_code': found_harvester
                }
            else:
                self.stdout.write(f"   ⚠️  Not found in registry (may be expected)")
                return {
                    'success': True,
                    'note': 'Not in auto-discovered registry - manual DataSource'
                }

        except Exception as e:
            self.stdout.write(f"   ⚠️  Registry integration error: {e}")
            return {'success': False, 'error': str(e)}

    def _test_quality_integration(self, data_source):
        """Test quality system integration"""
        try:
            # Test that quality configuration can be generated
            config = self.factory.generate_harvester_config(data_source)
            quality_config = config.get('quality_config', {}) if config else {}

            # Test template selection
            template = self.factory._select_harvester_template(data_source)

            if quality_config and template:
                accuracy = quality_config.get('default_accuracy_score', 0)
                self.stdout.write(f"   ✅ Quality integration working")
                self.stdout.write(f"   📊 Template: {template}")
                self.stdout.write(f"   ⭐ Expected accuracy: {accuracy}")

                return {
                    'success': True,
                    'template': template,
                    'expected_accuracy': accuracy
                }
            else:
                self.stdout.write(f"   ❌ Quality integration issues")
                return {'success': False, 'error': 'Quality config generation failed'}

        except Exception as e:
            self.stdout.write(f"   ⚠️  Quality integration error: {e}")
            return {'success': False, 'error': str(e)}

    def _test_harvest_tracking(self, session_id):
        """Test HarvestJob tracking for operations in this session"""
        try:
            # Look for HarvestJobs created during this test session
            recent_jobs = HarvestJob.objects.filter(
                started_at__gte=timezone.now() - timedelta(minutes=10)
            )

            discovery_jobs = recent_jobs.filter(
                harvest_config__operation_type='csw_discovery'
            )

            if discovery_jobs.exists():
                job_count = discovery_jobs.count()
                self.stdout.write(f"   ✅ HarvestJob tracking working")
                self.stdout.write(f"   📊 Found {job_count} discovery jobs")

                # Show status of recent jobs
                for job in discovery_jobs[:3]:  # Show up to 3 recent jobs
                    self.stdout.write(f"   📋 Job {job.id}: {job.status}")

                return {
                    'success': True,
                    'job_count': job_count
                }
            else:
                self.stdout.write(f"   ⚠️  No recent HarvestJobs found")
                return {
                    'success': False,
                    'note': 'No discovery jobs found - may indicate tracking issue'
                }

        except Exception as e:
            self.stdout.write(f"   ⚠️  Harvest tracking error: {e}")
            return {'success': False, 'error': str(e)}

    def _run_complete_workflow_test(self, endpoint_url, endpoint_key, session_id):
        """Run complete workflow test for a single endpoint"""
        results = {}

        # Discovery
        discovery_result = self._test_discovery_step(endpoint_url)
        results['discovery'] = discovery_result

        if discovery_result['success']:
            # DataSource creation
            datasource_result = self._test_datasource_creation(
                endpoint_url,
                discovery_result['data'],
                f"{session_id}_{endpoint_key}"
            )
            results['datasource'] = datasource_result

            if datasource_result['success']:
                # Configuration and quality
                config_result = self._test_configuration_generation(datasource_result['data_source'])
                results['configuration'] = config_result

                quality_result = self._test_quality_integration(datasource_result['data_source'])
                results['quality'] = quality_result

        # Show immediate results
        success_count = sum(1 for r in results.values() if r.get('success', False))
        total_tests = len(results)
        self.stdout.write(f"   📊 {endpoint_key}: {success_count}/{total_tests} tests passed")

        return results

    def _test_registry_status(self):
        """Test harvester registry status"""
        try:
            all_harvesters = self.registry.get_available_harvesters()
            auto_harvesters = self.registry.get_auto_discovered_harvesters()
            static_harvesters = self.registry.get_static_harvesters()

            self.stdout.write(f"   📋 Total harvesters: {len(all_harvesters)}")
            self.stdout.write(f"   🤖 Auto-discovered: {len(auto_harvesters)}")
            self.stdout.write(f"   🔧 Static harvesters: {len(static_harvesters)}")

            return {
                'status': 'healthy',
                'total_harvesters': len(all_harvesters),
                'auto_discovered': len(auto_harvesters)
            }

        except Exception as e:
            self.stdout.write(f"   ❌ Registry error: {e}")
            return {'status': 'error', 'error': str(e)}

    def _test_datasource_integration(self):
        """Test DataSource model integration"""
        try:
            # Check CSW source type is available
            from core.models import DataSource

            source_types = dict(DataSource.SOURCE_TYPES)
            has_csw = 'CSW' in source_types

            csw_count = DataSource.objects.filter(source_type='CSW').count()

            self.stdout.write(f"   🗂️  CSW source type available: {'✅' if has_csw else '❌'}")
            self.stdout.write(f"   📊 Existing CSW sources: {csw_count}")

            return {
                'csw_type_available': has_csw,
                'existing_csw_count': csw_count,
                'status': 'healthy' if has_csw else 'error'
            }

        except Exception as e:
            self.stdout.write(f"   ❌ DataSource integration error: {e}")
            return {'status': 'error', 'error': str(e)}

    def _test_harvestjob_integration(self):
        """Test HarvestJob integration"""
        try:
            # Check for recent CSW-related jobs
            recent_jobs = HarvestJob.objects.filter(
                started_at__gte=timezone.now() - timedelta(hours=24)
            )

            csw_jobs = recent_jobs.filter(
                harvest_config__operation_type__icontains='csw'
            )

            discovery_jobs = recent_jobs.filter(
                harvest_config__operation_type='csw_discovery'
            )

            self.stdout.write(f"   📊 Recent HarvestJobs: {recent_jobs.count()}")
            self.stdout.write(f"   🔍 CSW-related jobs: {csw_jobs.count()}")
            self.stdout.write(f"   🌐 Discovery jobs: {discovery_jobs.count()}")

            return {
                'recent_jobs': recent_jobs.count(),
                'csw_jobs': csw_jobs.count(),
                'discovery_jobs': discovery_jobs.count(),
                'status': 'healthy'
            }

        except Exception as e:
            self.stdout.write(f"   ❌ HarvestJob integration error: {e}")
            return {'status': 'error', 'error': str(e)}

    def _test_quality_system_integration(self):
        """Test quality system integration"""
        try:
            # Test that quality calculation methods are available
            from datasets.datasets_serializers import DatasetNormalizedMixin
            from datasets.search_helpers import ResultProcessor

            mixin = DatasetNormalizedMixin()
            processor = ResultProcessor()

            has_get_quality = hasattr(mixin, 'get_quality_score')
            has_calculate_quality = hasattr(processor, 'calculate_quality_score')

            self.stdout.write(f"   📊 get_quality_score method: {'✅' if has_get_quality else '❌'}")
            self.stdout.write(f"   🧮 calculate_quality_score method: {'✅' if has_calculate_quality else '❌'}")

            return {
                'get_quality_score_available': has_get_quality,
                'calculate_quality_score_available': has_calculate_quality,
                'status': 'healthy' if has_get_quality and has_calculate_quality else 'error'
            }

        except Exception as e:
            self.stdout.write(f"   ❌ Quality system integration error: {e}")
            return {'status': 'error', 'error': str(e)}

    def _cleanup_test_data(self, session_id):
        """Clean up test data created during validation"""
        self.stdout.write(f"\n🧹 Cleaning up test data (session: {session_id})")

        try:
            # Remove test DataSources (look for test session ID in description)
            test_sources = DataSource.objects.filter(
                description__icontains=f"[TEST_{session_id}]"
            )
            deleted_sources = test_sources.count()
            test_sources.delete()

            self.stdout.write(f"   🗑️  Removed {deleted_sources} test DataSources")

            # Note: HarvestJobs are kept for audit trail - they don't take much space
            # and provide valuable information about system usage

        except Exception as e:
            self.stdout.write(f"   ⚠️  Cleanup error: {e}")

    def _print_workflow_summary(self, results):
        """Print workflow validation summary"""
        self.stdout.write(f"\n📋 Workflow Validation Summary")
        self.stdout.write("-" * 50)

        steps = ['discovery', 'datasource', 'configuration', 'registry', 'quality', 'tracking']
        passed = 0
        total = len(steps)

        for step in steps:
            result = results.get(step, {})
            success = result.get('success', False)
            if success:
                passed += 1
                self.stdout.write(f"   ✅ {step.title()}")
            else:
                error = result.get('error', 'Unknown error')
                self.stdout.write(f"   ❌ {step.title()}: {error}")

        self.stdout.write(f"\n🎯 Overall: {passed}/{total} steps passed ({(passed/total)*100:.1f}%)")

        if passed == total:
            self.stdout.write(self.style.SUCCESS("🎉 Complete workflow validation PASSED"))
        else:
            self.stdout.write(self.style.WARNING("⚠️  Some workflow steps failed"))

    def _print_safe_test_summary(self, results):
        """Print safe test summary"""
        self.stdout.write(f"\n📋 Safe Test Summary")
        self.stdout.write("-" * 50)

        total_endpoints = len(results)
        successful_endpoints = 0

        for endpoint_key, endpoint_results in results.items():
            success_count = sum(1 for r in endpoint_results.values() if r.get('success', False))
            total_tests = len(endpoint_results)

            if success_count == total_tests:
                successful_endpoints += 1
                self.stdout.write(f"   ✅ {endpoint_key}: All tests passed")
            else:
                self.stdout.write(f"   ⚠️  {endpoint_key}: {success_count}/{total_tests} tests passed")

        self.stdout.write(f"\n🎯 Overall: {successful_endpoints}/{total_endpoints} endpoints fully validated")

    def _print_integration_summary(self, results):
        """Print integration validation summary"""
        self.stdout.write(f"\n📋 Integration Validation Summary")
        self.stdout.write("-" * 50)

        healthy_components = 0
        total_components = len(results)

        for component, result in results.items():
            status = result.get('status', 'unknown')
            if status == 'healthy':
                healthy_components += 1
                self.stdout.write(f"   ✅ {component.title()}: Healthy")
            else:
                error = result.get('error', 'Unknown issue')
                self.stdout.write(f"   ❌ {component.title()}: {error}")

        self.stdout.write(f"\n🎯 Integration Health: {healthy_components}/{total_components} components healthy")

    def _print_usage(self):
        """Print usage examples"""
        self.stdout.write("CSW Workflow Validation Usage Examples:")
        self.stdout.write("")
        self.stdout.write("Safe end-to-end testing:")
        self.stdout.write("  python manage.py validate_csw_workflow --safe-test --cleanup")
        self.stdout.write("")
        self.stdout.write("Test specific endpoint:")
        self.stdout.write("  python manage.py validate_csw_workflow --single-endpoint https://demo.geonetwork-opensource.org/geonetwork/srv/eng/csw")
        self.stdout.write("")
        self.stdout.write("Integration testing:")
        self.stdout.write("  python manage.py validate_csw_workflow --integration-test")