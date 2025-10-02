"""
Django management command for comprehensive testing of global geocoding functionality.
"""
import time
import sys
from typing import List, Dict, Any, Optional
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from search.geocoding import get_geocoding_service, NominatimProvider, OpenCageProvider, _validate_bbox_format
from datasets.datasets_models import GlobalGazetteer


class Command(BaseCommand):
    help = 'Test global geocoding functionality across providers and scenarios'
    
    def add_arguments(self, parser):
        """Add command line arguments"""
        parser.add_argument(
            '--country',
            type=str,
            help='Test specific country (e.g., FR for France, JP for Japan)'
        )
        parser.add_argument(
            '--provider',
            choices=['nominatim', 'opencage', 'both'],
            default='both',
            help='Test specific provider or both'
        )
        parser.add_argument(
            '--language',
            type=str,
            help='Test with specific language preference (e.g., fr, ja, de)'
        )
        parser.add_argument(
            '--bbox',
            type=str,
            help='Test with bounding box filtering (format: west,south,east,north - standard API format)'
        )
        parser.add_argument(
            '--confidence-threshold',
            type=float,
            default=0.1,
            help='Set minimum confidence threshold for results'
        )
        parser.add_argument(
            '--cache-test',
            action='store_true',
            help='Test cache hit/miss scenarios'
        )
        parser.add_argument(
            '--performance',
            action='store_true',
            help='Run performance benchmarks'
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed API responses and timing'
        )
        parser.add_argument(
            '--no-emoji',
            action='store_true',
            help='Disable emoji output for environments with encoding issues'
        )
    
    def _safe_output(self, text: str, options: dict) -> str:
        """Handle emoji output safely based on terminal encoding and user preference"""
        # Check if emojis should be disabled
        if options.get('no_emoji'):
            # Strip emojis from text
            import re
            emoji_pattern = re.compile(r'[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F1E0-\U0001F1FF\U00002600-\U000027BF\U0000FE00-\U0000FE0F]+')
            return emoji_pattern.sub('', text)
        
        # Check terminal encoding capability
        encoding = getattr(sys.stdout, 'encoding', 'utf-8') or 'utf-8'
        if encoding.lower() not in ['utf-8', 'utf8']:
            # Strip emojis for non-UTF-8 encodings
            import re
            emoji_pattern = re.compile(r'[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F1E0-\U0001F1FF\U00002600-\U000027BF\U0000FE00-\U0000FE0F]+')
            return emoji_pattern.sub('', text)
        
        return text

    def handle(self, *args, **options):
        """Main command handler"""
        self.verbosity = options.get('verbosity', 1)
        self.verbose = options['verbose']
        self.confidence_threshold = options['confidence_threshold']
        
        self.stdout.write(
            self.style.SUCCESS('🌍 WhatsWhere Global Geocoding Test Suite')
        )
        self.stdout.write('=' * 60)
        
        # Initialize test statistics
        self.stats = {
            'total_tests': 0,
            'successful_tests': 0,
            'failed_tests': 0,
            'low_confidence_tests': 0,
            'provider_stats': {},
            'country_stats': {},
            'response_times': [],
            'errors': []
        }
        
        try:
            # Run test scenarios based on options
            if options['country']:
                self._test_country_specific(options['country'], options)
            else:
                self._run_comprehensive_tests(options)
            
            if options['cache_test']:
                self._test_cache_scenarios(options)
            
            if options['performance']:
                self._run_performance_tests(options)
            
            # Display final results
            self._display_summary()
            
        except Exception as e:
            raise CommandError(f'Test suite failed: {e}')
    
    def _run_comprehensive_tests(self, options):
        """Run comprehensive test scenarios"""
        
        # Test scenarios: [query, expected_country, description]
        test_scenarios = [
            # Major international cities
            ('Tokyo, Japan', 'JP', 'Major Asian city'),
            ('Paris, France', 'FR', 'European capital'),
            ('Sydney, Australia', 'AU', 'Major Oceania city'),
            ('São Paulo, Brazil', 'BR', 'South American megacity'),
            ('Cairo, Egypt', 'EG', 'African capital'),
            ('Mumbai, India', 'IN', 'Major Indian city'),
            ('Moscow, Russia', 'RU', 'Russian capital'),
            
            # Cities with non-ASCII characters
            ('München, Germany', 'DE', 'City with umlauts'),
            ('Kraków, Poland', 'PL', 'City with Polish characters'),
            ('北京', 'CN', 'Beijing in Chinese characters'),
            ('Москва', 'RU', 'Moscow in Cyrillic'),
            ('العقبة', 'JO', 'Aqaba in Arabic'),
            
            # Administrative levels
            ('California, USA', 'US', 'US State'),
            ('Bavaria, Germany', 'DE', 'German state'),
            ('Tuscany, Italy', 'IT', 'Italian region'),
            ('Queensland, Australia', 'AU', 'Australian state'),
            
            # Ambiguous names (same name, different countries)
            ('Paris, Texas', 'US', 'Paris in Texas, USA'),
            ('London, Ontario', 'CA', 'London in Canada'),
            ('Berlin, New Hampshire', 'US', 'Berlin in USA'),
            
            # Small places and villages
            ('Gimmelwald, Switzerland', 'CH', 'Small Swiss village'),
            ('Hallstatt, Austria', 'AT', 'Small Austrian village'),
            ('Giethoorn, Netherlands', 'NL', 'Small Dutch village'),
            
            # Edge cases and challenges
            ('Monaco', 'MC', 'City-state'),
            ('Vatican City', 'VA', 'Smallest country'),
            ('Mount Everest', 'NP', 'Mountain peak'),
            ('Sahara Desert', None, 'Large geographic feature'),
        ]
        
        self.stdout.write('\n📋 Running comprehensive test scenarios...\n')
        
        for query, expected_country, description in test_scenarios:
            self._test_single_query(query, expected_country, description, options)
    
    def _test_country_specific(self, country_code: str, options):
        """Test specific country scenarios"""
        
        # Country-specific test queries
        country_tests = {
            'FR': [
                ('Paris', 'Capital city'),
                ('Lyon', 'Major city'),
                ('Provence', 'Region'),
                ('Normandie', 'Region with special characters')
            ],
            'JP': [
                ('東京', 'Tokyo in Japanese'),
                ('Osaka', 'Major city romanized'),
                ('Kyoto', 'Historic city'),
                ('Hiroshima', 'Historic city')
            ],
            'DE': [
                ('Berlin', 'Capital'),
                ('München', 'City with umlauts'),
                ('Baden-Württemberg', 'State with hyphens'),
                ('Rheinland-Pfalz', 'Complex state name')
            ],
            'CN': [
                ('北京', 'Beijing in Chinese'),
                ('Shanghai', 'Major city romanized'),
                ('广州', 'Guangzhou in Chinese'),
                ('Xi\'an', 'Historic city with apostrophe')
            ]
        }
        
        if country_code not in country_tests:
            self.stdout.write(
                self.style.WARNING(f'No specific tests defined for country: {country_code}')
            )
            return
        
        self.stdout.write(f'\n🇺🇳 Testing country-specific scenarios for {country_code}...\n')
        
        for query, description in country_tests[country_code]:
            self._test_single_query(
                query, 
                country_code, 
                f'{description} ({country_code})',
                options,
                country_filter=country_code
            )
    
    def _test_single_query(
        self, 
        query: str, 
        expected_country: Optional[str], 
        description: str,
        options: Dict[str, Any],
        country_filter: Optional[str] = None
    ):
        """Test a single geocoding query"""
        
        self.stats['total_tests'] += 1
        
        # Prepare geocoding parameters
        geocode_params = {
            'min_confidence': self.confidence_threshold
        }
        
        if country_filter:
            geocode_params['country_code'] = country_filter
        if options.get('language'):
            geocode_params['accept_language'] = options['language']
        if options.get('bbox'):
            bbox_str = options['bbox']
            try:
                bbox = [float(x.strip()) for x in bbox_str.split(',')]
                if len(bbox) == 4:
                    # Validate bbox format and attempt to fix inversion if needed
                    if _validate_bbox_format(bbox):
                        geocode_params['bbox'] = bbox
                        if options['verbosity'] >= 2:
                            self.stdout.write(f'Using validated bbox: {bbox}')
                    else:
                        # Attempt to swap coordinates if inverted (common mistake)
                        west, south, east, north = bbox
                        if west > east:  # Longitude inversion
                            bbox[0], bbox[2] = east, west
                            if options['verbosity'] >= 1:
                                self.stdout.write(self.style.WARNING(f'Longitude inversion detected, swapped: {bbox}'))
                        if south > north:  # Latitude inversion 
                            bbox[1], bbox[3] = north, south
                            if options['verbosity'] >= 1:
                                self.stdout.write(self.style.WARNING(f'Latitude inversion detected, swapped: {bbox}'))
                        
                        # Re-validate after swapping
                        if _validate_bbox_format(bbox):
                            geocode_params['bbox'] = bbox
                            if options['verbosity'] >= 2:
                                self.stdout.write(f'Using normalized bbox after coordinate swap: {bbox}')
                        else:
                            self.stdout.write(self.style.WARNING(f'Invalid bbox format even after normalization, skipping: {bbox}'))
                else:
                    self.stdout.write(self.style.WARNING(f'Bbox must have exactly 4 coordinates, got {len(bbox)}'))
            except ValueError:
                self.stdout.write(
                    self.style.WARNING(f'Invalid bbox format: {bbox_str}')
                )
        
        # Test with selected providers
        providers_to_test = []
        if options['provider'] in ['nominatim', 'both']:
            providers_to_test.append('nominatim')
        if options['provider'] in ['opencage', 'both']:
            providers_to_test.append('opencage')
        
        for provider_name in providers_to_test:
            self._test_provider(
                provider_name, query, expected_country, description, 
                geocode_params, options
            )
    
    def _test_provider(
        self,
        provider_name: str,
        query: str,
        expected_country: Optional[str],
        description: str,
        geocode_params: Dict[str, Any],
        options: Dict[str, Any]
    ):
        """Test a single provider for a query"""
        
        start_time = time.time()
        
        try:
            # Get appropriate provider
            if provider_name == 'nominatim':
                provider = NominatimProvider()
            elif provider_name == 'opencage':
                provider = OpenCageProvider()
            else:
                geocoding_service = get_geocoding_service()
                provider = geocoding_service
            
            # Adapt geocode_params per provider to avoid passing unknown kwargs
            adapted_params = geocode_params.copy()
            
            if provider_name == 'opencage':
                # Translate accept_language to language for OpenCage
                if 'accept_language' in adapted_params:
                    adapted_params['language'] = adapted_params.pop('accept_language')
                
                # Bbox convention: standard [W,S,E,N] format -> OpenCage (W,S,E,N) tuple
                # OpenCage region_bounds uses: (west,south,east,north) tuple format (matches standard)
                if 'bbox' in adapted_params:
                    bbox = adapted_params.pop('bbox')
                    if len(bbox) == 4:
                        west, south, east, north = bbox  # Standard format
                        adapted_params['region_bounds'] = (west, south, east, north)
            
            # Execute geocoding
            result = provider.geocode(query, **adapted_params)
            response_time = (time.time() - start_time) * 1000  # Convert to ms
            
            self.stats['response_times'].append(response_time)
            
            # Initialize provider stats if not exists
            if provider_name not in self.stats['provider_stats']:
                self.stats['provider_stats'][provider_name] = {
                    'total': 0, 'successful': 0, 'failed': 0, 'low_confidence': 0
                }
            
            provider_stats = self.stats['provider_stats'][provider_name]
            provider_stats['total'] += 1
            
            # Analyze results
            if result:
                provider_stats['successful'] += 1
                self.stats['successful_tests'] += 1
                
                # Check confidence
                if result.confidence_score < self.confidence_threshold:
                    provider_stats['low_confidence'] += 1
                    self.stats['low_confidence_tests'] += 1
                
                # Country statistics
                result_country = result.country_code or 'Unknown'
                if result_country not in self.stats['country_stats']:
                    self.stats['country_stats'][result_country] = 0
                self.stats['country_stats'][result_country] += 1
                
                # Display result
                status = '✅' if result.confidence_score >= self.confidence_threshold else '⚠️'
                country_match = '✅' if not expected_country or result.country_code == expected_country else '❌'
                
                self.stdout.write(
                    f'{status} {provider_name.upper():>10} | {query:<25} | '
                    f'{result.confidence_score:.2f} | {result_country} {country_match} | '
                    f'{response_time:>6.0f}ms | {description}'
                )
                
                if self.verbose:
                    self.stdout.write(f'    📍 {result.display_name}')
                    self.stdout.write(f'    🗺️  [{result.lat:.4f}, {result.lon:.4f}]')
                    if result.admin_hierarchy:
                        self.stdout.write(f'    🏛️  Admin: {result.admin_hierarchy}')
                
            else:
                provider_stats['failed'] += 1
                self.stats['failed_tests'] += 1
                
                self.stdout.write(
                    f'❌ {provider_name.upper():>10} | {query:<25} | '
                    f'{"N/A":<4} | {"N/A":<2} ❌ | {response_time:>6.0f}ms | {description}'
                )
                
        except Exception as e:
            self.stats['failed_tests'] += 1
            self.stats['errors'].append(f'{provider_name}: {query} - {str(e)}')
            
            response_time = (time.time() - start_time) * 1000
            self.stdout.write(
                f'💥 {provider_name.upper():>10} | {query:<25} | '
                f'ERROR | -- | {response_time:>6.0f}ms | {description}'
            )
            
            if self.verbose:
                self.stdout.write(f'    Error: {str(e)}')
    
    def _test_cache_scenarios(self, options):
        """Test cache hit/miss scenarios"""
        self.stdout.write('\n💾 Testing cache scenarios...\n')
        
        geocoding_service = get_geocoding_service()
        test_query = 'Tokyo, Japan'
        
        # First request (cache miss)
        start_time = time.time()
        result1 = geocoding_service.geocode(test_query)
        first_time = (time.time() - start_time) * 1000
        
        # Second request (cache hit)
        start_time = time.time()
        result2 = geocoding_service.geocode(test_query)
        second_time = (time.time() - start_time) * 1000
        
        if result1 and result2:
            cache_improvement = ((first_time - second_time) / first_time) * 100
            self.stdout.write(f'🚀 Cache miss:  {first_time:.0f}ms')
            self.stdout.write(f'⚡ Cache hit:   {second_time:.0f}ms')
            self.stdout.write(f'📈 Improvement: {cache_improvement:.1f}%')
        else:
            self.stdout.write('❌ Cache test failed - no results returned')
    
    def _run_performance_tests(self, options):
        """Run performance benchmarks"""
        self.stdout.write('\n🚀 Running performance benchmarks...\n')
        
        # Test concurrent requests
        import threading
        import queue
        
        test_queries = ['London', 'Paris', 'Berlin', 'Madrid', 'Rome']
        results_queue = queue.Queue()
        threads = []
        
        def geocode_worker(query):
            start_time = time.time()
            try:
                geocoding_service = get_geocoding_service()
                result = geocoding_service.geocode(query)
                response_time = (time.time() - start_time) * 1000
                results_queue.put((query, True, response_time))
            except Exception as e:
                response_time = (time.time() - start_time) * 1000
                results_queue.put((query, False, response_time))
        
        # Start concurrent requests
        start_time = time.time()
        for query in test_queries:
            thread = threading.Thread(target=geocode_worker, args=(query,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads
        for thread in threads:
            thread.join()
        
        total_time = (time.time() - start_time) * 1000
        
        # Collect results
        concurrent_times = []
        successful_concurrent = 0
        
        while not results_queue.empty():
            query, success, response_time = results_queue.get()
            concurrent_times.append(response_time)
            if success:
                successful_concurrent += 1
        
        # Display performance metrics
        if concurrent_times:
            avg_concurrent = sum(concurrent_times) / len(concurrent_times)
            self.stdout.write(f'⏱️  Concurrent requests: {len(test_queries)}')
            self.stdout.write(f'✅ Successful: {successful_concurrent}/{len(test_queries)}')
            self.stdout.write(f'🕒 Total time: {total_time:.0f}ms')
            self.stdout.write(f'📊 Average per request: {avg_concurrent:.0f}ms')
            self.stdout.write(f'🚄 Requests/second: {len(test_queries) / (total_time/1000):.1f}')
    
    def _display_summary(self):
        """Display comprehensive test summary"""
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write(self.style.SUCCESS('📊 TEST SUMMARY'))
        self.stdout.write('=' * 60)
        
        # Overall statistics
        success_rate = (self.stats['successful_tests'] / self.stats['total_tests'] * 100) if self.stats['total_tests'] > 0 else 0
        
        self.stdout.write(f'📈 Overall Results:')
        self.stdout.write(f'   Total tests: {self.stats["total_tests"]}')
        self.stdout.write(f'   Successful: {self.stats["successful_tests"]} ({success_rate:.1f}%)')
        self.stdout.write(f'   Failed: {self.stats["failed_tests"]}')
        self.stdout.write(f'   Low confidence: {self.stats["low_confidence_tests"]}')
        
        # Provider statistics
        if self.stats['provider_stats']:
            self.stdout.write(f'\n🔧 Provider Performance:')
            for provider, stats in self.stats['provider_stats'].items():
                provider_success_rate = (stats['successful'] / stats['total'] * 100) if stats['total'] > 0 else 0
                self.stdout.write(f'   {provider.capitalize():>10}: {provider_success_rate:.1f}% success ({stats["successful"]}/{stats["total"]})')
        
        # Country statistics
        if self.stats['country_stats']:
            self.stdout.write(f'\n🌍 Countries Found:')
            sorted_countries = sorted(self.stats['country_stats'].items(), key=lambda x: x[1], reverse=True)
            for country, count in sorted_countries[:10]:  # Top 10
                self.stdout.write(f'   {country}: {count} results')
        
        # Performance statistics
        if self.stats['response_times']:
            avg_time = sum(self.stats['response_times']) / len(self.stats['response_times'])
            min_time = min(self.stats['response_times'])
            max_time = max(self.stats['response_times'])
            
            self.stdout.write(f'\n⚡ Performance Metrics:')
            self.stdout.write(f'   Average response time: {avg_time:.0f}ms')
            self.stdout.write(f'   Fastest response: {min_time:.0f}ms')
            self.stdout.write(f'   Slowest response: {max_time:.0f}ms')
        
        # Errors
        if self.stats['errors']:
            self.stdout.write(f'\n❌ Errors Encountered ({len(self.stats["errors"])}):')
            for i, error in enumerate(self.stats['errors'][:5], 1):  # Show first 5 errors
                self.stdout.write(f'   {i}. {error}')
            if len(self.stats['errors']) > 5:
                self.stdout.write(f'   ... and {len(self.stats["errors"]) - 5} more')
        
        # Recommendations
        self.stdout.write(f'\n💡 Recommendations:')
        
        if success_rate < 80:
            self.stdout.write('   ⚠️  Success rate below 80% - review provider configurations')
        
        if self.stats['low_confidence_tests'] > self.stats['successful_tests'] * 0.3:
            self.stdout.write('   ⚠️  Many low-confidence results - consider adjusting thresholds')
        
        if self.stats['response_times'] and avg_time > 2000:
            self.stdout.write('   ⚠️  High response times - consider caching improvements')
        
        if not self.stats['errors']:
            self.stdout.write('   ✅ No errors encountered - system is stable')
        
        self.stdout.write('\n🎉 Global geocoding test completed!')