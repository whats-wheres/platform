"""
Management command for migrating existing datasets to global mode
Backfills country information and prepares data for global expansion
"""

import logging
import time
from typing import Any, Dict, List, Optional, Set
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q, Count
from django.conf import settings

from ...models import Dataset
from api.core.models import DataSource
from ...services.global_country_detection import GlobalCountryDetectionService
from ...utils.harvest_monitor import HarvestMonitor


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Migrate existing datasets to global mode by backfilling country information'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be processed without making changes',
        )
        
        parser.add_argument(
            '--batch-size',
            type=int,
            default=100,
            help='Number of datasets to process per batch (default: 100)',
        )
        
        parser.add_argument(
            '--data-source',
            type=str,
            help='Process datasets from specific data source only',
        )
        
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force processing even if global mode is not configured',
        )
        
        parser.add_argument(
            '--limit',
            type=int,
            help='Maximum number of datasets to process',
        )
        
        parser.add_argument(
            '--verify-countries',
            action='store_true',
            help='Verify existing country assignments are correct',
        )
        
        parser.add_argument(
            '--recalculate-all',
            action='store_true',
            help='Force recalculation of all country data regardless of existing values',
        )
        
        parser.add_argument(
            '--performance-test',
            action='store_true',
            help='Run with enhanced monitoring and performance tracking',
        )
        
        parser.add_argument(
            '--create-indexes',
            action='store_true',
            help='Create database indexes for global mode queries (run separately in production)',
        )
        
        parser.add_argument(
            '--strict-service-check',
            action='store_true',
            help='Fail if GlobalGazetteer appears empty rather than just warning',
        )
    
    def handle(self, *args, **options):
        """Main command handler"""
        # Validate preconditions
        self._validate_preconditions(options)
        
        # Initialize monitoring
        monitor = HarvestMonitor(
            operation_name='migrate_datasets_to_global',
            enhanced_monitoring=options['performance_test']
        )
        
        with monitor:
            try:
                self.stdout.write(
                    self.style.SUCCESS('Starting dataset migration to global mode...')
                )
                
                # Create indexes if requested
                if options['create_indexes']:
                    self._create_global_indexes(options['dry_run'])
                
                # Get datasets that need processing
                datasets_queryset = self._get_datasets_to_process(options)
                total_count = datasets_queryset.count()
                
                monitor.add_custom_metric('total_datasets', total_count)
                
                self.stdout.write(f'Found {total_count} datasets to process')
                
                if options['dry_run']:
                    self._run_dry_run(datasets_queryset, monitor, options)
                else:
                    self._run_migration(datasets_queryset, monitor, options)
                
                # Verify results
                if not options['dry_run']:
                    self._verify_migration_results(monitor)
                
                monitor.print_summary(out=self.stdout)
                
                self.stdout.write(
                    self.style.SUCCESS('✓ Dataset migration completed successfully')
                )
                
            except Exception as e:
                monitor.increment('errors')
                self.stdout.write(
                    self.style.ERROR(f'✗ Migration failed: {e}')
                )
                raise
    
    def _validate_service_availability(self, options: Dict[str, Any]):
        """Validate that country detection service is available with timeout and health check"""
        from ...datasets_models import GlobalGazetteer
        
        # First, quick health check of the database connectivity
        try:
            # Fast query to check if GlobalGazetteer table is accessible
            gazetteer_count = GlobalGazetteer.objects.only('id').first()
            if gazetteer_count is None:
                error_msg = "GlobalGazetteer appears to be empty - no data available for country detection"
                if options.get('strict_service_check'):
                    raise CommandError(error_msg)
                else:
                    logger.warning(error_msg)
        except Exception as e:
            raise CommandError(f"GlobalGazetteer database connectivity issue: {e}")
        
        # Then validate the service with a simple bbox query
        try:
            service = GlobalCountryDetectionService()
            # Test with a small bbox around London to ensure service works
            countries = service.detect_countries_from_bbox(-1.0, 50.0, 1.0, 52.0)
            if not countries:
                logger.warning("Service validation returned no countries for test bbox around London")
        except Exception as e:
            raise CommandError(f"Country detection service validation failed: {e}")
    
    def _validate_preconditions(self, options: Dict[str, Any]):
        """Validate that migration can proceed"""
        # Check if global mode is configured (unless forced)
        if not options['force']:
            harvester_configs = getattr(settings, 'HARVESTER_CONFIGS', {})
            default_config = harvester_configs.get('default', {})
            geo_mode = default_config.get('geo_mode', 'uk_only')
            
            if geo_mode == 'uk_only':
                raise CommandError(
                    'System is still in UK-only mode. Use --force to override or '
                    'configure global mode in HARVESTER_CONFIGS'
                )
        
        # Only check service if we will actually run detection
        # Skip for dry-runs unless --verify-countries is specified
        if not options.get('dry_run') or options.get('verify_countries'):
            try:
                self._validate_service_availability(options)
            except Exception as e:
                raise CommandError(f'Country detection service unavailable: {e}')
    
    def _get_datasets_to_process(self, options: Dict[str, Any]) -> 'QuerySet':
        """Get queryset of datasets that need country detection"""
        queryset = Dataset.objects.all()
        
        # Filter by data source if specified
        if options['data_source']:
            try:
                data_source = DataSource.objects.get(name=options['data_source'])
                queryset = queryset.filter(data_source=data_source)
            except DataSource.DoesNotExist:
                raise CommandError(f'Data source "{options["data_source"]}" not found')
        
        # Filter datasets that need country detection
        if options['recalculate_all']:
            # Process all datasets
            pass
        elif options['verify_countries']:
            # Process datasets that have countries_covered to verify
            queryset = queryset.exclude(
                Q(countries_covered__isnull=True) | Q(countries_covered=[])
            )
        else:
            # Process datasets missing country information
            # Use direct array comparison for better PostgreSQL compatibility
            queryset = queryset.filter(
                Q(countries_covered__isnull=True) | Q(countries_covered=[])
            )
        
        # Apply ordering and select_related before limit
        queryset = queryset.order_by('id').select_related('data_source')
        
        # Apply limit if specified
        if options['limit']:
            queryset = queryset[:options['limit']]
        
        return queryset
    
    def _run_dry_run(self, datasets_queryset, monitor, options: Dict[str, Any]):
        """Run in dry-run mode to show what would be processed"""
        self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))
        
        # Show sample datasets
        sample_datasets = datasets_queryset[:10]
        
        self.stdout.write('\nSample datasets that would be processed:')
        self.stdout.write('-' * 60)
        
        # Only initialise service and run detection if verification is requested
        service = None
        sample_times = []
        if options.get('verify_countries'):
            service = GlobalCountryDetectionService()
        
        for dataset in sample_datasets:
            self.stdout.write(f'Dataset: {dataset.title[:50]}...')
            self.stdout.write(f'  ID: {dataset.id}')
            self.stdout.write(f'  Data Source: {dataset.data_source.name if dataset.data_source else "None"}')
            self.stdout.write(f'  Current Countries: {dataset.countries_covered or "None"}')
            
            # Try country detection if service available and bbox available
            if service and all([dataset.bbox_west is not None, dataset.bbox_south is not None, dataset.bbox_east is not None, dataset.bbox_north is not None]):
                try:
                    start_time = time.time()
                    detected_countries = service.detect_countries_from_bbox(
                        dataset.bbox_west, dataset.bbox_south,
                        dataset.bbox_east, dataset.bbox_north
                    )
                    detection_time = time.time() - start_time
                    sample_times.append(detection_time)
                    
                    self.stdout.write(f'  Detected Countries: {detected_countries} ({detection_time:.3f}s)')
                except Exception as e:
                    self.stdout.write(f'  Detection Error: {e}')
            elif not service:
                self.stdout.write('  Country detection skipped (use --verify-countries to enable)')
            else:
                self.stdout.write('  No bbox available for detection')
            
            self.stdout.write('')
        
        # Show processing plan with improved time estimate
        total_datasets = datasets_queryset.count()
        batch_size = options['batch_size']
        num_batches = (total_datasets + batch_size - 1) // batch_size
        
        # Calculate estimated time based on sample if available
        if sample_times:
            avg_detection_time = sum(sample_times) / len(sample_times)
            estimated_total_time = total_datasets * avg_detection_time
            time_estimate = f'{estimated_total_time:.1f} seconds (based on {len(sample_times)} samples)'
        else:
            # Fallback estimate
            time_estimate = f'{num_batches * 2} seconds (rough estimate)'
        
        self.stdout.write(f'\nProcessing Plan:')
        self.stdout.write(f'  Total Datasets: {total_datasets}')
        self.stdout.write(f'  Batch Size: {batch_size}')
        self.stdout.write(f'  Number of Batches: {num_batches}')
        self.stdout.write(f'  Estimated Time: {time_estimate}')
    
    def _run_migration(self, datasets_queryset, monitor, options: Dict[str, Any]):
        """Run the actual migration"""
        service = GlobalCountryDetectionService()
        batch_size = options['batch_size']
        
        total_datasets = datasets_queryset.count()
        
        for batch_start in range(0, total_datasets, batch_size):
            batch_end = min(batch_start + batch_size, total_datasets)
            # Use slicing on queryset to avoid loading all data into memory
            batch_datasets = list(datasets_queryset[batch_start:batch_end])
            batch_number = (batch_start // batch_size) + 1
            
            monitor.start_batch(batch_number, len(batch_datasets))
            
            try:
                # Use short-lived transaction per batch to ensure consistency while avoiding long locks
                # Each batch is processed atomically but keeps transaction scope minimal
                with transaction.atomic():
                    processed_count, error_count = self._process_batch(
                        batch_datasets, service, monitor, options
                    )
                
                monitor.end_batch(processed_count, error_count)
                
                # Progress reporting every 10 batches
                if batch_number % 10 == 0 or batch_end >= total_datasets:
                    progress = (batch_end / total_datasets) * 100
                    datasets_seen = monitor.metrics.get('datasets_seen', 0)
                    datasets_updated = monitor.metrics.get('datasets_processed', 0)
                    
                    # Calculate separate rates for seen and updated datasets
                    duration = max(monitor.get_duration(), 1e-9)  # Avoid division by zero
                    seen_rate = datasets_seen / duration
                    updated_rate = datasets_updated / duration
                    
                    self.stdout.write(
                        f'Progress: {batch_end}/{total_datasets} ({progress:.1f}%) - '
                        f'Seen: {datasets_seen}, Updated: {datasets_updated} - '
                        f'Rate: {updated_rate:.1f} upd/s, {seen_rate:.1f} seen/s'
                    )
                    
            except Exception as e:
                monitor.increment('batch_errors')
                logger.error(f'Batch {batch_number} failed: {e}')
                # Continue with next batch
                continue
    
    def _process_batch(self, batch_datasets: List[Dataset], service: GlobalCountryDetectionService, 
                      monitor, options: Dict[str, Any]) -> tuple:
        """Process a single batch of datasets"""
        processed_count = 0
        error_count = 0
        
        for dataset in batch_datasets:
            # Increment datasets seen counter for more accurate progress tracking
            monitor.increment('datasets_seen')
            try:
                # Skip if no bbox available
                if not all([dataset.bbox_west is not None, dataset.bbox_south is not None, dataset.bbox_east is not None, dataset.bbox_north is not None]):
                    monitor.increment('skipped_no_bbox')
                    continue
                
                # Detect countries
                detected_countries = service.detect_countries_from_bbox(
                    dataset.bbox_west, dataset.bbox_south,
                    dataset.bbox_east, dataset.bbox_north
                )
                
                # Update dataset
                if detected_countries:
                    # Enhanced verification comparing old vs new country assignments
                    if options['verify_countries'] and dataset.countries_covered:
                        original_countries = set(dataset.countries_covered)
                        detected_countries_set = set(detected_countries)
                        
                        # Check for differences
                        if original_countries != detected_countries_set:
                            lost_countries = original_countries - detected_countries_set
                            gained_countries = detected_countries_set - original_countries
                            
                            if lost_countries or gained_countries:
                                logger.warning(
                                    f'Dataset {dataset.id} country mismatch - '
                                    f'Lost: {sorted(lost_countries)}, Gained: {sorted(gained_countries)}'
                                )
                                monitor.increment('verification_mismatches')
                                
                                # Special case for GBR loss
                                if 'GBR' in lost_countries:
                                    monitor.increment('uk_verification_warnings')
                    
                    dataset.countries_covered = detected_countries
                    dataset.save(update_fields=['countries_covered'])
                    
                    monitor.increment('datasets_processed')
                    monitor.increment('countries_detected', len(detected_countries))
                    processed_count += 1
                else:
                    monitor.increment('no_countries_detected')
                    
            except Exception as e:
                logger.error(f'Error processing dataset {dataset.id}: {e}')
                monitor.increment('processing_errors')
                error_count += 1
        
        return processed_count, error_count
    
    def _create_global_indexes(self, dry_run: bool = False):
        """Create database indexes for global mode queries"""
        from django.db import connection
        
        indexes = [
            # Index for common public dataset queries
            ('idx_datasets_dataset_is_public',
             'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_is_public '
             'ON datasets_dataset (is_public) WHERE is_public = true;'),
            
            # Compound index on status fields
            ('idx_datasets_dataset_public_available', 
             'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_public_available '
             'ON datasets_dataset (is_public, is_available) '
             'WHERE is_public = true AND is_available = true;'),
            
            # Temporal range index (with NULL handling)
            ('idx_datasets_dataset_temporal_range_gist',
             'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_temporal_range_gist '
             'ON datasets_dataset USING GIST (tsrange(COALESCE(temporal_start, \'-infinity\'::timestamp), COALESCE(temporal_end, \'infinity\'::timestamp))) '
             'WHERE temporal_start IS NOT NULL OR temporal_end IS NOT NULL;'),
            
            # Data source filtering
            ('idx_datasets_dataset_data_source_status',
             'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_data_source_status '
             'ON datasets_dataset (data_source_id, harvest_status, is_public);'),
            
            # Country coverage with status (canonical GIN index for countries_covered)
            # Note: General countries_covered index removed in migration 0005 to avoid duplication
            ('idx_datasets_dataset_countries_status_gin',
             'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_countries_status_gin '
             'ON datasets_dataset USING GIN (countries_covered) '
             'WHERE is_public = true AND is_available = true;'),
            
            # Metadata completeness (standard btree with NULL filter)
            ('idx_datasets_dataset_completeness_score',
             'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_completeness_score '
             'ON datasets_dataset (metadata_completeness_score) '
             'WHERE metadata_completeness_score IS NOT NULL;'),
            
            # Last updated for cache invalidation
            ('idx_datasets_dataset_last_updated',
             'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_last_updated '
             'ON datasets_dataset (last_updated);'),
            
            # Data type filtering
            ('idx_datasets_dataset_data_type_public',
             'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_data_type_public '
             'ON datasets_dataset (data_type, is_public) WHERE is_public = true;'),
        ]
        
        # IMPORTANT: This flag is for local development and testing only!
        # In production, indexes should be created via migrations to ensure proper coordination
        self.stdout.write(
            self.style.WARNING(
                'WARNING: --create-indexes flag is for development/testing only. '
                'Production deployments should use migrations for index creation.'
            )
        )
        
        if dry_run:
            self.stdout.write('DRY RUN: Would create the following indexes:')
            for index_name, sql in indexes:
                self.stdout.write(f'  {index_name}')
            return
        
        self.stdout.write('Creating database indexes for global mode...')
        
        with connection.cursor() as cursor:
            for index_name, sql in indexes:
                try:
                    # Check if index already exists
                    cursor.execute(
                        "SELECT 1 FROM pg_indexes WHERE indexname = %s",
                        [index_name]
                    )
                    if cursor.fetchone():
                        self.stdout.write(f'  Index {index_name} already exists, skipping')
                        continue
                    
                    self.stdout.write(f'  Creating index {index_name}...')
                    cursor.execute(sql)
                    self.stdout.write(f'  ✓ Created {index_name}')
                    
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'  ✗ Failed to create {index_name}: {e}')
                    )
        
        self.stdout.write('Index creation completed')
    
    def _verify_migration_results(self, monitor):
        """Verify migration results and generate summary"""
        # Count datasets with countries
        datasets_with_countries = Dataset.objects.exclude(
            Q(countries_covered__isnull=True) | Q(countries_covered=[])
        ).count()
        
        datasets_without_countries = Dataset.objects.filter(
            Q(countries_covered__isnull=True) | Q(countries_covered=[])
        ).count()
        
        # Check UK datasets
        uk_datasets = Dataset.objects.filter(countries_covered__contains=['GBR']).count()
        
        monitor.add_custom_metric('final_datasets_with_countries', datasets_with_countries)
        monitor.add_custom_metric('final_datasets_without_countries', datasets_without_countries)
        monitor.add_custom_metric('final_uk_datasets', uk_datasets)
        
        self.stdout.write('\nMigration Results:')
        self.stdout.write(f'  Datasets with countries: {datasets_with_countries}')
        self.stdout.write(f'  Datasets without countries: {datasets_without_countries}')
        self.stdout.write(f'  UK datasets (with GBR): {uk_datasets}')
        
        if datasets_without_countries > 0:
            self.stdout.write(
                self.style.WARNING(
                    f'Warning: {datasets_without_countries} datasets still lack country information. '
                    'These may need manual review.'
                )
            )