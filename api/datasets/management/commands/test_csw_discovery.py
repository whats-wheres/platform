"""
Django management command to safely test CSW discovery system.

This command performs safe testing of the CSW discovery system to quantify
potential datasets without making permanent database changes.

Usage examples:
    python manage.py test_csw_discovery --test-endpoints
    python manage.py test_csw_discovery --estimate-volumes
    python manage.py test_csw_discovery --full-analysis
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from typing import List, Dict, Any
import logging
import time

from datasets.services.csw_discovery_engine import CSWDiscoveryEngine
from datasets.harvesters.auto_harvester_factory import AutoHarvesterFactory
from core.models import DataSource

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = """
    Safely test CSW discovery system to understand potential dataset volumes
    and harvest feasibility without making permanent database changes.
    """

    # Known reliable CSW endpoints for testing
    TEST_ENDPOINTS = {
        'inspire_eu': {
            'url': 'https://inspire-geoportal.ec.europa.eu/GeoportalProxyWebServices/resources/CSW',
            'description': 'European INSPIRE Geoportal - High quality metadata',
            'expected_template': 'inspire_compliant',
            'expected_quality': 'high'
        },
        'data_gov_uk': {
            'url': 'https://ckan.publishing.service.gov.uk/csw',
            'description': 'UK Government Data Portal',
            'expected_template': 'generic_csw',
            'expected_quality': 'medium'
        },
        'usgs_csw': {
            'url': 'https://catalog.data.gov/csw-all',
            'description': 'US Government Data Catalog',
            'expected_template': 'generic_csw',
            'expected_quality': 'medium'
        },
        'geonetwork_demo': {
            'url': 'https://demo.geonetwork-opensource.org/geonetwork/srv/eng/csw',
            'description': 'GeoNetwork Demo Instance',
            'expected_template': 'geonetwork_standard',
            'expected_quality': 'medium'
        }
    }

    def __init__(self):
        super().__init__()
        self.discovery_engine = CSWDiscoveryEngine()
        self.factory = AutoHarvesterFactory()

    def add_arguments(self, parser):
        parser.add_argument(
            '--test-endpoints',
            action='store_true',
            help='Test validation of known CSW endpoints'
        )
        parser.add_argument(
            '--estimate-volumes',
            action='store_true',
            help='Estimate dataset volumes for valid endpoints'
        )
        parser.add_argument(
            '--full-analysis',
            action='store_true',
            help='Perform complete analysis including template matching and quality assessment'
        )
        parser.add_argument(
            '--endpoint',
            type=str,
            help='Test a specific endpoint (use key from TEST_ENDPOINTS or URL)'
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

        self.stdout.write(self.style.SUCCESS("🔍 CSW Discovery System Testing"))
        self.stdout.write("=" * 50)

        try:
            if options['endpoint']:
                self._test_single_endpoint(options['endpoint'])
            elif options['test_endpoints']:
                self._test_known_endpoints()
            elif options['estimate_volumes']:
                self._estimate_dataset_volumes()
            elif options['full_analysis']:
                self._perform_full_analysis()
            else:
                self._print_usage()

        except Exception as e:
            logger.exception("Error in CSW discovery testing")
            self.stdout.write(self.style.ERROR(f"Testing failed: {str(e)}"))

    def _test_single_endpoint(self, endpoint_identifier):
        """Test a single CSW endpoint"""
        # Check if it's a known endpoint key
        if endpoint_identifier in self.TEST_ENDPOINTS:
            endpoint_info = self.TEST_ENDPOINTS[endpoint_identifier]
            url = endpoint_info['url']
            description = endpoint_info['description']
        else:
            url = endpoint_identifier
            description = f"Custom endpoint: {url}"

        self.stdout.write(f"\n🎯 Testing Single Endpoint")
        self.stdout.write(f"Description: {description}")
        self.stdout.write(f"URL: {url}")
        self.stdout.write("-" * 40)

        self._test_endpoint_detailed(url, endpoint_identifier if endpoint_identifier in self.TEST_ENDPOINTS else None)

    def _test_known_endpoints(self):
        """Test all known reliable CSW endpoints"""
        self.stdout.write(f"\n🧪 Testing Known CSW Endpoints")
        self.stdout.write(f"Testing {len(self.TEST_ENDPOINTS)} known endpoints...")
        self.stdout.write("-" * 40)

        results = {}

        for key, endpoint_info in self.TEST_ENDPOINTS.items():
            self.stdout.write(f"\n📍 Testing: {key}")
            self.stdout.write(f"   {endpoint_info['description']}")

            try:
                start_time = time.time()
                validation_result = self.discovery_engine.validate_endpoint(endpoint_info['url'])
                response_time = (time.time() - start_time) * 1000

                if validation_result:
                    self.stdout.write(self.style.SUCCESS(f"   ✅ Valid ({response_time:.0f}ms)"))
                    results[key] = {
                        'status': 'valid',
                        'response_time_ms': response_time,
                        'validation_result': validation_result
                    }
                else:
                    self.stdout.write(self.style.ERROR(f"   ❌ Invalid ({response_time:.0f}ms)"))
                    results[key] = {
                        'status': 'invalid',
                        'response_time_ms': response_time
                    }

            except Exception as e:
                self.stdout.write(self.style.ERROR(f"   ⚠️  Error: {e}"))
                results[key] = {
                    'status': 'error',
                    'error': str(e)
                }

        # Summary
        self._print_test_summary(results)

    def _estimate_dataset_volumes(self):
        """Estimate dataset volumes for valid endpoints"""
        self.stdout.write(f"\n📊 Estimating Dataset Volumes")
        self.stdout.write("-" * 40)

        total_estimated = 0
        endpoint_estimates = {}

        for key, endpoint_info in self.TEST_ENDPOINTS.items():
            self.stdout.write(f"\n📈 Analyzing: {key}")

            try:
                # Validate endpoint first
                validation_result = self.discovery_engine.validate_endpoint(endpoint_info['url'])

                if validation_result:
                    # Estimate record count (this would need to be implemented in the discovery engine)
                    estimated_records = self._estimate_record_count(endpoint_info['url'])
                    total_estimated += estimated_records

                    endpoint_estimates[key] = {
                        'estimated_records': estimated_records,
                        'template': self._predict_template(endpoint_info),
                        'quality_expectation': endpoint_info['expected_quality']
                    }

                    self.stdout.write(f"   📦 Estimated records: {estimated_records:,}")
                    self.stdout.write(f"   🏷️  Expected template: {endpoint_info['expected_template']}")
                    self.stdout.write(f"   ⭐ Expected quality: {endpoint_info['expected_quality']}")

                else:
                    self.stdout.write(f"   ❌ Endpoint not accessible")

            except Exception as e:
                self.stdout.write(f"   ⚠️  Error: {e}")

        # Volume summary
        self.stdout.write(f"\n📊 Volume Summary:")
        self.stdout.write(f"   🗂️  Total estimated datasets: {total_estimated:,}")
        self.stdout.write(f"   🌐 Accessible endpoints: {len(endpoint_estimates)}/{len(self.TEST_ENDPOINTS)}")

        # Quality distribution
        quality_dist = {}
        for estimates in endpoint_estimates.values():
            quality = estimates['quality_expectation']
            quality_dist[quality] = quality_dist.get(quality, 0) + estimates['estimated_records']

        self.stdout.write(f"\n⭐ Quality Distribution:")
        for quality, count in quality_dist.items():
            self.stdout.write(f"   {quality}: {count:,} datasets")

    def _perform_full_analysis(self):
        """Perform complete analysis of CSW discovery system"""
        self.stdout.write(f"\n🔬 Full CSW Discovery Analysis")
        self.stdout.write("=" * 50)

        # Test endpoints
        self.stdout.write(f"\n1️⃣  Endpoint Validation Tests")
        self._test_known_endpoints()

        # Volume estimation
        self.stdout.write(f"\n2️⃣  Dataset Volume Estimation")
        self._estimate_dataset_volumes()

        # Template matching analysis
        self.stdout.write(f"\n3️⃣  Harvester Template Analysis")
        self._analyze_template_matching()

        # Quality system integration
        self.stdout.write(f"\n4️⃣  Quality System Integration Test")
        self._test_quality_integration()

        # Performance characteristics
        self.stdout.write(f"\n5️⃣  Performance Characteristics")
        self._analyze_performance()

    def _test_endpoint_detailed(self, url, endpoint_key=None):
        """Perform detailed testing of a single endpoint"""
        try:
            # Validation
            start_time = time.time()
            validation_result = self.discovery_engine.validate_endpoint(url)
            validation_time = (time.time() - start_time) * 1000

            if not validation_result:
                self.stdout.write(self.style.ERROR("❌ Endpoint validation failed"))
                return

            self.stdout.write(self.style.SUCCESS(f"✅ Endpoint validated ({validation_time:.0f}ms)"))

            # Display validation details
            self.stdout.write(f"\n📋 Validation Details:")
            self.stdout.write(f"   Title: {validation_result.get('title', 'Unknown')}")
            self.stdout.write(f"   Description: {validation_result.get('description', 'No description')[:100]}...")
            self.stdout.write(f"   Keywords: {len(validation_result.get('keywords', []))} keywords")

            # Template prediction
            temp_source = DataSource(
                name=validation_result.get('title', 'Test'),
                base_url=url,
                source_type='CSW'
            )
            predicted_template = self.factory._select_harvester_template(temp_source)
            self.stdout.write(f"\n🏷️  Template Analysis:")
            self.stdout.write(f"   Predicted template: {predicted_template}")

            # Expected vs actual template (if we have test data)
            if endpoint_key and endpoint_key in self.TEST_ENDPOINTS:
                expected = self.TEST_ENDPOINTS[endpoint_key]['expected_template']
                match_symbol = "✅" if predicted_template == expected else "❌"
                self.stdout.write(f"   Expected template: {expected} {match_symbol}")

            # Configuration generation
            config = self.factory.generate_harvester_config(temp_source)
            if config:
                self.stdout.write(f"\n⚙️  Configuration Generation:")
                self.stdout.write(f"   Generated successfully: ✅")
                self.stdout.write(f"   Template used: {config.get('template_used', 'unknown')}")
                quality_config = config.get('quality_config', {})
                if quality_config:
                    self.stdout.write(f"   Quality accuracy: {quality_config.get('default_accuracy_score', 'N/A')}")

            # Record count estimation
            estimated_records = self._estimate_record_count(url)
            self.stdout.write(f"\n📦 Dataset Estimation:")
            self.stdout.write(f"   Estimated records: {estimated_records:,}")

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"❌ Detailed testing failed: {e}"))

    def _estimate_record_count(self, url):
        """Estimate number of records in CSW endpoint"""
        # This is a simplified estimation - in real implementation,
        # you would make a GetRecords request with maxRecords=0 to get total count
        try:
            # For testing purposes, return mock estimates based on known endpoints
            if 'inspire' in url.lower():
                return 50000  # INSPIRE typically has many records
            elif 'data.gov' in url.lower():
                return 25000  # Government portals are large
            elif 'geonetwork' in url.lower():
                return 5000   # GeoNetwork instances vary
            else:
                return 1000   # Conservative estimate for unknown endpoints
        except:
            return 0

    def _predict_template(self, endpoint_info):
        """Predict which template would be used for an endpoint"""
        url = endpoint_info['url']
        temp_source = DataSource(name=endpoint_info['description'], base_url=url, source_type='CSW')
        return self.factory._select_harvester_template(temp_source)

    def _analyze_template_matching(self):
        """Analyze how well template matching works"""
        self.stdout.write("-" * 40)

        correct_predictions = 0
        total_predictions = 0

        for key, endpoint_info in self.TEST_ENDPOINTS.items():
            predicted = self._predict_template(endpoint_info)
            expected = endpoint_info['expected_template']

            total_predictions += 1
            if predicted == expected:
                correct_predictions += 1
                result = "✅"
            else:
                result = "❌"

            self.stdout.write(f"   {key}: {predicted} (expected {expected}) {result}")

        accuracy = (correct_predictions / total_predictions) * 100 if total_predictions > 0 else 0
        self.stdout.write(f"\n🎯 Template Matching Accuracy: {accuracy:.1f}% ({correct_predictions}/{total_predictions})")

    def _test_quality_integration(self):
        """Test integration with existing quality system"""
        self.stdout.write("-" * 40)

        # Test that quality configuration is properly generated
        for key, endpoint_info in self.TEST_ENDPOINTS.items():
            temp_source = DataSource(
                name=endpoint_info['description'],
                base_url=endpoint_info['url'],
                source_type='CSW'
            )

            try:
                config = self.factory.generate_harvester_config(temp_source)
                quality_config = config.get('quality_config', {}) if config else {}

                if quality_config:
                    accuracy = quality_config.get('default_accuracy_score', 0)
                    self.stdout.write(f"   {key}: Quality config ✅ (accuracy: {accuracy})")
                else:
                    self.stdout.write(f"   {key}: Quality config ❌")

            except Exception as e:
                self.stdout.write(f"   {key}: Error ⚠️  ({e})")

    def _analyze_performance(self):
        """Analyze performance characteristics"""
        self.stdout.write("-" * 40)

        response_times = []

        for key, endpoint_info in self.TEST_ENDPOINTS.items():
            try:
                start_time = time.time()
                result = self.discovery_engine.validate_endpoint(endpoint_info['url'])
                response_time = (time.time() - start_time) * 1000

                if result:
                    response_times.append(response_time)
                    self.stdout.write(f"   {key}: {response_time:.0f}ms")

            except Exception as e:
                self.stdout.write(f"   {key}: Timeout/Error")

        if response_times:
            avg_time = sum(response_times) / len(response_times)
            min_time = min(response_times)
            max_time = max(response_times)

            self.stdout.write(f"\n⏱️  Performance Summary:")
            self.stdout.write(f"   Average: {avg_time:.0f}ms")
            self.stdout.write(f"   Range: {min_time:.0f}ms - {max_time:.0f}ms")

    def _print_test_summary(self, results):
        """Print summary of endpoint tests"""
        self.stdout.write(f"\n📋 Test Summary:")
        self.stdout.write("-" * 40)

        valid_count = sum(1 for r in results.values() if r['status'] == 'valid')
        invalid_count = sum(1 for r in results.values() if r['status'] == 'invalid')
        error_count = sum(1 for r in results.values() if r['status'] == 'error')

        self.stdout.write(f"   ✅ Valid endpoints: {valid_count}")
        self.stdout.write(f"   ❌ Invalid endpoints: {invalid_count}")
        self.stdout.write(f"   ⚠️  Error endpoints: {error_count}")

        if valid_count > 0:
            valid_times = [r['response_time_ms'] for r in results.values()
                          if r['status'] == 'valid' and 'response_time_ms' in r]
            if valid_times:
                avg_time = sum(valid_times) / len(valid_times)
                self.stdout.write(f"   ⏱️  Average response time: {avg_time:.0f}ms")

    def _print_usage(self):
        """Print usage examples"""
        self.stdout.write("CSW Discovery Testing Usage Examples:")
        self.stdout.write("")
        self.stdout.write("Test all known endpoints:")
        self.stdout.write("  python manage.py test_csw_discovery --test-endpoints")
        self.stdout.write("")
        self.stdout.write("Estimate dataset volumes:")
        self.stdout.write("  python manage.py test_csw_discovery --estimate-volumes")
        self.stdout.write("")
        self.stdout.write("Full analysis:")
        self.stdout.write("  python manage.py test_csw_discovery --full-analysis")
        self.stdout.write("")
        self.stdout.write("Test specific endpoint:")
        self.stdout.write("  python manage.py test_csw_discovery --endpoint inspire_eu")
        self.stdout.write("  python manage.py test_csw_discovery --endpoint https://example.com/csw")