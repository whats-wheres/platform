"""
Comprehensive Nominatim Performance & Accuracy Test Suite

This module provides comprehensive testing of Nominatim geocoding service
across multiple dimensions: speed, accuracy, language support, and global coverage.
"""

import time
import json
import logging
import statistics
import threading
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict
from urllib.parse import urljoin
import requests
from django.test import TestCase
from django.conf import settings

logger = logging.getLogger(__name__)


@dataclass
class TestMetrics:
    """Comprehensive metrics for a single test query"""
    query: str
    response_time_ms: float
    results_count: int
    accuracy_score: float  # 0-1 based on expected vs actual
    confidence_score: float  # From Nominatim importance field
    completeness_score: float  # Address completeness (0-1)
    language_support_score: float  # Unicode/script handling (0-1)
    geographic_precision: float  # Coordinate accuracy if known
    expected_country: Optional[str] = None
    actual_country: Optional[str] = None
    expected_type: Optional[str] = None
    actual_type: Optional[str] = None
    error_message: Optional[str] = None
    raw_response: Optional[Dict] = None


@dataclass
class TestSuiteResults:
    """Aggregated results for a test suite"""
    suite_name: str
    total_queries: int
    successful_queries: int
    failed_queries: int
    avg_response_time_ms: float
    median_response_time_ms: float
    p95_response_time_ms: float
    avg_accuracy_score: float
    avg_confidence_score: float
    avg_completeness_score: float
    language_support_rate: float
    test_duration_seconds: float
    individual_results: List[TestMetrics]


class NominatimTestClient:
    """Enhanced Nominatim client for comprehensive testing"""

    def __init__(self, base_url: str = None, request_timeout: int = 30):
        self.base_url = base_url or getattr(settings, 'NOMINATIM_BASE_URL', 'http://nominatim:8080')
        self.request_timeout = request_timeout
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'GISDataPlatform-TestSuite/1.0 (+https://github.com/your-org/gis-data-platform)'
        })

    def geocode(self, query: str, **kwargs) -> Tuple[Dict, float]:
        """
        Perform geocoding with timing measurement

        Returns:
            Tuple of (response_data, response_time_ms)
        """
        start_time = time.time()

        try:
            params = {
                'q': query.strip(),
                'format': 'json',
                'limit': kwargs.get('limit', 5),
                'addressdetails': 1,
                'extratags': 1,
                'namedetails': 1,
            }

            # Add optional parameters
            if kwargs.get('country_code'):
                params['countrycodes'] = kwargs['country_code']
            if kwargs.get('bbox'):
                params['viewbox'] = ','.join(map(str, kwargs['bbox']))
                params['bounded'] = 1
            if kwargs.get('language'):
                params['accept-language'] = kwargs['language']

            url = urljoin(self.base_url, '/search')
            response = self.session.get(url, params=params, timeout=self.request_timeout)
            response.raise_for_status()

            response_time_ms = (time.time() - start_time) * 1000
            return response.json(), response_time_ms

        except Exception as e:
            response_time_ms = (time.time() - start_time) * 1000
            logger.error(f"Geocoding failed for query '{query}': {e}")
            return {'error': str(e)}, response_time_ms


class NominatimTestAnalyzer:
    """Advanced analysis tools for test results"""

    @staticmethod
    def calculate_accuracy_score(expected: Dict, actual: List[Dict]) -> float:
        """
        Calculate accuracy score based on expected vs actual results

        Args:
            expected: Expected result attributes
            actual: List of actual results from Nominatim

        Returns:
            Accuracy score from 0.0 to 1.0
        """
        if not actual or 'error' in actual[0]:
            return 0.0

        best_result = actual[0]  # Nominatim returns results sorted by relevance
        score = 0.0

        # Country match (40% of score)
        if expected.get('expected_country'):
            actual_country = best_result.get('address', {}).get('country_code', '').upper()
            if actual_country == expected['expected_country'].upper():
                score += 0.4

        # Location type match (30% of score)
        if expected.get('expected_type'):
            actual_type = best_result.get('type', '') or best_result.get('class', '')
            expected_type = expected['expected_type'].lower()
            actual_type = actual_type.lower()

            # Flexible type matching
            type_matches = [
                (expected_type, actual_type),
                ('city' in expected_type, any(t in actual_type for t in ['city', 'town', 'village'])),
                ('address' in expected_type, any(t in actual_type for t in ['house', 'building', 'address'])),
                ('amenity' in expected_type, 'amenity' in actual_type),
            ]

            if any(match[0] and match[1] for match in type_matches):
                score += 0.3

        # Coordinate presence (20% of score)
        if best_result.get('lat') and best_result.get('lon'):
            score += 0.2

        # Name similarity (10% of score)
        if expected.get('latin_equivalent'):
            actual_name = best_result.get('display_name', '').lower()
            expected_name = expected['latin_equivalent'].lower()
            if expected_name in actual_name or actual_name.startswith(expected_name):
                score += 0.1

        return min(score, 1.0)

    @staticmethod
    def calculate_completeness_score(result: Dict) -> float:
        """Calculate address completeness score"""
        if not result or 'error' in result:
            return 0.0

        address = result.get('address', {})
        components = [
            'house_number', 'road', 'city', 'town', 'village',
            'state', 'country', 'postcode', 'county'
        ]

        present_components = sum(1 for comp in components if address.get(comp))
        return present_components / len(components)

    @staticmethod
    def calculate_language_support_score(query: str, result: Dict) -> float:
        """Calculate language/script support score"""
        if not result or 'error' in result:
            return 0.0

        # Check if query contains non-Latin characters
        has_non_latin = any(ord(char) > 127 for char in query)
        if not has_non_latin:
            return 1.0  # Latin queries always supported

        # Check if result properly handled non-Latin query
        display_name = result.get('display_name', '')
        name_details = result.get('namedetails', {})

        # Score based on presence of original script or proper transliteration
        if query in display_name or any(query in str(v) for v in name_details.values()):
            return 1.0
        elif display_name and len(display_name) > 0:
            return 0.7  # Partial support - returned something meaningful
        else:
            return 0.0


class NominatimComprehensiveTestSuite:
    """Main test suite runner for comprehensive Nominatim testing"""

    def __init__(self, base_url: str = None):
        self.client = NominatimTestClient(base_url)
        self.analyzer = NominatimTestAnalyzer()
        self.results: List[TestSuiteResults] = []

    def run_test_query(self, query: str, expected: Dict) -> TestMetrics:
        """Execute a single test query and collect metrics"""
        try:
            # Perform geocoding with timing
            response_data, response_time = self.client.geocode(
                query,
                limit=expected.get('limit', 5),
                country_code=expected.get('country_filter')
            )

            # Handle error responses
            if 'error' in response_data:
                return TestMetrics(
                    query=query,
                    response_time_ms=response_time,
                    results_count=0,
                    accuracy_score=0.0,
                    confidence_score=0.0,
                    completeness_score=0.0,
                    language_support_score=0.0,
                    geographic_precision=0.0,
                    error_message=response_data['error'],
                    raw_response=response_data
                )

            # Calculate metrics for successful response
            results_count = len(response_data) if isinstance(response_data, list) else 0
            best_result = response_data[0] if results_count > 0 else {}

            accuracy_score = self.analyzer.calculate_accuracy_score(expected, response_data)
            completeness_score = self.analyzer.calculate_completeness_score(best_result)
            language_support_score = self.analyzer.calculate_language_support_score(query, best_result)

            # Extract confidence score (Nominatim importance field)
            confidence_score = float(best_result.get('importance', 0.0))

            # Calculate geographic precision based on place_rank
            place_rank = best_result.get('place_rank', 30)
            geographic_precision = max(0.0, 1.0 - (place_rank / 30.0))  # Lower rank = higher precision

            return TestMetrics(
                query=query,
                response_time_ms=response_time,
                results_count=results_count,
                accuracy_score=accuracy_score,
                confidence_score=confidence_score,
                completeness_score=completeness_score,
                language_support_score=language_support_score,
                geographic_precision=geographic_precision,
                expected_country=expected.get('expected_country'),
                actual_country=best_result.get('address', {}).get('country_code', '').upper() if best_result else None,
                expected_type=expected.get('expected_type'),
                actual_type=best_result.get('type') if best_result else None,
                raw_response=response_data
            )

        except Exception as e:
            logger.error(f"Test query failed: {query} - {e}")
            return TestMetrics(
                query=query,
                response_time_ms=0.0,
                results_count=0,
                accuracy_score=0.0,
                confidence_score=0.0,
                completeness_score=0.0,
                language_support_score=0.0,
                geographic_precision=0.0,
                error_message=str(e)
            )

    def run_test_suite(self, suite_name: str, test_data: Dict[str, Dict]) -> TestSuiteResults:
        """Run a complete test suite and return aggregated results"""
        logger.info(f"Starting test suite: {suite_name}")
        start_time = time.time()

        individual_results = []

        for query, expected in test_data.items():
            logger.info(f"Testing query: {query}")
            result = self.run_test_query(query, expected)
            individual_results.append(result)

            # Small delay to be respectful of service
            time.sleep(0.1)

        # Calculate aggregate metrics
        successful_results = [r for r in individual_results if not r.error_message]
        failed_results = [r for r in individual_results if r.error_message]

        response_times = [r.response_time_ms for r in successful_results]
        accuracy_scores = [r.accuracy_score for r in individual_results]
        confidence_scores = [r.confidence_score for r in successful_results]
        completeness_scores = [r.completeness_score for r in successful_results]
        language_scores = [r.language_support_score for r in individual_results]

        suite_results = TestSuiteResults(
            suite_name=suite_name,
            total_queries=len(individual_results),
            successful_queries=len(successful_results),
            failed_queries=len(failed_results),
            avg_response_time_ms=statistics.mean(response_times) if response_times else 0.0,
            median_response_time_ms=statistics.median(response_times) if response_times else 0.0,
            p95_response_time_ms=statistics.quantiles(response_times, n=20)[18] if len(response_times) > 10 else 0.0,
            avg_accuracy_score=statistics.mean(accuracy_scores),
            avg_confidence_score=statistics.mean(confidence_scores) if confidence_scores else 0.0,
            avg_completeness_score=statistics.mean(completeness_scores) if completeness_scores else 0.0,
            language_support_rate=statistics.mean(language_scores),
            test_duration_seconds=time.time() - start_time,
            individual_results=individual_results
        )

        self.results.append(suite_results)
        logger.info(f"Completed test suite: {suite_name} - {len(successful_results)}/{len(individual_results)} successful")

        return suite_results

    def run_concurrent_test(self, test_data: Dict[str, Dict], max_workers: int = 10) -> TestSuiteResults:
        """Run tests concurrently to measure load performance"""
        logger.info(f"Starting concurrent test with {max_workers} workers")
        start_time = time.time()

        individual_results = []

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all queries
            future_to_query = {
                executor.submit(self.run_test_query, query, expected): (query, expected)
                for query, expected in test_data.items()
            }

            # Collect results as they complete
            for future in as_completed(future_to_query):
                query, expected = future_to_query[future]
                try:
                    result = future.result()
                    individual_results.append(result)
                except Exception as e:
                    logger.error(f"Concurrent test failed for {query}: {e}")
                    individual_results.append(TestMetrics(
                        query=query,
                        response_time_ms=0.0,
                        results_count=0,
                        accuracy_score=0.0,
                        confidence_score=0.0,
                        completeness_score=0.0,
                        language_support_score=0.0,
                        geographic_precision=0.0,
                        error_message=str(e)
                    ))

        # Calculate concurrent performance metrics
        successful_results = [r for r in individual_results if not r.error_message]

        return TestSuiteResults(
            suite_name=f"Concurrent Test ({max_workers} workers)",
            total_queries=len(individual_results),
            successful_queries=len(successful_results),
            failed_queries=len(individual_results) - len(successful_results),
            avg_response_time_ms=statistics.mean([r.response_time_ms for r in successful_results]) if successful_results else 0.0,
            median_response_time_ms=statistics.median([r.response_time_ms for r in successful_results]) if successful_results else 0.0,
            p95_response_time_ms=statistics.quantiles([r.response_time_ms for r in successful_results], n=20)[18] if len(successful_results) > 10 else 0.0,
            avg_accuracy_score=statistics.mean([r.accuracy_score for r in individual_results]),
            avg_confidence_score=statistics.mean([r.confidence_score for r in successful_results]) if successful_results else 0.0,
            avg_completeness_score=statistics.mean([r.completeness_score for r in successful_results]) if successful_results else 0.0,
            language_support_rate=statistics.mean([r.language_support_score for r in individual_results]),
            test_duration_seconds=time.time() - start_time,
            individual_results=individual_results
        )

    def generate_report(self, output_file: str = None) -> str:
        """Generate comprehensive test report"""
        if not self.results:
            return "No test results available"

        report_lines = [
            "# Comprehensive Nominatim Test Report",
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Total Test Suites: {len(self.results)}",
            ""
        ]

        for suite_result in self.results:
            report_lines.extend([
                f"## {suite_result.suite_name}",
                f"- **Total Queries**: {suite_result.total_queries}",
                f"- **Success Rate**: {suite_result.successful_queries}/{suite_result.total_queries} ({suite_result.successful_queries/suite_result.total_queries*100:.1f}%)",
                f"- **Average Response Time**: {suite_result.avg_response_time_ms:.1f}ms",
                f"- **Median Response Time**: {suite_result.median_response_time_ms:.1f}ms",
                f"- **95th Percentile**: {suite_result.p95_response_time_ms:.1f}ms",
                f"- **Average Accuracy**: {suite_result.avg_accuracy_score:.2f}",
                f"- **Average Confidence**: {suite_result.avg_confidence_score:.2f}",
                f"- **Address Completeness**: {suite_result.avg_completeness_score:.2f}",
                f"- **Language Support**: {suite_result.language_support_rate:.2f}",
                f"- **Test Duration**: {suite_result.test_duration_seconds:.1f}s",
                ""
            ])

            # Add details for failed queries
            failed_queries = [r for r in suite_result.individual_results if r.error_message]
            if failed_queries:
                report_lines.extend([
                    "### Failed Queries:",
                    ""
                ])
                for failed in failed_queries[:10]:  # Show first 10 failures
                    report_lines.append(f"- `{failed.query}`: {failed.error_message}")
                report_lines.append("")

        report_content = "\n".join(report_lines)

        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(report_content)

        return report_content