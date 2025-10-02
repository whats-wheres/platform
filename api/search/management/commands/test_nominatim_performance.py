"""
Django management command for running comprehensive Nominatim performance tests

Usage:
    python manage.py test_nominatim_performance --all
    python manage.py test_nominatim_performance --quick
    python manage.py test_nominatim_performance --language-support
    python manage.py test_nominatim_performance --concurrent --workers 10
    python manage.py test_nominatim_performance --suite major_cities
"""

import os
import json
import time
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.utils import timezone

from search.tests.test_nominatim_comprehensive import NominatimComprehensiveTestSuite
from search.tests.nominatim_test_data import (
    ALL_TEST_SUITES, QUICK_PERFORMANCE_TEST, LANGUAGE_SCRIPT_TEST
)


class Command(BaseCommand):
    help = 'Run comprehensive Nominatim performance and accuracy tests'

    def add_arguments(self, parser):
        parser.add_argument(
            '--all',
            action='store_true',
            help='Run all comprehensive test suites',
        )
        parser.add_argument(
            '--quick',
            action='store_true',
            help='Run quick performance test (essential queries only)',
        )
        parser.add_argument(
            '--language-support',
            action='store_true',
            help='Test multi-language and script support',
        )
        parser.add_argument(
            '--concurrent',
            action='store_true',
            help='Run concurrent performance test',
        )
        parser.add_argument(
            '--workers',
            type=int,
            default=10,
            help='Number of concurrent workers for load testing (default: 10)',
        )
        parser.add_argument(
            '--suite',
            type=str,
            choices=['major_cities', 'street_addresses', 'postcodes', 'natural_language',
                    'fuzzy_matching', 'ambiguous_names', 'administrative',
                    'natural_features', 'transportation'],
            help='Run a specific test suite',
        )
        parser.add_argument(
            '--output-dir',
            type=str,
            default=None,
            help='Directory to save test results (default: BASE_DIR/test_reports/nominatim)',
        )
        parser.add_argument(
            '--nominatim-url',
            type=str,
            default=None,
            help='Nominatim service URL (default: from settings)',
        )
        parser.add_argument(
            '--timeout',
            type=int,
            default=30,
            help='Request timeout in seconds (default: 30)',
        )
        parser.add_argument(
            '--wait-for-service',
            type=int,
            default=300,
            help='Max seconds to wait for Nominatim service (default: 300)',
        )

    def handle(self, *args, **options):
        self.verbosity = options['verbosity']

        # Setup output directory
        if options['output_dir']:
            self.reports_dir = options['output_dir']
        else:
            self.reports_dir = os.path.join(settings.BASE_DIR, 'test_reports', 'nominatim')

        os.makedirs(self.reports_dir, exist_ok=True)

        if self.verbosity >= 1:
            self.stdout.write(f"Test reports will be saved to: {self.reports_dir}")

        # Wait for Nominatim service
        if not self.wait_for_nominatim_service(options['wait_for_service']):
            raise CommandError("Nominatim service is not available")

        # Initialize test suite
        nominatim_url = options['nominatim_url'] or getattr(settings, 'NOMINATIM_BASE_URL', 'http://nominatim:8080')
        self.test_suite = NominatimComprehensiveTestSuite(base_url=nominatim_url)

        if self.verbosity >= 1:
            self.stdout.write(f"Using Nominatim service: {nominatim_url}")

        # Determine which tests to run
        if options['all']:
            self.run_all_tests()
        elif options['quick']:
            self.run_quick_test()
        elif options['language_support']:
            self.run_language_support_test()
        elif options['concurrent']:
            self.run_concurrent_test(options['workers'])
        elif options['suite']:
            self.run_specific_suite(options['suite'])
        else:
            # Default to quick test if no specific option provided
            self.run_quick_test()

        # Generate summary report
        self.generate_final_summary()

    def wait_for_nominatim_service(self, max_wait_seconds):
        """Wait for Nominatim service to become available"""
        import requests
        from urllib.parse import urljoin

        nominatim_url = getattr(settings, 'NOMINATIM_BASE_URL', 'http://nominatim:8080')
        health_check_url = urljoin(nominatim_url, '/search?q=test&limit=1&format=json')

        if self.verbosity >= 1:
            self.stdout.write(f"Waiting for Nominatim service at {nominatim_url}...")

        start_time = time.time()
        while time.time() - start_time < max_wait_seconds:
            try:
                response = requests.get(health_check_url, timeout=10)
                if response.status_code == 200:
                    if self.verbosity >= 1:
                        self.stdout.write(
                            self.style.SUCCESS(f"Nominatim service is available!")
                        )
                    return True
            except Exception as e:
                if self.verbosity >= 2:
                    self.stdout.write(f"Waiting for service: {e}")

            time.sleep(10)

        self.stdout.write(
            self.style.ERROR(f"Nominatim service not available after {max_wait_seconds} seconds")
        )
        return False

    def save_test_results(self, results, filename):
        """Save test results to JSON file"""
        results_dict = {
            'suite_name': results.suite_name,
            'timestamp': timezone.now().isoformat(),
            'summary': {
                'total_queries': results.total_queries,
                'successful_queries': results.successful_queries,
                'failed_queries': results.failed_queries,
                'success_rate': results.successful_queries / results.total_queries if results.total_queries > 0 else 0,
                'avg_response_time_ms': results.avg_response_time_ms,
                'median_response_time_ms': results.median_response_time_ms,
                'p95_response_time_ms': results.p95_response_time_ms,
                'avg_accuracy_score': results.avg_accuracy_score,
                'avg_confidence_score': results.avg_confidence_score,
                'avg_completeness_score': results.avg_completeness_score,
                'language_support_rate': results.language_support_rate,
                'test_duration_seconds': results.test_duration_seconds
            },
            'failed_queries': [
                {
                    'query': r.query,
                    'error_message': r.error_message,
                    'response_time_ms': r.response_time_ms
                }
                for r in results.individual_results if r.error_message
            ],
            'slowest_queries': sorted([
                {
                    'query': r.query,
                    'response_time_ms': r.response_time_ms,
                    'accuracy_score': r.accuracy_score
                }
                for r in results.individual_results if not r.error_message
            ], key=lambda x: x['response_time_ms'], reverse=True)[:10]
        }

        filepath = os.path.join(self.reports_dir, f"{filename}.json")
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(results_dict, f, indent=2, ensure_ascii=False)

        if self.verbosity >= 1:
            self.stdout.write(f"Results saved to: {filepath}")

    def run_quick_test(self):
        """Run quick performance test"""
        if self.verbosity >= 1:
            self.stdout.write(self.style.WARNING("Running Quick Performance Test..."))

        results = self.test_suite.run_test_suite('Quick Performance', QUICK_PERFORMANCE_TEST)
        self.save_test_results(results, 'quick_performance')

        self.display_results_summary(results)

    def run_language_support_test(self):
        """Run language and script support test"""
        if self.verbosity >= 1:
            self.stdout.write(self.style.WARNING("Running Language & Script Support Test..."))

        results = self.test_suite.run_test_suite('Language Script Support', LANGUAGE_SCRIPT_TEST)
        self.save_test_results(results, 'language_script_support')

        self.display_results_summary(results)

    def run_concurrent_test(self, workers):
        """Run concurrent performance test"""
        if self.verbosity >= 1:
            self.stdout.write(self.style.WARNING(f"Running Concurrent Test with {workers} workers..."))

        results = self.test_suite.run_concurrent_test(QUICK_PERFORMANCE_TEST, max_workers=workers)
        self.save_test_results(results, f'concurrent_{workers}_workers')

        self.display_results_summary(results)

    def run_specific_suite(self, suite_name):
        """Run a specific test suite"""
        if suite_name not in ALL_TEST_SUITES:
            raise CommandError(f"Unknown test suite: {suite_name}")

        if self.verbosity >= 1:
            self.stdout.write(self.style.WARNING(f"Running {suite_name.replace('_', ' ').title()} Test Suite..."))

        test_data = ALL_TEST_SUITES[suite_name]
        results = self.test_suite.run_test_suite(suite_name.replace('_', ' ').title(), test_data)
        self.save_test_results(results, f'suite_{suite_name}')

        self.display_results_summary(results)

    def run_all_tests(self):
        """Run all comprehensive test suites"""
        if self.verbosity >= 1:
            self.stdout.write(self.style.WARNING("Running All Comprehensive Test Suites..."))

        all_results = []

        for suite_name, test_data in ALL_TEST_SUITES.items():
            if self.verbosity >= 1:
                self.stdout.write(f"Running {suite_name.replace('_', ' ').title()} suite...")

            results = self.test_suite.run_test_suite(suite_name.replace('_', ' ').title(), test_data)
            self.save_test_results(results, f'comprehensive_{suite_name}')
            all_results.append(results)

            self.display_results_summary(results)

        # Generate comprehensive analysis
        self.generate_comprehensive_analysis(all_results)

    def display_results_summary(self, results):
        """Display a summary of test results"""
        success_rate = results.successful_queries / results.total_queries if results.total_queries > 0 else 0

        if self.verbosity >= 1:
            # Determine colors based on performance
            success_style = self.style.SUCCESS if success_rate > 0.8 else (
                self.style.WARNING if success_rate > 0.6 else self.style.ERROR
            )

            time_style = self.style.SUCCESS if results.avg_response_time_ms < 500 else (
                self.style.WARNING if results.avg_response_time_ms < 1000 else self.style.ERROR
            )

            self.stdout.write(f"\n{results.suite_name} Results:")
            self.stdout.write(success_style(f"  Success Rate: {results.successful_queries}/{results.total_queries} ({success_rate:.1%})"))
            self.stdout.write(time_style(f"  Avg Response Time: {results.avg_response_time_ms:.1f}ms"))
            self.stdout.write(f"  Median Response Time: {results.median_response_time_ms:.1f}ms")
            self.stdout.write(f"  95th Percentile: {results.p95_response_time_ms:.1f}ms")
            self.stdout.write(f"  Accuracy Score: {results.avg_accuracy_score:.2f}")
            self.stdout.write(f"  Language Support: {results.language_support_rate:.2f}")
            self.stdout.write(f"  Test Duration: {results.test_duration_seconds:.1f}s")

            # Show failed queries if any
            failed_queries = [r for r in results.individual_results if r.error_message]
            if failed_queries and self.verbosity >= 2:
                self.stdout.write(self.style.ERROR(f"\n  Failed Queries ({len(failed_queries)}):"))
                for failed in failed_queries[:5]:  # Show first 5 failures
                    self.stdout.write(f"    - '{failed.query}': {failed.error_message}")
                if len(failed_queries) > 5:
                    self.stdout.write(f"    ... and {len(failed_queries) - 5} more")

            self.stdout.write("")

    def generate_comprehensive_analysis(self, all_results):
        """Generate comprehensive analysis of all test results"""
        analysis = {
            'timestamp': timezone.now().isoformat(),
            'overall_summary': {
                'total_queries': sum(r.total_queries for r in all_results),
                'total_successful': sum(r.successful_queries for r in all_results),
                'overall_success_rate': sum(r.successful_queries for r in all_results) / sum(r.total_queries for r in all_results),
                'avg_response_time_ms': sum(r.avg_response_time_ms * r.total_queries for r in all_results) / sum(r.total_queries for r in all_results),
                'total_test_duration': sum(r.test_duration_seconds for r in all_results)
            },
            'suite_performance': [
                {
                    'suite_name': r.suite_name,
                    'success_rate': r.successful_queries / r.total_queries,
                    'avg_response_time_ms': r.avg_response_time_ms,
                    'accuracy_score': r.avg_accuracy_score,
                    'language_support': r.language_support_rate
                }
                for r in all_results
            ],
            'recommendations': self.generate_recommendations(all_results)
        }

        filepath = os.path.join(self.reports_dir, 'comprehensive_analysis.json')
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(analysis, f, indent=2, ensure_ascii=False)

        if self.verbosity >= 1:
            self.stdout.write(self.style.SUCCESS(f"Comprehensive analysis saved to: {filepath}"))

    def generate_recommendations(self, all_results):
        """Generate routing recommendations based on test results"""
        recommendations = {
            'service_routing_strategy': {},
            'performance_optimizations': [],
            'accuracy_improvements': []
        }

        # Analyze performance by query type
        for result in all_results:
            suite_name = result.suite_name.lower()
            success_rate = result.successful_queries / result.total_queries if result.total_queries > 0 else 0
            avg_time = result.avg_response_time_ms

            # Routing recommendations based on performance
            if 'cities' in suite_name and avg_time < 200 and success_rate > 0.8:
                recommendations['service_routing_strategy']['simple_cities'] = 'Use local gazetteer - fast and accurate'

            if 'address' in suite_name and success_rate > 0.7:
                recommendations['service_routing_strategy']['street_addresses'] = 'Use Nominatim - good address parsing'

            if 'postcode' in suite_name and avg_time < 300 and success_rate > 0.8:
                recommendations['service_routing_strategy']['postcodes'] = 'Use Nominatim - excellent postcode support'

            # Performance optimizations
            if avg_time > 1000:
                recommendations['performance_optimizations'].append(f'Optimize {suite_name} queries - avg response time {avg_time:.0f}ms')

            if success_rate < 0.6:
                recommendations['accuracy_improvements'].append(f'Improve {suite_name} accuracy - current rate {success_rate:.1%}')

        return recommendations

    def generate_final_summary(self):
        """Generate final summary report"""
        summary_lines = [
            "# Nominatim Performance Test Summary",
            f"Generated: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## Test Results",
            f"All test results have been saved to: {self.reports_dir}",
            "",
            "## Key Files:",
            "- comprehensive_analysis.json: Overall performance analysis",
            "- individual suite results: suite_*.json files",
            "- concurrent performance: concurrent_*.json files",
            "",
            "## Next Steps:",
            "1. Review individual test suite results",
            "2. Analyze performance bottlenecks",
            "3. Design service routing strategy based on results",
            "4. Implement intelligent query router",
            ""
        ]

        summary_path = os.path.join(self.reports_dir, 'test_summary.md')
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(summary_lines))

        if self.verbosity >= 1:
            self.stdout.write(self.style.SUCCESS(f"\nFinal summary saved to: {summary_path}"))
            self.stdout.write(self.style.SUCCESS("Nominatim performance testing complete!"))