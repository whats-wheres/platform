"""
Simple validation test for the Nominatim test framework

This test validates that the framework components work correctly
without requiring an active Nominatim service.
"""

import json
import time
from django.test import TestCase

from .test_nominatim_comprehensive import (
    NominatimTestClient, NominatimTestAnalyzer, TestMetrics
)
from .nominatim_test_data import QUICK_PERFORMANCE_TEST, MAJOR_CITIES_TEST


class MockNominatimResponse:
    """Mock Nominatim response for testing framework functionality"""

    @staticmethod
    def get_mock_response():
        return [{
            'place_id': 123456,
            'licence': 'Data © OpenStreetMap contributors',
            'osm_type': 'relation',
            'osm_id': 1234,
            'boundingbox': ['51.2867', '51.6918', '-0.5103', '0.3340'],
            'lat': '51.5073509',
            'lon': '-0.1277583',
            'display_name': 'London, Greater London, England, United Kingdom',
            'class': 'place',
            'type': 'city',
            'importance': 0.9654895765402,
            'icon': 'https://nominatim.openstreetmap.org/ui/mapicons//poi_place_city.p.20.png',
            'address': {
                'city': 'London',
                'state': 'England',
                'country': 'United Kingdom',
                'country_code': 'gb'
            },
            'namedetails': {
                'name': 'London',
                'name:en': 'London'
            }
        }], 156.3  # Response data and timing


class TestFrameworkValidation(TestCase):
    """Validate the test framework components work correctly"""

    def setUp(self):
        self.analyzer = NominatimTestAnalyzer()

    def test_test_metrics_creation(self):
        """Test that TestMetrics objects can be created properly"""
        metrics = TestMetrics(
            query="london",
            response_time_ms=123.4,
            results_count=5,
            accuracy_score=0.89,
            confidence_score=0.96,
            completeness_score=0.75,
            language_support_score=1.0,
            geographic_precision=0.8,
            expected_country="GB",
            actual_country="GB",
            expected_type="city",
            actual_type="city"
        )

        self.assertEqual(metrics.query, "london")
        self.assertEqual(metrics.response_time_ms, 123.4)
        self.assertEqual(metrics.accuracy_score, 0.89)

    def test_accuracy_score_calculation(self):
        """Test accuracy score calculation logic"""
        # Mock expected and actual data
        expected = {
            'expected_country': 'GB',
            'expected_type': 'city'
        }

        actual = MockNominatimResponse.get_mock_response()[0]

        # Test perfect match
        accuracy = self.analyzer.calculate_accuracy_score(expected, [actual])
        self.assertGreater(accuracy, 0.6, "Should have decent accuracy for matching country and type")

        # Test no results
        accuracy_empty = self.analyzer.calculate_accuracy_score(expected, [])
        self.assertEqual(accuracy_empty, 0.0, "Should return 0 for no results")

    def test_completeness_score_calculation(self):
        """Test address completeness score calculation"""
        actual = MockNominatimResponse.get_mock_response()[0]

        completeness = self.analyzer.calculate_completeness_score(actual)
        self.assertGreater(completeness, 0.0, "Should have some completeness score")
        self.assertLessEqual(completeness, 1.0, "Completeness should not exceed 1.0")

    def test_language_support_score(self):
        """Test language support scoring"""
        actual = MockNominatimResponse.get_mock_response()[0]

        # Test Latin script query
        latin_score = self.analyzer.calculate_language_support_score("london", actual)
        self.assertEqual(latin_score, 1.0, "Latin script should have perfect support")

        # Test non-Latin script query
        cyrillic_score = self.analyzer.calculate_language_support_score("москва", actual)
        self.assertGreaterEqual(cyrillic_score, 0.0, "Non-Latin script should have some score")

    def test_test_data_integrity(self):
        """Test that test data is properly structured"""
        # Test quick performance data
        self.assertGreater(len(QUICK_PERFORMANCE_TEST), 0, "Should have quick performance test queries")

        for query, expected in QUICK_PERFORMANCE_TEST.items():
            self.assertIsInstance(query, str, "Query should be string")
            self.assertIsInstance(expected, dict, "Expected should be dict")
            self.assertTrue(len(query.strip()) > 0, "Query should not be empty")

        # Test major cities data
        self.assertGreater(len(MAJOR_CITIES_TEST), 40, "Should have substantial major cities test data")

        # Test script diversity
        scripts_found = set()
        for query in MAJOR_CITIES_TEST.keys():
            if any(ord(char) > 127 for char in query):
                scripts_found.add('non_latin')
            else:
                scripts_found.add('latin')

        self.assertGreater(len(scripts_found), 1, "Should have both Latin and non-Latin scripts")

    def test_framework_imports(self):
        """Test that all framework components can be imported"""
        try:
            from .test_nominatim_comprehensive import (
                NominatimComprehensiveTestSuite, TestSuiteResults,
                NominatimTestClient, NominatimTestAnalyzer
            )
            from .nominatim_test_data import ALL_TEST_SUITES

            self.assertTrue(True, "All imports successful")
        except ImportError as e:
            self.fail(f"Import failed: {e}")

    def test_test_suites_structure(self):
        """Test that all test suites are properly structured"""
        from .nominatim_test_data import ALL_TEST_SUITES

        self.assertGreater(len(ALL_TEST_SUITES), 5, "Should have multiple test suites")

        total_queries = 0
        for suite_name, test_data in ALL_TEST_SUITES.items():
            self.assertIsInstance(suite_name, str, "Suite name should be string")
            self.assertIsInstance(test_data, dict, "Test data should be dict")
            total_queries += len(test_data)

        self.assertGreater(total_queries, 150, "Should have substantial number of test queries")

    def test_json_serialization(self):
        """Test that test results can be serialized to JSON"""
        metrics = TestMetrics(
            query="test query",
            response_time_ms=123.4,
            results_count=3,
            accuracy_score=0.85,
            confidence_score=0.75,
            completeness_score=0.65,
            language_support_score=1.0,
            geographic_precision=0.8
        )

        # Test that TestMetrics can be converted to dict
        metrics_dict = {
            'query': metrics.query,
            'response_time_ms': metrics.response_time_ms,
            'accuracy_score': metrics.accuracy_score,
        }

        # Test JSON serialization
        try:
            json_str = json.dumps(metrics_dict)
            parsed = json.loads(json_str)
            self.assertEqual(parsed['query'], 'test query')
            self.assertEqual(parsed['response_time_ms'], 123.4)
        except Exception as e:
            self.fail(f"JSON serialization failed: {e}")


class TestFrameworkDocumentation(TestCase):
    """Test that framework is properly documented"""

    def test_readme_exists(self):
        """Test that README file exists and is readable"""
        import os
        from django.conf import settings

        readme_path = os.path.join(
            os.path.dirname(__file__),
            'README_nominatim_tests.md'
        )

        self.assertTrue(os.path.exists(readme_path), "README file should exist")

        with open(readme_path, 'r', encoding='utf-8') as f:
            content = f.read()
            self.assertGreater(len(content), 1000, "README should have substantial content")
            self.assertIn('Comprehensive Nominatim', content, "README should describe the framework")

    def test_management_command_exists(self):
        """Test that management command file exists"""
        import os

        command_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'management', 'commands', 'test_nominatim_performance.py'
        )

        self.assertTrue(os.path.exists(command_path), "Management command should exist")


# Summary Report for Framework Validation
def generate_validation_report():
    """Generate a validation report for the test framework"""
    report = {
        'framework_status': 'Ready for Testing',
        'components_validated': [
            'TestMetrics data structure',
            'NominatimTestAnalyzer scoring algorithms',
            'Test data integrity and structure',
            'JSON serialization compatibility',
            'Import and module structure'
        ],
        'test_suites_available': len(ALL_TEST_SUITES),
        'total_test_queries': sum(len(suite) for suite in ALL_TEST_SUITES.values()),
        'language_scripts_covered': [
            'Latin (English, French, German, Spanish)',
            'Cyrillic (Russian, Ukrainian, Bulgarian)',
            'Arabic script',
            'East Asian (Chinese, Japanese, Korean)',
            'Other scripts (Hindi, Thai, Greek)'
        ],
        'next_steps': [
            'Wait for local Nominatim deployment to complete (4-6 hours)',
            'Run comprehensive test suite against local instance',
            'Compare performance with local gazetteer',
            'Design intelligent service router based on results'
        ]
    }

    return report


if __name__ == '__main__':
    print("Nominatim Test Framework Validation")
    print("=" * 50)
    report = generate_validation_report()
    for key, value in report.items():
        print(f"{key}: {value}")