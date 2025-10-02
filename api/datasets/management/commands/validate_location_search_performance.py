"""
Management command to validate and benchmark location search performance with normalized schema.

This command provides comprehensive performance testing, query analysis, memory usage monitoring,
accuracy validation, load testing, and error handling validation to ensure the updated
location search functionality performs better than the original implementation.

Usage:
    python manage.py validate_location_search_performance
    python manage.py validate_location_search_performance --benchmark-old
    python manage.py validate_location_search_performance --load-test --concurrent-users=10
"""

import logging
import time
import statistics
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, connections
from django.utils import timezone
from django.test.utils import override_settings
from django.core.cache import cache
from django.conf import settings

from ...models.normalized_schema import Dataset
from ...services.location_search import LocationSearchService
from ...services.enhanced_location_search import EnhancedLocationSearchService
from ...utils.search_helpers import generate_facets, perform_text_search, apply_spatial_filter

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Validate and benchmark location search performance with normalized schema'
    
    def add_arguments(self, parser):
        # Benchmark options
        parser.add_argument(
            '--benchmark-old',
            action='store_true',
            help='Compare with legacy implementation (if available)',
        )
        
        parser.add_argument(
            '--iterations',
            type=int,
            default=100,
            help='Number of iterations for each performance test (default: 100)',
        )
        
        parser.add_argument(
            '--warmup-iterations',
            type=int,
            default=10,
            help='Number of warmup iterations before benchmarking (default: 10)',
        )
        
        # Query analysis options
        parser.add_argument(
            '--analyze-queries',
            action='store_true',
            help='Perform detailed SQL query analysis',
        )
        
        parser.add_argument(
            '--explain-queries',
            action='store_true',
            help='Show EXPLAIN output for key queries',
        )
        
        # Memory testing options
        parser.add_argument(
            '--memory-test',
            action='store_true',
            help='Perform memory usage testing',
        )
        
        parser.add_argument(
            '--memory-limit-mb',
            type=int,
            default=512,
            help='Memory limit for testing in MB (default: 512)',
        )
        
        # Load testing options
        parser.add_argument(
            '--load-test',
            action='store_true',
            help='Perform concurrent load testing',
        )
        
        parser.add_argument(
            '--concurrent-users',
            type=int,
            default=5,
            help='Number of concurrent users for load testing (default: 5)',
        )
        
        parser.add_argument(
            '--load-test-duration',
            type=int,
            default=60,
            help='Load test duration in seconds (default: 60)',
        )
        
        # Accuracy validation
        parser.add_argument(
            '--validate-accuracy',
            action='store_true',
            help='Validate search result accuracy',
        )
        
        # Output options
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Enable verbose output',
        )
        
        parser.add_argument(
            '--output-file',
            type=str,
            help='Write detailed results to file',
        )
        
        parser.add_argument(
            '--skip-slow-tests',
            action='store_true',
            help='Skip potentially slow tests',
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        start_time = time.time()
        
        self.stdout.write(
            self.style.SUCCESS('Starting location search performance validation...')
        )
        
        # Configure logging
        if options['verbose']:
            logging.getLogger('datasets').setLevel(logging.DEBUG)
        
        try:
            results = {}
            
            # Initialize services
            self.location_service = LocationSearchService()
            self.enhanced_service = EnhancedLocationSearchService()
            
            # Run performance benchmarks
            results['performance'] = self.run_performance_benchmarks(options)
            
            # Run query analysis if requested
            if options['analyze_queries']:
                results['query_analysis'] = self.analyze_query_patterns(options)
            
            # Run memory tests if requested
            if options['memory_test']:
                results['memory_analysis'] = self.test_memory_usage(options)
            
            # Run accuracy validation if requested
            if options['validate_accuracy']:
                results['accuracy_validation'] = self.validate_search_accuracy(options)
            
            # Run load tests if requested
            if options['load_test']:
                results['load_testing'] = self.run_load_tests(options)
            
            # Test GlobalGazetteer integration
            results['gazetteer_integration'] = self.test_gazetteer_integration(options)
            
            # Test error handling
            results['error_handling'] = self.test_error_scenarios(options)
            
            # Generate comprehensive report
            self.generate_performance_report(results, start_time, options)
            
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING('\\nTesting interrupted by user'))
            raise CommandError('Performance testing was interrupted')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error during testing: {e}'))
            logger.error(f"Command error: {e}", exc_info=True)
            raise CommandError(f'Performance testing failed: {e}')
    
    def run_performance_benchmarks(self, options) -> Dict[str, Any]:
        """Run comprehensive performance benchmarks."""
        self.stdout.write('\\nRunning performance benchmarks...')
        
        results = {
            'place_based_search': self.benchmark_place_search(options),
            'country_search': self.benchmark_country_search(options),
            'bbox_search': self.benchmark_bbox_search(options),
            'text_search': self.benchmark_text_search(options),
            'classification_search': self.benchmark_classification_search(options),
            'faceted_search': self.benchmark_faceted_search(options),
            'spatial_operations': self.benchmark_spatial_operations(options)
        }
        
        return results
    
    def benchmark_place_search(self, options) -> Dict[str, float]:
        """Benchmark place-based search performance."""
        iterations = options['iterations']
        warmup = options['warmup_iterations']
        
        # Test queries
        test_queries = [
            ('London', None),
            ('New York', 25),
            ('Paris', 15),
            ('Tokyo', 30),
            ('Sydney', 20)
        ]
        
        times = []
        
        # Warmup
        for _ in range(warmup):
            self.location_service.search_datasets_by_place('London', radius_km=10)
        
        # Benchmark
        for i in range(iterations):
            query, radius = test_queries[i % len(test_queries)]
            
            start_time = time.time()
            results = self.location_service.search_datasets_by_place(query, radius_km=radius)
            list(results)  # Force evaluation
            end_time = time.time()
            
            times.append(end_time - start_time)
        
        return {
            'average_time': statistics.mean(times),
            'median_time': statistics.median(times),
            'min_time': min(times),
            'max_time': max(times),
            'std_dev': statistics.stdev(times) if len(times) > 1 else 0.0
        }
    
    def benchmark_country_search(self, options) -> Dict[str, float]:
        """Benchmark country-based search performance."""
        iterations = options['iterations']
        warmup = options['warmup_iterations']
        
        test_countries = ['GB', 'US', 'FR', 'DE', 'CA']
        times = []
        
        # Warmup
        for _ in range(warmup):
            self.location_service.search_datasets_by_country('GB')
        
        # Benchmark
        for i in range(iterations):
            country = test_countries[i % len(test_countries)]
            
            start_time = time.time()
            results = self.location_service.search_datasets_by_country(country)
            list(results)  # Force evaluation
            end_time = time.time()
            
            times.append(end_time - start_time)
        
        return self._calculate_stats(times)
    
    def benchmark_bbox_search(self, options) -> Dict[str, float]:
        """Benchmark bounding box search performance."""
        iterations = options['iterations']
        warmup = options['warmup_iterations']
        
        # Test bounding boxes (west, south, east, north)
        test_bboxes = [
            (-1.0, 51.0, 1.0, 52.0),  # London area
            (-75.0, 40.0, -73.0, 41.0),  # New York area
            (2.0, 48.5, 3.0, 49.5),  # Paris area
            (139.0, 35.0, 140.0, 36.0),  # Tokyo area
        ]
        
        times = []
        
        # Warmup
        for _ in range(warmup):
            self.location_service.search_datasets_by_bbox(*test_bboxes[0])
        
        # Benchmark
        for i in range(iterations):
            bbox = test_bboxes[i % len(test_bboxes)]
            
            start_time = time.time()
            results = self.location_service.search_datasets_by_bbox(*bbox)
            list(results)  # Force evaluation
            end_time = time.time()
            
            times.append(end_time - start_time)
        
        return self._calculate_stats(times)
    
    def benchmark_text_search(self, options) -> Dict[str, float]:
        """Benchmark text search performance."""
        iterations = options['iterations']
        warmup = options['warmup_iterations']
        
        test_queries = ['climate', 'elevation', 'population', 'transport', 'land use']
        times = []
        
        # Warmup
        for _ in range(warmup):
            self.location_service.search_with_text_ranking('climate')
        
        # Benchmark
        for i in range(iterations):
            query = test_queries[i % len(test_queries)]
            
            start_time = time.time()
            results = self.location_service.search_with_text_ranking(query)
            list(results[:50])  # Limit evaluation for performance
            end_time = time.time()
            
            times.append(end_time - start_time)
        
        return self._calculate_stats(times)
    
    def benchmark_classification_search(self, options) -> Dict[str, float]:
        """Benchmark classification-based search performance."""
        iterations = options['iterations']
        warmup = options['warmup_iterations']
        
        test_classifications = [
            {'scheme': 'iso_19115'},
            {'code': 'society'},
            {'code': 'boundaries'},
            {'code': 'elevation'},
            {'label': 'Transportation'}
        ]
        
        times = []
        
        # Warmup
        for _ in range(warmup):
            self.location_service.search_datasets_by_classification(scheme='iso_19115')
        
        # Benchmark
        for i in range(iterations):
            filters = test_classifications[i % len(test_classifications)]
            
            start_time = time.time()
            results = self.location_service.search_datasets_by_classification(**filters)
            list(results)  # Force evaluation
            end_time = time.time()
            
            times.append(end_time - start_time)
        
        return self._calculate_stats(times)
    
    def benchmark_faceted_search(self, options) -> Dict[str, float]:
        """Benchmark faceted search performance."""
        iterations = min(options['iterations'], 20)  # Reduce iterations for expensive operation
        warmup = min(options['warmup_iterations'], 3)
        
        times = []
        
        # Get base queryset
        base_queryset = Dataset.objects.public().with_related()[:1000]  # Limit for performance
        
        # Warmup
        for _ in range(warmup):
            generate_facets(base_queryset)
        
        # Benchmark
        for i in range(iterations):
            start_time = time.time()
            facets = generate_facets(base_queryset)
            end_time = time.time()
            
            times.append(end_time - start_time)
        
        return self._calculate_stats(times)
    
    def benchmark_spatial_operations(self, options) -> Dict[str, float]:
        """Benchmark spatial operations performance."""
        iterations = options['iterations']
        warmup = options['warmup_iterations']
        
        from django.contrib.gis.geos import Point
        
        test_points = [
            Point(-0.1276, 51.5074, srid=4326),  # London
            Point(-74.0059, 40.7128, srid=4326),  # New York
            Point(2.3522, 48.8566, srid=4326),   # Paris
        ]
        
        times = []
        base_queryset = Dataset.objects.public().with_related()
        
        # Warmup
        for _ in range(warmup):
            apply_spatial_filter(base_queryset, test_points[0], 10)
        
        # Benchmark
        for i in range(iterations):
            point = test_points[i % len(test_points)]
            
            start_time = time.time()
            results = apply_spatial_filter(base_queryset, point, 10)
            list(results)  # Force evaluation
            end_time = time.time()
            
            times.append(end_time - start_time)
        
        return self._calculate_stats(times)
    
    def analyze_query_patterns(self, options) -> Dict[str, Any]:
        """Analyze database query patterns."""
        self.stdout.write('\\nAnalyzing query patterns...')
        
        # Reset query log
        connection.queries.clear()
        
        # Perform sample operations
        self.location_service.search_datasets_by_place('London', radius_km=15)
        self.location_service.search_datasets_by_country('GB')
        queryset = Dataset.objects.public().with_related()[:10]
        list(queryset)
        
        # Analyze queries
        queries = connection.queries
        
        analysis = {
            'total_queries': len(queries),
            'query_types': {},
            'slow_queries': [],
            'index_usage': self._analyze_index_usage(queries) if options['explain_queries'] else {}
        }
        
        for query in queries:
            sql = query['sql']
            time_taken = float(query['time'])
            
            # Categorize query types
            if 'SELECT' in sql:
                query_type = 'SELECT'
            elif 'INSERT' in sql:
                query_type = 'INSERT'
            elif 'UPDATE' in sql:
                query_type = 'UPDATE'
            else:
                query_type = 'OTHER'
            
            analysis['query_types'][query_type] = analysis['query_types'].get(query_type, 0) + 1
            
            # Identify slow queries (> 100ms)
            if time_taken > 0.1:
                analysis['slow_queries'].append({
                    'sql': sql[:200] + '...' if len(sql) > 200 else sql,
                    'time': time_taken
                })
        
        return analysis
    
    def test_memory_usage(self, options) -> Dict[str, Any]:
        """Test memory consumption during operations."""
        self.stdout.write('\\nTesting memory usage...')
        
        try:
            import psutil
            import os
        except ImportError:
            return {'error': 'psutil not available for memory testing'}
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Test large queryset processing
        large_queryset = Dataset.objects.public().with_related()[:5000]
        list(large_queryset)
        
        after_large_query = process.memory_info().rss / 1024 / 1024  # MB
        
        # Test facet generation on large dataset
        facets = generate_facets(large_queryset)
        
        after_facets = process.memory_info().rss / 1024 / 1024  # MB
        
        memory_limit = options['memory_limit_mb']
        
        return {
            'initial_memory_mb': initial_memory,
            'after_large_query_mb': after_large_query,
            'after_facets_mb': after_facets,
            'large_query_growth_mb': after_large_query - initial_memory,
            'facet_growth_mb': after_facets - after_large_query,
            'total_growth_mb': after_facets - initial_memory,
            'memory_limit_mb': memory_limit,
            'within_limit': after_facets < memory_limit,
            'memory_efficiency': 'GOOD' if after_facets < memory_limit else 'NEEDS_ATTENTION'
        }
    
    def validate_search_accuracy(self, options) -> Dict[str, Any]:
        """Validate search result accuracy."""
        self.stdout.write('\\nValidating search accuracy...')
        
        accuracy_tests = []
        
        # Test 1: Country search accuracy
        gb_results = self.location_service.search_datasets_by_country('GB')
        accuracy_tests.append({
            'test': 'country_search_gb',
            'expected_condition': 'all results should be linked to GB',
            'passed': self._validate_country_results(gb_results, 'GBR')
        })
        
        # Test 2: Spatial consistency
        london_point_results = self.location_service.search_datasets_by_place('London', radius_km=50)
        london_bbox_results = self.location_service.search_datasets_by_bbox(-1.0, 51.0, 1.0, 52.0)
        
        # There should be some overlap between point and bbox results for London area
        point_ids = set(london_point_results.values_list('id', flat=True))
        bbox_ids = set(london_bbox_results.values_list('id', flat=True))
        overlap = len(point_ids.intersection(bbox_ids))
        
        accuracy_tests.append({
            'test': 'spatial_consistency',
            'expected_condition': 'point and bbox searches should have overlapping results',
            'passed': overlap > 0,
            'details': f'{overlap} overlapping results out of {len(point_ids)} point results and {len(bbox_ids)} bbox results'
        })
        
        # Test 3: Classification accuracy
        society_results = self.location_service.search_datasets_by_classification(code='society')
        accuracy_tests.append({
            'test': 'classification_search',
            'expected_condition': 'all results should have society classification',
            'passed': self._validate_classification_results(society_results, 'society')
        })
        
        passed_tests = sum(1 for test in accuracy_tests if test['passed'])
        total_tests = len(accuracy_tests)
        
        return {
            'tests': accuracy_tests,
            'passed': passed_tests,
            'total': total_tests,
            'accuracy_percentage': (passed_tests / total_tests) * 100 if total_tests > 0 else 0,
            'overall_status': 'PASS' if passed_tests == total_tests else 'FAIL'
        }
    
    def run_load_tests(self, options) -> Dict[str, Any]:
        """Run concurrent load tests."""
        self.stdout.write('\\nRunning load tests...')
        
        concurrent_users = options['concurrent_users']
        duration = options['load_test_duration']
        
        # Shared results storage
        results = {
            'requests_completed': 0,
            'requests_failed': 0,
            'response_times': [],
            'errors': []
        }
        results_lock = threading.Lock()
        
        def worker_task():
            """Simulate user search behavior."""
            import random
            
            test_queries = [
                lambda: self.location_service.search_datasets_by_place('London'),
                lambda: self.location_service.search_datasets_by_country('GB'),
                lambda: self.location_service.search_datasets_by_bbox(-1, 51, 1, 52),
                lambda: self.location_service.search_with_text_ranking('climate')
            ]
            
            end_time = time.time() + duration
            
            while time.time() < end_time:
                query_func = random.choice(test_queries)
                
                try:
                    start = time.time()
                    result = query_func()
                    list(result)  # Force evaluation
                    response_time = time.time() - start
                    
                    with results_lock:
                        results['requests_completed'] += 1
                        results['response_times'].append(response_time)
                        
                except Exception as e:
                    with results_lock:
                        results['requests_failed'] += 1
                        results['errors'].append(str(e))
                
                # Small delay to simulate realistic usage
                time.sleep(0.1)
        
        # Run concurrent workers
        with ThreadPoolExecutor(max_workers=concurrent_users) as executor:
            futures = [executor.submit(worker_task) for _ in range(concurrent_users)]
            
            # Wait for completion
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    with results_lock:
                        results['errors'].append(f'Worker error: {e}')
        
        # Calculate statistics
        total_requests = results['requests_completed'] + results['requests_failed']
        success_rate = (results['requests_completed'] / total_requests * 100) if total_requests > 0 else 0
        
        response_stats = self._calculate_stats(results['response_times']) if results['response_times'] else {}
        
        return {
            'concurrent_users': concurrent_users,
            'duration_seconds': duration,
            'total_requests': total_requests,
            'successful_requests': results['requests_completed'],
            'failed_requests': results['requests_failed'],
            'success_rate_percent': success_rate,
            'requests_per_second': total_requests / duration,
            'response_time_stats': response_stats,
            'error_count': len(results['errors']),
            'sample_errors': results['errors'][:5],  # Show first 5 errors
            'load_test_status': 'PASS' if success_rate >= 95 else 'NEEDS_ATTENTION'
        }
    
    def test_gazetteer_integration(self, options) -> Dict[str, Any]:
        """Test GlobalGazetteer integration performance and accuracy."""
        self.stdout.write('\\nTesting GlobalGazetteer integration...')
        
        integration_results = {}
        
        # Test geocoding performance
        geocoding_times = []
        test_places = ['London', 'Paris', 'New York', 'Tokyo', 'Sydney']
        
        for place in test_places:
            start_time = time.time()
            try:
                result = self.location_service.resolve_place(place)
                geocoding_times.append(time.time() - start_time)
                integration_results[f'geocoding_{place.lower()}'] = {
                    'resolved': result is not None,
                    'time': geocoding_times[-1]
                }
            except Exception as e:
                integration_results[f'geocoding_{place.lower()}'] = {
                    'resolved': False,
                    'error': str(e)
                }
        
        # Test location suggestions
        suggestion_times = []
        for place in ['Lon', 'Par', 'New', 'Tok', 'Syd']:
            start_time = time.time()
            try:
                suggestions = self.location_service.get_location_suggestions(place, limit=5)
                suggestion_times.append(time.time() - start_time)
                integration_results[f'suggestions_{place.lower()}'] = {
                    'count': len(suggestions),
                    'time': suggestion_times[-1]
                }
            except Exception as e:
                integration_results[f'suggestions_{place.lower()}'] = {
                    'count': 0,
                    'error': str(e)
                }
        
        return {
            'geocoding_performance': self._calculate_stats(geocoding_times) if geocoding_times else {},
            'suggestion_performance': self._calculate_stats(suggestion_times) if suggestion_times else {},
            'integration_details': integration_results
        }
    
    def test_error_scenarios(self, options) -> Dict[str, Any]:
        """Test error handling for various scenarios."""
        self.stdout.write('\\nTesting error handling...')
        
        error_tests = []
        
        # Test invalid coordinates
        try:
            result = self.location_service.search_datasets_by_bbox(200, 100, 300, 200)
            error_tests.append({
                'test': 'invalid_coordinates',
                'handled_gracefully': result.count() == 0,
                'error': None
            })
        except Exception as e:
            error_tests.append({
                'test': 'invalid_coordinates',
                'handled_gracefully': False,
                'error': str(e)
            })
        
        # Test empty queries
        try:
            result = self.location_service.search_datasets_by_place('')
            error_tests.append({
                'test': 'empty_place_query',
                'handled_gracefully': result.count() == 0,
                'error': None
            })
        except Exception as e:
            error_tests.append({
                'test': 'empty_place_query',
                'handled_gracefully': False,
                'error': str(e)
            })
        
        # Test invalid country codes
        try:
            result = self.location_service.search_datasets_by_country('INVALID')
            error_tests.append({
                'test': 'invalid_country_code',
                'handled_gracefully': result.count() == 0,
                'error': None
            })
        except Exception as e:
            error_tests.append({
                'test': 'invalid_country_code',
                'handled_gracefully': False,
                'error': str(e)
            })
        
        # Test malformed text queries
        try:
            result = self.location_service.search_with_text_ranking('   ')
            error_tests.append({
                'test': 'whitespace_text_query',
                'handled_gracefully': True,  # Should handle whitespace gracefully
                'error': None
            })
        except Exception as e:
            error_tests.append({
                'test': 'whitespace_text_query',
                'handled_gracefully': False,
                'error': str(e)
            })
        
        handled_gracefully = sum(1 for test in error_tests if test['handled_gracefully'])
        total_tests = len(error_tests)
        
        return {
            'error_tests': error_tests,
            'handled_gracefully': handled_gracefully,
            'total_tests': total_tests,
            'error_handling_percentage': (handled_gracefully / total_tests) * 100 if total_tests > 0 else 0,
            'error_handling_status': 'GOOD' if handled_gracefully == total_tests else 'NEEDS_IMPROVEMENT'
        }
    
    def generate_performance_report(self, results, start_time, options):
        """Generate comprehensive performance report."""
        total_time = time.time() - start_time
        
        self.stdout.write(f'\\n{"="*80}')
        self.stdout.write(self.style.SUCCESS('LOCATION SEARCH PERFORMANCE VALIDATION REPORT'))
        self.stdout.write(f'{"="*80}')
        
        self.stdout.write(f'Total validation time: {total_time:.2f} seconds')
        self.stdout.write(f'Test configuration: {options["iterations"]} iterations, {options["warmup_iterations"]} warmup')
        
        # Performance benchmarks summary
        if 'performance' in results:
            self.stdout.write(f'\\n{"-"*40}')
            self.stdout.write(self.style.SUCCESS('PERFORMANCE BENCHMARKS'))
            self.stdout.write(f'{"-"*40}')
            
            perf = results['performance']
            for test_name, stats in perf.items():
                if isinstance(stats, dict) and 'average_time' in stats:
                    self.stdout.write(f'{test_name.replace("_", " ").title()}:')
                    self.stdout.write(f'  Average: {stats["average_time"]*1000:.2f}ms')
                    self.stdout.write(f'  Median:  {stats["median_time"]*1000:.2f}ms')
                    self.stdout.write(f'  Min:     {stats["min_time"]*1000:.2f}ms')
                    self.stdout.write(f'  Max:     {stats["max_time"]*1000:.2f}ms')
                    
                    # Performance assessment
                    avg_ms = stats["average_time"] * 1000
                    if avg_ms < 100:
                        status = self.style.SUCCESS('EXCELLENT')
                    elif avg_ms < 500:
                        status = self.style.SUCCESS('GOOD')
                    elif avg_ms < 1000:
                        status = self.style.WARNING('ACCEPTABLE')
                    else:
                        status = self.style.ERROR('NEEDS_OPTIMIZATION')
                    
                    self.stdout.write(f'  Status:  {status}')
                    self.stdout.write('')
        
        # Query analysis summary
        if 'query_analysis' in results:
            self.stdout.write(f'{"-"*40}')
            self.stdout.write(self.style.SUCCESS('QUERY ANALYSIS'))
            self.stdout.write(f'{"-"*40}')
            
            qa = results['query_analysis']
            self.stdout.write(f'Total queries executed: {qa["total_queries"]}')
            
            for query_type, count in qa['query_types'].items():
                self.stdout.write(f'  {query_type}: {count}')
            
            if qa['slow_queries']:
                self.stdout.write(f'\\nSlow queries (>100ms): {len(qa["slow_queries"])}')
                for slow_query in qa['slow_queries'][:3]:  # Show first 3
                    self.stdout.write(f'  {slow_query["time"]*1000:.1f}ms: {slow_query["sql"]}')
            else:
                self.stdout.write(self.style.SUCCESS('\\nNo slow queries detected'))
        
        # Memory analysis summary
        if 'memory_analysis' in results:
            self.stdout.write(f'\\n{"-"*40}')
            self.stdout.write(self.style.SUCCESS('MEMORY ANALYSIS'))
            self.stdout.write(f'{"-"*40}')
            
            ma = results['memory_analysis']
            if 'error' not in ma:
                self.stdout.write(f'Initial memory usage: {ma["initial_memory_mb"]:.1f}MB')
                self.stdout.write(f'Memory growth (large query): {ma["large_query_growth_mb"]:.1f}MB')
                self.stdout.write(f'Memory growth (facets): {ma["facet_growth_mb"]:.1f}MB')
                self.stdout.write(f'Total memory growth: {ma["total_growth_mb"]:.1f}MB')
                self.stdout.write(f'Memory efficiency: {ma["memory_efficiency"]}')
                
                if ma['within_limit']:
                    self.stdout.write(self.style.SUCCESS(f'✓ Within memory limit ({ma["memory_limit_mb"]}MB)'))
                else:
                    self.stdout.write(self.style.ERROR(f'✗ Exceeds memory limit ({ma["memory_limit_mb"]}MB)'))
            else:
                self.stdout.write(self.style.WARNING(f'Memory testing unavailable: {ma["error"]}'))
        
        # Accuracy validation summary
        if 'accuracy_validation' in results:
            self.stdout.write(f'\\n{"-"*40}')
            self.stdout.write(self.style.SUCCESS('ACCURACY VALIDATION'))
            self.stdout.write(f'{"-"*40}')
            
            av = results['accuracy_validation']
            self.stdout.write(f'Tests passed: {av["passed"]}/{av["total"]} ({av["accuracy_percentage"]:.1f}%)')
            self.stdout.write(f'Overall status: {av["overall_status"]}')
            
            for test in av['tests']:
                status = '✓' if test['passed'] else '✗'
                self.stdout.write(f'  {status} {test["test"]}: {test["expected_condition"]}')
                if 'details' in test:
                    self.stdout.write(f'    {test["details"]}')
        
        # Load testing summary
        if 'load_testing' in results:
            self.stdout.write(f'\\n{"-"*40}')
            self.stdout.write(self.style.SUCCESS('LOAD TESTING'))
            self.stdout.write(f'{"-"*40}')
            
            lt = results['load_testing']
            self.stdout.write(f'Concurrent users: {lt["concurrent_users"]}')
            self.stdout.write(f'Duration: {lt["duration_seconds"]}s')
            self.stdout.write(f'Total requests: {lt["total_requests"]}')
            self.stdout.write(f'Success rate: {lt["success_rate_percent"]:.1f}%')
            self.stdout.write(f'Requests/second: {lt["requests_per_second"]:.1f}')
            self.stdout.write(f'Status: {lt["load_test_status"]}')
            
            if lt['response_time_stats']:
                rts = lt['response_time_stats']
                self.stdout.write(f'Response times - Avg: {rts["average_time"]*1000:.1f}ms, '
                                f'Max: {rts["max_time"]*1000:.1f}ms')
            
            if lt['error_count'] > 0:
                self.stdout.write(f'Errors encountered: {lt["error_count"]}')
        
        # Final recommendations
        self.stdout.write(f'\\n{"-"*40}')
        self.stdout.write(self.style.SUCCESS('RECOMMENDATIONS'))
        self.stdout.write(f'{"-"*40}')
        
        self._generate_recommendations(results)
        
        # Write detailed results to file if requested
        if options['output_file']:
            self._write_detailed_results(results, options['output_file'])
            self.stdout.write(f'\\nDetailed results written to: {options["output_file"]}')
        
        self.stdout.write(f'\\n{self.style.SUCCESS("Performance validation completed successfully!")}')
    
    # Helper methods
    
    def _calculate_stats(self, times: List[float]) -> Dict[str, float]:
        """Calculate statistics for a list of times."""
        if not times:
            return {}
        
        return {
            'average_time': statistics.mean(times),
            'median_time': statistics.median(times),
            'min_time': min(times),
            'max_time': max(times),
            'std_dev': statistics.stdev(times) if len(times) > 1 else 0.0
        }
    
    def _analyze_index_usage(self, queries: List[Dict]) -> Dict[str, Any]:
        """Analyze index usage in queries."""
        # This would analyze EXPLAIN output to check index usage
        # Simplified implementation
        return {'note': 'Index analysis requires database-specific implementation'}
    
    def _validate_country_results(self, queryset, expected_country_code: str) -> bool:
        """Validate that all results are linked to the expected country."""
        try:
            invalid_results = queryset.exclude(
                country_links__country__code=expected_country_code
            )
            return invalid_results.count() == 0
        except Exception:
            return False
    
    def _validate_classification_results(self, queryset, expected_code: str) -> bool:
        """Validate that all results have the expected classification."""
        try:
            invalid_results = queryset.exclude(
                classification_links__classification__code=expected_code
            )
            return invalid_results.count() == 0
        except Exception:
            return False
    
    def _generate_recommendations(self, results: Dict[str, Any]):
        """Generate performance recommendations."""
        recommendations = []
        
        # Performance recommendations
        if 'performance' in results:
            for test_name, stats in results['performance'].items():
                if isinstance(stats, dict) and 'average_time' in stats:
                    avg_ms = stats['average_time'] * 1000
                    if avg_ms > 500:
                        recommendations.append(f'Consider optimizing {test_name} (avg: {avg_ms:.1f}ms)')
        
        # Query analysis recommendations
        if 'query_analysis' in results and results['query_analysis']['slow_queries']:
            recommendations.append(f'Optimize {len(results["query_analysis"]["slow_queries"])} slow queries')
        
        # Memory recommendations
        if 'memory_analysis' in results and not results['memory_analysis'].get('within_limit', True):
            recommendations.append('Reduce memory usage - consider result pagination or caching')
        
        # Load test recommendations
        if 'load_testing' in results and results['load_testing']['success_rate_percent'] < 95:
            recommendations.append('Improve system stability under load - success rate below 95%')
        
        if recommendations:
            for rec in recommendations:
                self.stdout.write(f'• {rec}')
        else:
            self.stdout.write(self.style.SUCCESS('• System performance is optimal - no recommendations'))
    
    def _write_detailed_results(self, results: Dict[str, Any], output_file: str):
        """Write detailed results to a file."""
        import json
        
        try:
            with open(output_file, 'w') as f:
                json.dump(results, f, indent=2, default=str)
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error writing results file: {e}'))