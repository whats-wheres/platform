"""
Django management command for testing OpenCage geocoding functionality.

This command provides comprehensive testing capabilities for the OpenCage geocoding
provider integration, including basic geocoding, confidence scoring, error handling,
and cache integration testing.

Usage:
    python manage.py test_opencage_geocoding --query "London, UK"
    python manage.py test_opencage_geocoding --test-suite
    python manage.py test_opencage_geocoding --country GB --verbose
"""

from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
import time
import sys
from typing import Dict, Any, List


class Command(BaseCommand):
    help = 'Test OpenCage geocoding functionality with various scenarios'

    def add_arguments(self, parser):
        parser.add_argument(
            '--query',
            type=str,
            help='Specify custom query to test (e.g., "London, UK")'
        )
        parser.add_argument(
            '--country',
            type=str,
            help='Test with specific country code filter (e.g., "GB", "US")'
        )
        parser.add_argument(
            '--no-cache',
            action='store_true',
            help='Disable cache for testing fresh API calls'
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed API response information'
        )
        parser.add_argument(
            '--test-suite',
            action='store_true',
            help='Run comprehensive test suite with predefined queries'
        )

    def handle(self, *args, **options):
        """Main command handler"""
        self.verbosity = options.get('verbosity', 1)
        self.verbose = options.get('verbose', False)
        
        # Check if OpenCage is configured
        if not self._check_opencage_configuration():
            return
        
        if options.get('test_suite'):
            self._run_test_suite(options)
        elif options.get('query'):
            self._test_single_query(options['query'], options)
        else:
            self.stdout.write(
                self.style.ERROR(
                    'Please specify either --query "your query" or --test-suite'
                )
            )
            return

    def _check_opencage_configuration(self) -> bool:
        """Check if OpenCage is properly configured"""
        try:
            from search.geocoding import OpenCageProvider
        except ImportError as e:
            self.stdout.write(
                self.style.ERROR(
                    f'Failed to import OpenCageProvider: {e}\n'
                    f'Make sure opencage package is installed: pip install opencage==2.2.0'
                )
            )
            return False
        
        opencage_api_key = getattr(settings, 'OPENCAGE_API_KEY', None)
        if not opencage_api_key:
            self.stdout.write(
                self.style.ERROR(
                    'OpenCage API key not configured. Please set OPENCAGE_API_KEY in your environment.'
                )
            )
            return False
            
        self.stdout.write(
            self.style.SUCCESS(
                f'✓ OpenCage API key configured (ends with: ...{opencage_api_key[-4:]})'
            )
        )
        return True

    def _test_single_query(self, query: str, options: Dict[str, Any]):
        """Test a single geocoding query"""
        self.stdout.write(f'\n=== Testing Single Query ===')
        self.stdout.write(f'Query: {query}')
        
        country_code = options.get('country')
        if country_code:
            self.stdout.write(f'Country filter: {country_code}')
        
        # Test the query
        result = self._perform_geocoding_test(
            query, 
            country_code=country_code,
            use_cache=not options.get('no_cache', False)
        )
        
        if result:
            self._display_result(result, detailed=self.verbose)
        else:
            self.stdout.write(self.style.ERROR('✗ No result returned'))

    def _run_test_suite(self, options: Dict[str, Any]):
        """Run comprehensive test suite with predefined queries"""
        self.stdout.write(f'\n=== OpenCage Geocoding Test Suite ===')
        
        test_queries = self._get_test_queries()
        results = []
        total_time = 0
        cache_hits = 0
        
        for i, (query, country_code, expected_type) in enumerate(test_queries, 1):
            self.stdout.write(f'\n[{i}/{len(test_queries)}] Testing: {query}')
            
            start_time = time.time()
            result = self._perform_geocoding_test(
                query,
                country_code=country_code,
                use_cache=not options.get('no_cache', False)
            )
            end_time = time.time()
            
            response_time = end_time - start_time
            total_time += response_time
            
            if result:
                results.append({
                    'query': query,
                    'result': result,
                    'response_time': response_time,
                    'expected_type': expected_type,
                    'cache_hit': getattr(result, 'from_cache', False)
                })
                
                if getattr(result, 'from_cache', False):
                    cache_hits += 1
                    
                self._display_result(result, detailed=False)
                self.stdout.write(f'  Response time: {response_time:.3f}s')
            else:
                self.stdout.write(self.style.ERROR('  ✗ No result'))
        
        # Display summary
        self._display_test_summary(results, total_time, cache_hits, len(test_queries))

    def _perform_geocoding_test(self, query: str, country_code: str = None, use_cache: bool = True) -> Any:
        """Perform geocoding test and return result"""
        # Early validation for empty/None queries to avoid unnecessary API calls
        if not query or not query.strip():
            self.stdout.write(self.style.WARNING('  ⚠ Empty query provided, skipping API call'))
            return None
            
        try:
            from search.geocoding import get_geocoding_service
            
            # Get geocoding service
            service = get_geocoding_service()
            
            # Perform geocoding
            result = service.geocode(
                query,
                country_code=country_code,
                use_cache=use_cache
            )
            
            return result
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'  ✗ Geocoding failed: {e}')
            )
            if self.verbose:
                import traceback
                self.stdout.write(traceback.format_exc())
            return None

    def _display_result(self, result: Any, detailed: bool = False):
        """Display geocoding result in formatted way"""
        if not result:
            return
            
        # Basic result info
        self.stdout.write(f'  ✓ {result.display_name}')
        self.stdout.write(f'    Coordinates: {result.lat:.6f}, {result.lon:.6f}')
        self.stdout.write(f'    Confidence: {result.confidence_score:.3f}')
        self.stdout.write(f'    Provider: {result.provider_name}')
        self.stdout.write(f'    Type: {result.place_type} ({result.place_class})')
        
        if detailed:
            self.stdout.write(f'    Country: {result.country_code} - {result.country_name}')
            self.stdout.write(f'    Importance: {result.importance}')
            self.stdout.write(f'    Buffer: {result.buffer_km}km')
            
            if result.admin_hierarchy:
                self.stdout.write('    Administrative hierarchy:')
                for level, name in result.admin_hierarchy.items():
                    self.stdout.write(f'      {level}: {name}')
                    
            if result.external_id:
                self.stdout.write(f'    External ID: {result.external_id}')

    def _get_test_queries(self) -> List[tuple]:
        """Get predefined test queries for comprehensive testing"""
        return [
            # Basic city searches
            ('London', 'GB', 'city'),
            ('New York', 'US', 'city'),
            ('Tokyo', 'JP', 'city'),
            ('Paris', 'FR', 'city'),
            ('Sydney', 'AU', 'city'),
            
            # Full address searches
            ('10 Downing Street, London, UK', None, 'address'),
            ('1600 Pennsylvania Avenue, Washington DC, USA', None, 'address'),
            
            # Postcode searches
            ('SW1A 1AA', 'GB', 'postcode'),
            ('10001', 'US', 'postcode'),
            
            # International locations
            ('Berlin, Germany', None, 'city'),
            ('Mumbai, India', None, 'city'),
            ('São Paulo, Brazil', None, 'city'),
            
            # Ambiguous queries (testing confidence)
            ('Springfield', 'US', 'city'),  # Multiple Springfields in US
            ('Cambridge', None, 'city'),    # Cambridge UK vs Cambridge US
            
            # Error cases
            ('', None, None),               # Empty query
            ('XYZ123INVALID', None, None),  # Invalid location
        ]

    def _display_test_summary(self, results: List[Dict], total_time: float, cache_hits: int, total_queries: int):
        """Display comprehensive test summary"""
        self.stdout.write(f'\n=== Test Summary ===')
        
        successful_results = [r for r in results if r['result']]
        success_rate = len(successful_results) / total_queries * 100 if total_queries > 0 else 0
        
        self.stdout.write(f'Total queries: {total_queries}')
        self.stdout.write(f'Successful: {len(successful_results)} ({success_rate:.1f}%)')
        self.stdout.write(f'Failed: {total_queries - len(successful_results)}')
        percentage = (cache_hits/len(successful_results)*100) if successful_results else 0
        self.stdout.write(f'Cache hits: {cache_hits}/{len(successful_results)} ({percentage:.1f}%)')
        self.stdout.write(f'Total time: {total_time:.3f}s')
        avg_time = (total_time/total_queries) if total_queries > 0 else 0
        self.stdout.write(f'Average time per query: {avg_time:.3f}s')
        
        if successful_results:
            # Confidence score analysis
            confidence_scores = [r['result'].confidence_score for r in successful_results]
            avg_confidence = sum(confidence_scores) / len(confidence_scores)
            min_confidence = min(confidence_scores)
            max_confidence = max(confidence_scores)
            
            self.stdout.write(f'\nConfidence Scores:')
            self.stdout.write(f'  Average: {avg_confidence:.3f}')
            self.stdout.write(f'  Range: {min_confidence:.3f} - {max_confidence:.3f}')
            
            # Provider analysis
            providers = {}
            for result in successful_results:
                provider = result['result'].provider_name
                providers[provider] = providers.get(provider, 0) + 1
                
            self.stdout.write(f'\nProvider Usage:')
            for provider, count in providers.items():
                percentage = count / len(successful_results) * 100
                self.stdout.write(f'  {provider}: {count} ({percentage:.1f}%)')
            
            # Place type validation analysis
            place_type_matches = 0
            place_type_mismatches = []
            
            for result in successful_results:
                expected_type = result.get('expected_type')
                actual_type = result['result'].place_type
                
                if expected_type:
                    if actual_type == expected_type:
                        place_type_matches += 1
                    else:
                        place_type_mismatches.append({
                            'query': result['query'],
                            'expected': expected_type,
                            'actual': actual_type
                        })
            
            # Display place type validation results
            if place_type_matches > 0 or place_type_mismatches:
                total_with_expected = place_type_matches + len(place_type_mismatches)
                match_rate = (place_type_matches / total_with_expected * 100) if total_with_expected > 0 else 0
                
                self.stdout.write(f'\nPlace Type Validation:')
                self.stdout.write(f'  Matches: {place_type_matches}/{total_with_expected} ({match_rate:.1f}%)')
                
                if place_type_mismatches:
                    self.stdout.write(f'  Mismatches:')
                    for mismatch in place_type_mismatches:
                        self.stdout.write(f'    "{mismatch["query"]}": expected {mismatch["expected"]}, got {mismatch["actual"]}')
        
        # Performance categories
        fast_queries = len([r for r in results if r.get('response_time', 0) < 0.5])
        slow_queries = len([r for r in results if r.get('response_time', 0) > 2.0])
        
        self.stdout.write(f'\nPerformance:')
        self.stdout.write(f'  Fast queries (<0.5s): {fast_queries}')
        self.stdout.write(f'  Slow queries (>2.0s): {slow_queries}')
        
        if success_rate >= 80:
            self.stdout.write(self.style.SUCCESS('\n✓ Overall test result: PASS'))
        elif success_rate >= 60:
            self.stdout.write(self.style.WARNING('\n⚠ Overall test result: MARGINAL'))
        else:
            self.stdout.write(self.style.ERROR('\n✗ Overall test result: FAIL'))