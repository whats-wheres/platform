"""
Django management command to refresh dataset statistics cache.

Usage:
    python manage.py refresh_statistics
    python manage.py refresh_statistics --clear-only
    python manage.py refresh_statistics --verbose
"""

from django.core.management.base import BaseCommand, CommandError
from django.core.cache import cache
from django.test import RequestFactory
from datasets.views.statistics import DatasetStatisticsView
import time


class Command(BaseCommand):
    help = 'Refresh dataset statistics cache (1-week TTL)'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--clear-only',
            action='store_true',
            help='Only clear the cache, do not pre-warm it',
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Show detailed output',
        )
    
    def handle(self, *args, **options):
        start_time = time.time()
        
        try:
            if options['verbose']:
                self.stdout.write('Starting statistics cache refresh...')
            
            # Clear existing cache
            if options['verbose']:
                self.stdout.write('Clearing existing cache...')
            
            # Clear all cache entries with our prefix
            try:
                cache.clear()
                if options['verbose']:
                    self.stdout.write('✓ Cache cleared successfully')
            except Exception as e:
                self.stderr.write(f'Warning: Failed to clear cache: {e}')
            
            if not options['clear_only']:
                # Pre-warm the cache by calling the statistics endpoint
                if options['verbose']:
                    self.stdout.write('Pre-warming cache with fresh statistics...')
                
                factory = RequestFactory()
                request = factory.get('/api/datasets/datasets/statistics/')
                
                view = DatasetStatisticsView()
                response = view.get(request)
                
                if response.status_code == 200:
                    data = response.data
                    if options['verbose']:
                        self.stdout.write('✓ Statistics generated:')
                        self.stdout.write(f'  - Total datasets: {data["total_datasets"]}')
                        self.stdout.write(f'  - Data sources: {len(data["data_sources"])}')
                        self.stdout.write(f'  - Available formats: {len(data["available_formats"])}')
                        
                        temporal_range = data.get('temporal_range', {})
                        if temporal_range.get('min_date') and temporal_range.get('max_date'):
                            self.stdout.write(f'  - Temporal range: {temporal_range["min_date"]} to {temporal_range["max_date"]} ({temporal_range.get("span_days", "?")} days)')
                        
                        cache_info = data.get('cache_info', {})
                        self.stdout.write(f'  - Query time: {cache_info.get("query_time_ms", "?")} ms')
                    
                    self.stdout.write(
                        self.style.SUCCESS('✓ Statistics cache refreshed successfully')
                    )
                else:
                    raise CommandError(f'Failed to generate statistics: HTTP {response.status_code}')
            else:
                self.stdout.write(
                    self.style.SUCCESS('✓ Cache cleared (no pre-warming requested)')
                )
            
            total_time = time.time() - start_time
            if options['verbose']:
                self.stdout.write(f'Total operation time: {total_time:.2f} seconds')
            
            self.stdout.write(
                self.style.SUCCESS(f'Cache refresh completed in {total_time:.2f}s')
            )
            
        except Exception as e:
            self.stderr.write(
                self.style.ERROR(f'Error refreshing statistics cache: {e}')
            )
            raise CommandError(f'Cache refresh failed: {e}')