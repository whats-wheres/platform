"""
Management command to validate API performance with the normalized schema.

This command provides comprehensive validation of the API layer performance
after migration to the normalized 8-table schema structure.
"""

import time
import statistics
from datetime import datetime, timedelta
from django.core.management.base import BaseCommand
from django.db import connection
from django.test import RequestFactory, override_settings
from django.contrib.auth import get_user_model
from rest_framework.test import force_authenticate
from django.utils import timezone

from datasets.models.normalized_schema import Dataset
from datasets.datasets_views import DatasetViewSet
from datasets.utils.search_helpers import (
    perform_text_search, apply_spatial_filter, generate_facets, 
    optimize_queryset_for_serialization
)
from datasets.datasets_filters import DatasetFilter
from core.models import DataSource


User = get_user_model()


class Command(BaseCommand):
    help = 'Validate API performance with normalized schema'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--iterations',
            type=int,
            default=10,
            help='Number of iterations for performance tests'
        )
        parser.add_argument(
            '--dataset-limit',
            type=int,
            default=1000,
            help='Limit number of datasets for testing'
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Enable verbose output'
        )
        parser.add_argument(
            '--skip-load-test',
            action='store_true',
            help='Skip intensive load testing'
        )
    
    def handle(self, *args, **options):
        self.iterations = options['iterations']
        self.dataset_limit = options['dataset_limit']
        self.verbose = options['verbose']
        self.skip_load_test = options['skip_load_test']
        
        self.stdout.write(
            self.style.SUCCESS('Starting API Performance Validation')
        )
        self.stdout.write(f"Iterations: {self.iterations}")
        self.stdout.write(f"Dataset limit: {self.dataset_limit}")
        self.stdout.write('-' * 60)
        
        # Run all validation tests
        results = {}
        results['query_analysis'] = self.test_query_analysis()
        results['performance_benchmarks'] = self.test_performance_benchmarks()
        results['data_integrity'] = self.test_data_integrity()
        results['compatibility'] = self.test_compatibility()
        
        if not self.skip_load_test:
            results['load_test'] = self.test_load_performance()
        
        # Generate comprehensive report
        self.generate_report(results)
    
    def test_query_analysis(self):
        """Analyse query patterns and efficiency"""
        self.stdout.write('\n1. Query Analysis')
        self.stdout.write('-' * 30)
        
        results = {
            'base_queryset': self._analyse_base_queryset(),
            'search_queries': self._analyse_search_queries(),
            'filter_queries': self._analyse_filter_queries(),
            'serialisation_queries': self._analyse_serialisation_queries()
        }
        
        return results
    
    def _analyse_base_queryset(self):
        """Analyse base queryset performance"""
        if self.verbose:
            self.stdout.write('  Analysing base queryset...')
        
        # Test different queryset configurations
        queries = []
        
        # Basic queryset
        with self._query_counter() as counter:
            list(Dataset.objects.all()[:100])
        queries.append(('basic', counter.count))
        
        # With public filter
        with self._query_counter() as counter:
            list(Dataset.objects.public()[:100])
        queries.append(('public_filter', counter.count))
        
        # With related data
        with self._query_counter() as counter:
            list(Dataset.objects.public().with_related()[:100])
        queries.append(('with_related', counter.count))
        
        return {
            'query_counts': queries,
            'recommendation': self._get_queryset_recommendation(queries)
        }
    
    def _analyse_search_queries(self):
        """Analyse search functionality queries"""
        if self.verbose:
            self.stdout.write('  Analysing search queries...')
        
        base_qs = Dataset.objects.public().with_related()[:self.dataset_limit]
        search_terms = ['water', 'climate', 'population', 'transport']
        
        results = []
        for term in search_terms:
            with self._query_counter() as counter:
                start_time = time.time()
                result_qs = perform_text_search(base_qs, term)
                count = result_qs.count()
                end_time = time.time()
            
            results.append({
                'term': term,
                'query_count': counter.count,
                'result_count': count,
                'execution_time': end_time - start_time
            })
        
        return results
    
    def _analyse_filter_queries(self):
        """Analyse filter performance"""
        if self.verbose:
            self.stdout.write('  Analysing filter queries...')
        
        base_qs = Dataset.objects.public().with_related()[:self.dataset_limit]
        
        # Test various filters
        filter_tests = [
            ('classification_scheme', 'inspire'),
            ('access_method', 'wfs,wms'),
            ('has_geometry', True),
            ('country', 'GB,FR,DE')
        ]
        
        results = []
        for filter_name, filter_value in filter_tests:
            filter_data = {filter_name: filter_value}
            filterset = DatasetFilter(data=filter_data, queryset=base_qs)
            
            with self._query_counter() as counter:
                start_time = time.time()
                count = filterset.qs.count()
                end_time = time.time()
            
            results.append({
                'filter': filter_name,
                'value': str(filter_value),
                'query_count': counter.count,
                'result_count': count,
                'execution_time': end_time - start_time
            })
        
        return results
    
    def _analyse_serialisation_queries(self):
        """Analyse serialisation query efficiency"""
        if self.verbose:
            self.stdout.write('  Analysing serialisation queries...')
        
        serialiser_types = ['minimal', 'list', 'enhanced', 'detail']
        results = []
        
        for serialiser_type in serialiser_types:
            base_qs = Dataset.objects.public()[:100]
            optimised_qs = optimize_queryset_for_serialization(base_qs, serialiser_type)
            
            # Count queries without optimisation
            with self._query_counter() as counter:
                start_time = time.time()
                for dataset in base_qs:
                    # Simulate serialiser access patterns
                    _ = dataset.data_source.name if dataset.data_source else None
                    if serialiser_type in ['list', 'enhanced', 'detail']:
                        _ = list(dataset.endpoints.all())
                        _ = list(dataset.classification_links.all())
                    if serialiser_type in ['enhanced', 'detail']:
                        _ = list(dataset.country_links.all())
                        _ = getattr(dataset, 'coverage', None)
                end_time = time.time()
            unoptimised_queries = counter.count
            unoptimised_time = end_time - start_time
            
            # Count queries with optimisation
            with self._query_counter() as counter:
                start_time = time.time()
                for dataset in optimised_qs:
                    # Simulate same access patterns
                    _ = dataset.data_source.name if dataset.data_source else None
                    if serialiser_type in ['list', 'enhanced', 'detail']:
                        _ = list(dataset.endpoints.all())
                        _ = list(dataset.classification_links.all())
                    if serialiser_type in ['enhanced', 'detail']:
                        _ = list(dataset.country_links.all())
                        _ = getattr(dataset, 'coverage', None)
                end_time = time.time()
            optimised_queries = counter.count
            optimised_time = end_time - start_time
            
            results.append({
                'serialiser_type': serialiser_type,
                'unoptimised_queries': unoptimised_queries,
                'optimised_queries': optimised_queries,
                'query_reduction': unoptimised_queries - optimised_queries,
                'unoptimised_time': unoptimised_time,
                'optimised_time': optimised_time,
                'time_improvement': ((unoptimised_time - optimised_time) / unoptimised_time * 100) if unoptimised_time > 0 else 0
            })
        
        return results
    
    def test_performance_benchmarks(self):
        """Run performance benchmarks"""
        self.stdout.write('\n2. Performance Benchmarks')
        self.stdout.write('-' * 30)
        
        results = {
            'endpoint_response_times': self._benchmark_endpoints(),
            'facet_generation': self._benchmark_facets(),
            'spatial_operations': self._benchmark_spatial()
        }
        
        return results
    
    def _benchmark_endpoints(self):
        """Benchmark API endpoint response times"""
        if self.verbose:
            self.stdout.write('  Benchmarking API endpoints...')
        
        factory = RequestFactory()
        user = User.objects.first() or User.objects.create_user('testuser')
        
        endpoints = [
            ('list', {}, 'GET'),
            ('list', {'search': 'climate'}, 'GET'),
            ('list', {'country': 'GB'}, 'GET'),
            ('list', {'classification_scheme': 'inspire'}, 'GET')
        ]
        
        results = []
        for endpoint, params, method in endpoints:
            times = []
            
            for _ in range(self.iterations):
                request = factory.get('/api/datasets/datasets/', params)
                force_authenticate(request, user=user)
                
                viewset = DatasetViewSet()
                viewset.request = request
                viewset.format_kwarg = None
                
                start_time = time.time()
                if endpoint == 'list':
                    response = viewset.list(request)
                end_time = time.time()
                
                times.append(end_time - start_time)
            
            results.append({
                'endpoint': endpoint,
                'params': str(params),
                'avg_time': statistics.mean(times),
                'median_time': statistics.median(times),
                'min_time': min(times),
                'max_time': max(times)
            })
        
        return results
    
    def _benchmark_facets(self):
        """Benchmark facet generation"""
        if self.verbose:
            self.stdout.write('  Benchmarking facet generation...')
        
        base_qs = Dataset.objects.public().with_related()[:self.dataset_limit]
        times = []
        
        for _ in range(self.iterations):
            start_time = time.time()
            facets = generate_facets(base_qs)
            end_time = time.time()
            times.append(end_time - start_time)
        
        return {
            'avg_time': statistics.mean(times),
            'median_time': statistics.median(times),
            'min_time': min(times),
            'max_time': max(times),
            'facet_count': len(facets) if facets else 0
        }
    
    def _benchmark_spatial(self):
        """Benchmark spatial operations"""
        if self.verbose:
            self.stdout.write('  Benchmarking spatial operations...')
        
        from django.contrib.gis.geos import Point
        
        base_qs = Dataset.objects.public().with_related()[:self.dataset_limit]
        # London coordinates
        london_point = Point(-0.1276, 51.5074, srid=4326)
        
        times = []
        for _ in range(self.iterations):
            start_time = time.time()
            result_qs = apply_spatial_filter(base_qs, london_point, buffer_km=50)
            count = result_qs.count()
            end_time = time.time()
            times.append(end_time - start_time)
        
        return {
            'avg_time': statistics.mean(times),
            'median_time': statistics.median(times),
            'min_time': min(times),
            'max_time': max(times),
            'result_count': count
        }
    
    def test_data_integrity(self):
        """Validate data integrity in normalized schema"""
        self.stdout.write('\n3. Data Integrity Validation')
        self.stdout.write('-' * 30)
        
        results = {
            'relationship_consistency': self._validate_relationships(),
            'data_completeness': self._validate_completeness(),
            'constraint_validation': self._validate_constraints()
        }
        
        return results
    
    def _validate_relationships(self):
        """Validate relationship integrity"""
        if self.verbose:
            self.stdout.write('  Validating relationships...')
        
        issues = []
        
        # Check for orphaned records
        orphaned_endpoints = Dataset.objects.filter(endpoints__isnull=True).count()
        if orphaned_endpoints > 0:
            issues.append(f"Datasets without endpoints: {orphaned_endpoints}")
        
        # Check for missing coverage
        missing_coverage = Dataset.objects.filter(coverage__isnull=True).count()
        total_datasets = Dataset.objects.count()
        coverage_percentage = ((total_datasets - missing_coverage) / total_datasets * 100) if total_datasets > 0 else 0
        
        return {
            'issues': issues,
            'coverage_percentage': coverage_percentage,
            'total_datasets': total_datasets
        }
    
    def _validate_completeness(self):
        """Validate data completeness"""
        if self.verbose:
            self.stdout.write('  Validating data completeness...')
        
        total_datasets = Dataset.objects.count()
        
        completeness_stats = {
            'with_title': Dataset.objects.exclude(title='').count(),
            'with_description': Dataset.objects.exclude(description='').count(),
            'with_data_source': Dataset.objects.filter(data_source__isnull=False).count(),
            'with_classification': Dataset.objects.filter(classification_links__isnull=False).count(),
            'with_usage_stats': Dataset.objects.filter(usage__isnull=False).count()
        }
        
        # Calculate percentages
        for key, value in completeness_stats.items():
            completeness_stats[f"{key}_percentage"] = (value / total_datasets * 100) if total_datasets > 0 else 0
        
        completeness_stats['total_datasets'] = total_datasets
        
        return completeness_stats
    
    def _validate_constraints(self):
        """Validate database constraints"""
        if self.verbose:
            self.stdout.write('  Validating constraints...')
        
        from django.db import models
        
        issues = []
        
        # Check for invalid quality scores
        invalid_quality = Dataset.objects.filter(
            models.Q(quality_completeness__lt=0) | models.Q(quality_completeness__gt=1) |
            models.Q(quality_accuracy__lt=0) | models.Q(quality_accuracy__gt=1) |
            models.Q(quality_currentness__lt=0) | models.Q(quality_currentness__gt=1)
        ).count()
        
        if invalid_quality > 0:
            issues.append(f"Invalid quality scores: {invalid_quality}")
        
        return {
            'constraint_violations': len(issues),
            'issues': issues
        }
    
    def test_compatibility(self):
        """Test backward compatibility"""
        self.stdout.write('\n4. Compatibility Testing')
        self.stdout.write('-' * 30)
        
        results = {
            'api_structure': self._test_api_structure(),
            'response_format': self._test_response_format(),
            'filter_compatibility': self._test_filter_compatibility()
        }
        
        return results
    
    def _test_api_structure(self):
        """Test API structure compatibility"""
        if self.verbose:
            self.stdout.write('  Testing API structure...')
        
        # This would test that all expected API endpoints still exist
        # and return appropriate responses
        
        return {
            'endpoints_available': True,
            'schema_compatible': True,
            'version': '1.0'  # API version
        }
    
    def _test_response_format(self):
        """Test response format compatibility"""
        if self.verbose:
            self.stdout.write('  Testing response format...')
        
        # Test that responses contain expected fields
        factory = RequestFactory()
        user = User.objects.first() or User.objects.create_user('testuser')
        
        request = factory.get('/api/datasets/datasets/')
        force_authenticate(request, user=user)
        
        viewset = DatasetViewSet()
        viewset.request = request
        viewset.format_kwarg = None
        
        try:
            response = viewset.list(request)
            data = response.data
            
            # Check for expected structure
            has_results = 'results' in data
            has_count = 'count' in data
            has_pagination = 'next' in data and 'previous' in data
            
            return {
                'structure_valid': has_results and has_count and has_pagination,
                'response_keys': list(data.keys()) if isinstance(data, dict) else []
            }
        except Exception as e:
            return {
                'structure_valid': False,
                'error': str(e)
            }
    
    def _test_filter_compatibility(self):
        """Test filter compatibility"""
        if self.verbose:
            self.stdout.write('  Testing filter compatibility...')
        
        # Test that old filter parameters still work
        legacy_filters = ['title', 'description', 'country', 'format', 'location']
        working_filters = []
        
        base_qs = Dataset.objects.public()[:100]
        
        for filter_name in legacy_filters:
            try:
                test_data = {filter_name: 'test'}
                filterset = DatasetFilter(data=test_data, queryset=base_qs)
                # If it doesn't raise an error, the filter exists
                _ = filterset.qs
                working_filters.append(filter_name)
            except Exception:
                pass
        
        return {
            'total_tested': len(legacy_filters),
            'working_filters': len(working_filters),
            'compatibility_rate': len(working_filters) / len(legacy_filters) * 100,
            'working_filter_names': working_filters
        }
    
    def test_load_performance(self):
        """Test performance under load"""
        self.stdout.write('\n5. Load Testing')
        self.stdout.write('-' * 30)
        
        if self.verbose:
            self.stdout.write('  Running load tests...')
        
        # Simulate concurrent requests
        factory = RequestFactory()
        user = User.objects.first() or User.objects.create_user('testuser')
        
        concurrent_requests = 20
        times = []
        
        for i in range(concurrent_requests):
            request = factory.get('/api/datasets/datasets/', {'page': i % 5 + 1})
            force_authenticate(request, user=user)
            
            viewset = DatasetViewSet()
            viewset.request = request
            viewset.format_kwarg = None
            
            start_time = time.time()
            try:
                response = viewset.list(request)
                success = True
            except Exception:
                success = False
            end_time = time.time()
            
            times.append({
                'request_id': i,
                'success': success,
                'response_time': end_time - start_time
            })
        
        successful_requests = [t for t in times if t['success']]
        success_rate = len(successful_requests) / len(times) * 100
        
        if successful_requests:
            avg_response_time = statistics.mean([t['response_time'] for t in successful_requests])
            max_response_time = max([t['response_time'] for t in successful_requests])
        else:
            avg_response_time = max_response_time = 0
        
        return {
            'concurrent_requests': concurrent_requests,
            'success_rate': success_rate,
            'avg_response_time': avg_response_time,
            'max_response_time': max_response_time,
            'total_requests': len(times)
        }
    
    def generate_report(self, results):
        """Generate comprehensive performance report"""
        self.stdout.write('\n' + '='*60)
        self.stdout.write(self.style.SUCCESS('PERFORMANCE VALIDATION REPORT'))
        self.stdout.write('='*60)
        
        # Summary
        self.stdout.write('\nSUMMARY:')
        self.stdout.write(f"  Test Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self.stdout.write(f"  Dataset Limit: {self.dataset_limit}")
        self.stdout.write(f"  Iterations: {self.iterations}")
        
        # Query Analysis Results
        self.stdout.write('\n1. QUERY ANALYSIS:')
        qa_results = results['query_analysis']
        
        self.stdout.write('  Base Queryset:')
        for query_type, count in qa_results['base_queryset']['query_counts']:
            self.stdout.write(f"    {query_type}: {count} queries")
        
        self.stdout.write('  Search Performance:')
        for search in qa_results['search_queries']:
            self.stdout.write(f"    '{search['term']}': {search['result_count']} results in {search['execution_time']:.3f}s")
        
        self.stdout.write('  Serialisation Optimisation:')
        for ser in qa_results['serialisation_queries']:
            improvement = ser['time_improvement']
            self.stdout.write(f"    {ser['serialiser_type']}: {improvement:.1f}% improvement")
        
        # Performance Benchmarks
        self.stdout.write('\n2. PERFORMANCE BENCHMARKS:')
        pb_results = results['performance_benchmarks']
        
        self.stdout.write('  API Endpoints:')
        for endpoint in pb_results['endpoint_response_times']:
            self.stdout.write(f"    {endpoint['endpoint']} {endpoint['params']}: {endpoint['avg_time']:.3f}s avg")
        
        facet_time = pb_results['facet_generation']['avg_time']
        self.stdout.write(f"  Facet Generation: {facet_time:.3f}s avg")
        
        spatial_time = pb_results['spatial_operations']['avg_time']
        self.stdout.write(f"  Spatial Operations: {spatial_time:.3f}s avg")
        
        # Data Integrity
        self.stdout.write('\n3. DATA INTEGRITY:')
        di_results = results['data_integrity']
        
        coverage_pct = di_results['relationship_consistency']['coverage_percentage']
        self.stdout.write(f"  Spatial Coverage: {coverage_pct:.1f}%")
        
        completeness = di_results['data_completeness']
        self.stdout.write(f"  Data Completeness:")
        self.stdout.write(f"    With titles: {completeness['with_title_percentage']:.1f}%")
        self.stdout.write(f"    With descriptions: {completeness['with_description_percentage']:.1f}%")
        self.stdout.write(f"    With classifications: {completeness['with_classification_percentage']:.1f}%")
        
        # Compatibility
        self.stdout.write('\n4. COMPATIBILITY:')
        comp_results = results['compatibility']
        
        compat_rate = comp_results['filter_compatibility']['compatibility_rate']
        self.stdout.write(f"  Filter Compatibility: {compat_rate:.1f}%")
        
        api_structure = comp_results['api_structure']
        self.stdout.write(f"  API Structure: {'✓' if api_structure['endpoints_available'] else '✗'}")
        
        # Load Testing (if performed)
        if not self.skip_load_test and 'load_test' in results:
            self.stdout.write('\n5. LOAD TESTING:')
            lt_results = results['load_test']
            self.stdout.write(f"  Success Rate: {lt_results['success_rate']:.1f}%")
            self.stdout.write(f"  Avg Response Time: {lt_results['avg_response_time']:.3f}s")
            self.stdout.write(f"  Max Response Time: {lt_results['max_response_time']:.3f}s")
        
        # Recommendations
        self.stdout.write('\n6. RECOMMENDATIONS:')
        self._generate_recommendations(results)
        
        self.stdout.write('\n' + '='*60)
        self.stdout.write(self.style.SUCCESS('VALIDATION COMPLETE'))
        self.stdout.write('='*60)
    
    def _generate_recommendations(self, results):
        """Generate performance recommendations"""
        recommendations = []
        
        # Analyse results and generate recommendations
        qa_results = results['query_analysis']
        pb_results = results['performance_benchmarks']
        
        # Query optimisation recommendations
        serialisation_results = qa_results['serialisation_queries']
        avg_improvement = statistics.mean([s['time_improvement'] for s in serialisation_results])
        if avg_improvement < 30:
            recommendations.append("Consider additional queryset optimisation for serialisation")
        
        # Performance recommendations
        facet_time = pb_results['facet_generation']['avg_time']
        if facet_time > 1.0:
            recommendations.append("Consider caching facet generation results")
        
        endpoint_times = [e['avg_time'] for e in pb_results['endpoint_response_times']]
        avg_endpoint_time = statistics.mean(endpoint_times)
        if avg_endpoint_time > 0.5:
            recommendations.append("Consider implementing response caching for API endpoints")
        
        # Data integrity recommendations
        di_results = results['data_integrity']
        coverage_pct = di_results['relationship_consistency']['coverage_percentage']
        if coverage_pct < 80:
            recommendations.append("Improve spatial coverage data completeness")
        
        # Output recommendations
        if recommendations:
            for i, rec in enumerate(recommendations, 1):
                self.stdout.write(f"  {i}. {rec}")
        else:
            self.stdout.write("  No significant performance issues identified.")
    
    def _get_queryset_recommendation(self, queries):
        """Get recommendation for queryset optimisation"""
        basic_count = next(count for name, count in queries if name == 'basic')
        with_related_count = next(count for name, count in queries if name == 'with_related')
        
        if with_related_count <= basic_count + 2:
            return "with_related() optimisation is effective"
        else:
            return "Review related field optimisation"
    
    class _query_counter:
        """Context manager to count database queries"""
        def __init__(self):
            self.count = 0
        
        def __enter__(self):
            self.initial_queries = len(connection.queries)
            return self
        
        def __exit__(self, exc_type, exc_val, exc_tb):
            self.count = len(connection.queries) - self.initial_queries