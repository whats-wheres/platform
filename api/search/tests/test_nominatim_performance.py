"""
Django test cases for comprehensive Nominatim performance and accuracy testing

Run with:
    python manage.py test search.tests.test_nominatim_performance

For specific test suites:
    python manage.py test search.tests.test_nominatim_performance.NominatimPerformanceTest.test_quick_performance
    python manage.py test search.tests.test_nominatim_performance.NominatimPerformanceTest.test_language_script_support
"""

import os
import json
import time
import logging
from django.test import TestCase, override_settings
from django.conf import settings
from django.utils import timezone

from .test_nominatim_comprehensive import NominatimComprehensiveTestSuite, TestSuiteResults
from .nominatim_test_data import (
    ALL_TEST_SUITES, QUICK_PERFORMANCE_TEST, LANGUAGE_SCRIPT_TEST,
    MAJOR_CITIES_TEST, STREET_ADDRESS_TEST, POSTCODE_TEST,
    NATURAL_LANGUAGE_TEST, FUZZY_TEST, AMBIGUOUS_TEST
)

logger = logging.getLogger(__name__)


class NominatimPerformanceTest(TestCase):
    """Comprehensive Nominatim performance and accuracy test suite"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # Wait for Nominatim service to be available
        cls.wait_for_nominatim_service()

        # Initialize test suite
        cls.test_suite = NominatimComprehensiveTestSuite()

        # Create reports directory
        cls.reports_dir = os.path.join(settings.BASE_DIR, 'test_reports', 'nominatim')
        os.makedirs(cls.reports_dir, exist_ok=True)

    @classmethod
    def wait_for_nominatim_service(cls, max_wait_seconds=300):
        """Wait for Nominatim service to become available"""
        import requests
        from urllib.parse import urljoin

        nominatim_url = getattr(settings, 'NOMINATIM_BASE_URL', 'http://nominatim:8080')
        health_check_url = urljoin(nominatim_url, '/search?q=test&limit=1&format=json')

        start_time = time.time()
        while time.time() - start_time < max_wait_seconds:
            try:
                response = requests.get(health_check_url, timeout=10)
                if response.status_code == 200:
                    logger.info(f"Nominatim service is available at {nominatim_url}")
                    return True
            except Exception as e:
                logger.debug(f"Waiting for Nominatim service: {e}")

            time.sleep(10)  # Wait 10 seconds before retry

        logger.warning(f"Nominatim service not available after {max_wait_seconds} seconds")
        return False

    def save_test_results(self, results: TestSuiteResults, filename: str):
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
            'individual_results': [
                {
                    'query': r.query,
                    'response_time_ms': r.response_time_ms,
                    'results_count': r.results_count,
                    'accuracy_score': r.accuracy_score,
                    'confidence_score': r.confidence_score,
                    'completeness_score': r.completeness_score,
                    'language_support_score': r.language_support_score,
                    'geographic_precision': r.geographic_precision,
                    'expected_country': r.expected_country,
                    'actual_country': r.actual_country,
                    'expected_type': r.expected_type,
                    'actual_type': r.actual_type,
                    'error_message': r.error_message
                }
                for r in results.individual_results
            ]
        }

        filepath = os.path.join(self.reports_dir, f"{filename}.json")
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(results_dict, f, indent=2, ensure_ascii=False)

        logger.info(f"Test results saved to {filepath}")

    def test_quick_performance(self):
        """Quick performance test with essential queries"""
        logger.info("Running quick performance test")

        results = self.test_suite.run_test_suite('Quick Performance', QUICK_PERFORMANCE_TEST)
        self.save_test_results(results, 'quick_performance')

        # Assertions for quick performance
        self.assertGreater(results.successful_queries, 0, "Should have at least some successful queries")
        self.assertLess(results.avg_response_time_ms, 2000, "Average response time should be under 2 seconds")
        self.assertGreater(results.avg_accuracy_score, 0.5, "Average accuracy should be above 50%")

        logger.info(f"Quick Performance Results: {results.successful_queries}/{results.total_queries} successful, "
                   f"avg {results.avg_response_time_ms:.1f}ms, accuracy {results.avg_accuracy_score:.2f}")

    def test_language_script_support(self):
        """Test support for different languages and scripts"""
        logger.info("Running language and script support test")

        results = self.test_suite.run_test_suite('Language Script Support', LANGUAGE_SCRIPT_TEST)
        self.save_test_results(results, 'language_script_support')

        # Assertions for language support
        self.assertGreater(results.language_support_rate, 0.6, "Language support rate should be above 60%")

        logger.info(f"Language Script Results: {results.successful_queries}/{results.total_queries} successful, "
                   f"language support {results.language_support_rate:.2f}")

    def test_major_cities_comprehensive(self):
        """Comprehensive test of major world cities"""
        logger.info("Running major cities comprehensive test")

        results = self.test_suite.run_test_suite('Major Cities Comprehensive', MAJOR_CITIES_TEST)
        self.save_test_results(results, 'major_cities_comprehensive')

        # Assertions for major cities
        self.assertGreater(results.avg_accuracy_score, 0.8, "Major cities should have high accuracy")
        self.assertLess(results.avg_response_time_ms, 1000, "Major cities should respond quickly")

        logger.info(f"Major Cities Results: {results.successful_queries}/{results.total_queries} successful, "
                   f"accuracy {results.avg_accuracy_score:.2f}")

    def test_street_addresses(self):
        """Test street address parsing and geocoding"""
        logger.info("Running street addresses test")

        results = self.test_suite.run_test_suite('Street Addresses', STREET_ADDRESS_TEST)
        self.save_test_results(results, 'street_addresses')

        # Assertions for street addresses
        self.assertGreater(results.avg_completeness_score, 0.5, "Street addresses should have reasonable completeness")

        logger.info(f"Street Addresses Results: {results.successful_queries}/{results.total_queries} successful, "
                   f"completeness {results.avg_completeness_score:.2f}")

    def test_postcodes(self):
        """Test postcode and ZIP code recognition"""
        logger.info("Running postcodes test")

        results = self.test_suite.run_test_suite('Postcodes', POSTCODE_TEST)
        self.save_test_results(results, 'postcodes')

        # Assertions for postcodes
        self.assertGreater(results.avg_accuracy_score, 0.7, "Postcodes should have high accuracy")
        self.assertLess(results.avg_response_time_ms, 500, "Postcodes should be fast")

        logger.info(f"Postcodes Results: {results.successful_queries}/{results.total_queries} successful, "
                   f"accuracy {results.avg_accuracy_score:.2f}")

    def test_natural_language_queries(self):
        """Test complex natural language queries"""
        logger.info("Running natural language queries test")

        results = self.test_suite.run_test_suite('Natural Language', NATURAL_LANGUAGE_TEST)
        self.save_test_results(results, 'natural_language')

        # Assertions for natural language
        self.assertGreater(results.successful_queries, 0, "Should handle some natural language queries")

        logger.info(f"Natural Language Results: {results.successful_queries}/{results.total_queries} successful, "
                   f"accuracy {results.avg_accuracy_score:.2f}")

    def test_fuzzy_matching(self):
        """Test fuzzy matching and misspelled queries"""
        logger.info("Running fuzzy matching test")

        results = self.test_suite.run_test_suite('Fuzzy Matching', FUZZY_TEST)
        self.save_test_results(results, 'fuzzy_matching')

        # Assertions for fuzzy matching
        self.assertGreater(results.avg_accuracy_score, 0.4, "Fuzzy matching should work reasonably well")

        logger.info(f"Fuzzy Matching Results: {results.successful_queries}/{results.total_queries} successful, "
                   f"accuracy {results.avg_accuracy_score:.2f}")

    def test_ambiguous_locations(self):
        """Test handling of ambiguous location names"""
        logger.info("Running ambiguous locations test")

        results = self.test_suite.run_test_suite('Ambiguous Locations', AMBIGUOUS_TEST)
        self.save_test_results(results, 'ambiguous_locations')

        # For ambiguous locations, we mainly check that we get multiple results
        successful_with_multiple = sum(1 for r in results.individual_results
                                     if r.results_count > 1 and not r.error_message)
        multiple_results_rate = successful_with_multiple / results.total_queries if results.total_queries > 0 else 0

        self.assertGreater(multiple_results_rate, 0.5, "Should return multiple results for ambiguous queries")

        logger.info(f"Ambiguous Locations Results: {results.successful_queries}/{results.total_queries} successful, "
                   f"multiple results rate {multiple_results_rate:.2f}")

    def test_concurrent_performance(self):
        """Test performance under concurrent load"""
        logger.info("Running concurrent performance test")

        # Test with 10 concurrent workers
        results = self.test_suite.run_concurrent_test(QUICK_PERFORMANCE_TEST, max_workers=10)
        self.save_test_results(results, 'concurrent_10_workers')

        # Assertions for concurrent performance
        self.assertGreater(results.successful_queries, 0, "Should handle concurrent requests")
        self.assertLess(results.avg_response_time_ms, 5000, "Concurrent requests should not be too slow")

        logger.info(f"Concurrent Performance Results: {results.successful_queries}/{results.total_queries} successful, "
                   f"avg {results.avg_response_time_ms:.1f}ms under load")

    def test_full_comprehensive_suite(self):
        """Run all test suites for comprehensive analysis"""
        logger.info("Running full comprehensive test suite")

        all_results = []

        for suite_name, test_data in ALL_TEST_SUITES.items():
            logger.info(f"Running {suite_name} test suite")
            results = self.test_suite.run_test_suite(suite_name.replace('_', ' ').title(), test_data)
            self.save_test_results(results, f'comprehensive_{suite_name}')
            all_results.append(results)

        # Generate comprehensive report
        self.generate_comprehensive_report(all_results)

        # Overall assertions
        total_successful = sum(r.successful_queries for r in all_results)
        total_queries = sum(r.total_queries for r in all_results)
        overall_success_rate = total_successful / total_queries if total_queries > 0 else 0

        self.assertGreater(overall_success_rate, 0.6, "Overall success rate should be above 60%")

        logger.info(f"Full Comprehensive Suite: {total_successful}/{total_queries} successful "
                   f"({overall_success_rate:.1%} success rate)")

    def generate_comprehensive_report(self, all_results: list):
        """Generate a comprehensive HTML report"""
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Nominatim Comprehensive Test Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
                .success {{ color: green; }}
                .warning {{ color: orange; }}
                .error {{ color: red; }}
                .metric {{ display: inline-block; margin: 10px; padding: 15px; border: 1px solid #ccc; border-radius: 5px; }}
            </style>
        </head>
        <body>
            <h1>Nominatim Comprehensive Performance Test Report</h1>
            <p>Generated: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}</p>

            <h2>Executive Summary</h2>
            <div>
        """

        # Calculate overall metrics
        total_queries = sum(r.total_queries for r in all_results)
        total_successful = sum(r.successful_queries for r in all_results)
        avg_response_time = sum(r.avg_response_time_ms * r.total_queries for r in all_results) / total_queries if total_queries > 0 else 0
        avg_accuracy = sum(r.avg_accuracy_score * r.total_queries for r in all_results) / total_queries if total_queries > 0 else 0

        html_content += f"""
                <div class="metric">
                    <strong>Total Queries:</strong> {total_queries}
                </div>
                <div class="metric">
                    <strong>Success Rate:</strong> {total_successful}/{total_queries} ({total_successful/total_queries:.1%})
                </div>
                <div class="metric">
                    <strong>Avg Response Time:</strong> {avg_response_time:.1f}ms
                </div>
                <div class="metric">
                    <strong>Avg Accuracy:</strong> {avg_accuracy:.2f}
                </div>
            </div>

            <h2>Test Suite Results</h2>
            <table>
                <tr>
                    <th>Test Suite</th>
                    <th>Success Rate</th>
                    <th>Avg Response Time</th>
                    <th>Accuracy Score</th>
                    <th>Language Support</th>
                    <th>Total Duration</th>
                </tr>
        """

        for result in all_results:
            success_rate = result.successful_queries / result.total_queries if result.total_queries > 0 else 0
            success_class = "success" if success_rate > 0.8 else "warning" if success_rate > 0.6 else "error"
            response_class = "success" if result.avg_response_time_ms < 500 else "warning" if result.avg_response_time_ms < 1000 else "error"

            html_content += f"""
                <tr>
                    <td>{result.suite_name}</td>
                    <td class="{success_class}">{result.successful_queries}/{result.total_queries} ({success_rate:.1%})</td>
                    <td class="{response_class}">{result.avg_response_time_ms:.1f}ms</td>
                    <td>{result.avg_accuracy_score:.2f}</td>
                    <td>{result.language_support_rate:.2f}</td>
                    <td>{result.test_duration_seconds:.1f}s</td>
                </tr>
            """

        html_content += """
            </table>

            <h2>Performance Analysis</h2>
            <p>Detailed analysis and recommendations based on test results...</p>

            <h3>Recommendations for Service Router</h3>
            <ul>
                <li>Use local gazetteer for simple city names (fast response times)</li>
                <li>Route address queries to Nominatim (better address parsing)</li>
                <li>Implement parallel execution for ambiguous queries</li>
                <li>Add fuzzy matching capabilities for misspelled queries</li>
            </ul>

            </body>
        </html>
        """

        # Save HTML report
        report_path = os.path.join(self.reports_dir, 'comprehensive_report.html')
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        logger.info(f"Comprehensive HTML report generated: {report_path}")

    def tearDown(self):
        """Clean up after each test"""
        pass

    @classmethod
    def tearDownClass(cls):
        """Clean up after all tests"""
        # Generate final report
        if hasattr(cls.test_suite, 'results') and cls.test_suite.results:
            final_report = cls.test_suite.generate_report(
                output_file=os.path.join(cls.reports_dir, 'final_report.md')
            )
            logger.info("Final test report generated")

        super().tearDownClass()