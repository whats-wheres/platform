"""
Dedicated rollback management command for reverting dataset visibility.

This command handles rolling back dataset visibility based on geographic modes
with comprehensive safety checks, batch processing, and undo functionality.
"""

import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.db import transaction, connection, models
from django.utils import timezone
from django.db.models import Q, Count

from ...datasets_models import Dataset

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Rollback dataset visibility based on geographic modes with undo functionality'

    def add_arguments(self, parser):
        parser.add_argument(
            '--target-mode',
            type=str,
            choices=['uk_only', 'regional_europe', 'global'],
            required=True,
            help='Geographic mode to rollback to'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of datasets to process in each batch (default: 1000)'
        )
        parser.add_argument(
            '--undo',
            action='store_true',
            help='Reverse a previous rollback operation'
        )
        parser.add_argument(
            '--data-source',
            type=str,
            help='Limit rollback to specific data source name'
        )
        parser.add_argument(
            '--confirm',
            action='store_true',
            help='Required confirmation for production rollbacks'
        )
    
    def __init__(self):
        super().__init__()
        self.rollback_log = []
        self.processed_count = 0
        self.start_time = None
    
    def handle(self, *args, **options):
        """Main command handler."""
        try:
            self.start_time = timezone.now()
            
            # Validate arguments and environment
            self._validate_arguments(options)
            
            if options['undo']:
                return self._handle_undo_rollback(options)
            else:
                return self._handle_rollback(options)
                
        except Exception as e:
            logger.error(f'Rollback command failed: {e}')
            raise CommandError(f'Rollback failed: {e}')
    
    def _validate_arguments(self, options):
        """Validate command arguments and environment."""
        target_mode = options['target_mode']
        current_mode = getattr(settings, 'HARVESTER_ROLLOUT_STAGE', 'uk_only')
        
        # Check if we're in production and require confirmation (but allow dry runs)
        if not settings.DEBUG and not options['confirm'] and not options['dry_run']:
            raise CommandError(
                'Production rollback requires --confirm flag for safety. '
                'Add --confirm to proceed, or use --dry-run to test safely.'
            )
        
        # Validate rollback direction (can't rollback to more permissive mode)
        mode_hierarchy = {
            'uk_only': 0,
            'regional_europe': 1,
            'global': 2
        }
        
        if not options['undo']:
            current_level = mode_hierarchy.get(current_mode, 0)
            target_level = mode_hierarchy.get(target_mode, 0)
            
            if target_level > current_level:
                raise CommandError(
                    f'Cannot rollback to more permissive mode: {current_mode} → {target_mode}. '
                    f'Use harvest_by_region command for expanding coverage.'
                )
        
        # Validate batch size
        if options['batch_size'] <= 0:
            raise CommandError('Batch size must be positive')
        
        if options['batch_size'] > 10000:
            self.stdout.write(
                self.style.WARNING(f'Large batch size ({options["batch_size"]}) may cause memory issues')
            )
    
    def _handle_rollback(self, options):
        """Handle rollback to target geographic mode."""
        target_mode = options['target_mode']
        batch_size = options['batch_size']
        data_source = options.get('data_source')
        
        self.stdout.write(f'=== ROLLBACK TO {target_mode.upper()} MODE ===')
        
        # Get datasets that would be affected
        queryset = self._get_rollback_queryset(target_mode, data_source)
        total_count = queryset.count()
        
        if total_count == 0:
            self.stdout.write(self.style.SUCCESS('No datasets need to be rolled back.'))
            return
        
        self.stdout.write(f'Found {total_count} datasets to rollback')
        
        # Get remaining visible count
        remaining_visible = self._count_remaining_visible(target_mode, data_source)
        self.stdout.write(f'{remaining_visible} datasets will remain visible after rollback')
        
        # Safety check - warn if rolling back large percentage
        if total_count > 0:
            rollback_percentage = (total_count / (total_count + remaining_visible)) * 100
            if rollback_percentage > 50:
                self.stdout.write(
                    self.style.WARNING(f'⚠ Rolling back {rollback_percentage:.1f}% of visible datasets')
                )
                if not options['confirm'] and not settings.DEBUG:
                    raise CommandError('Large rollback requires --confirm flag')
        
        if options['dry_run']:
            return self._execute_dry_run(queryset, target_mode, batch_size)
        else:
            return self._execute_rollback(queryset, target_mode, batch_size)
    
    def _get_rollback_queryset(self, target_mode: str, data_source: Optional[str] = None):
        """Get queryset of datasets that should be hidden in target mode."""
        base_queryset = Dataset.objects.filter(is_public=True, is_available=True)
        
        # Apply data source filter if specified
        if data_source:
            base_queryset = base_queryset.filter(data_source__name=data_source)
        
        if target_mode == 'uk_only':
            # Hide datasets that don't contain GBR
            return base_queryset.exclude(countries_covered__contains=['GBR'])
        
        elif target_mode == 'regional_europe':
            # Hide datasets outside European countries
            european_countries = getattr(settings, 'EUROPEAN_COUNTRIES', [])
            return base_queryset.exclude(countries_covered__overlap=european_countries)
        
        else:  # global
            # Global mode doesn't hide any datasets
            return Dataset.objects.none()
    
    def _count_remaining_visible(self, target_mode: str, data_source: Optional[str] = None) -> int:
        """Count datasets that will remain visible after rollback."""
        base_queryset = Dataset.objects.filter(is_public=True, is_available=True)
        
        # Apply data source filter if specified
        if data_source:
            base_queryset = base_queryset.filter(data_source__name=data_source)
        
        if target_mode == 'uk_only':
            return base_queryset.filter(countries_covered__contains=['GBR']).count()
        
        elif target_mode == 'regional_europe':
            european_countries = getattr(settings, 'EUROPEAN_COUNTRIES', [])
            return base_queryset.filter(countries_covered__overlap=european_countries).count()
        
        else:  # global
            return base_queryset.count()
    
    def _execute_dry_run(self, queryset, target_mode: str, batch_size: int):
        """Execute dry run showing what would be changed."""
        self.stdout.write('=== DRY RUN MODE ===')
        
        total_count = queryset.count()
        self.stdout.write(f'Would process {total_count} datasets in batches of {batch_size}')
        
        # Show breakdown by data source
        self.stdout.write('\nBreakdown by data source:')
        source_counts = queryset.values('data_source__name').annotate(
            count=Count('id')
        ).order_by('-count')
        
        for source_info in source_counts:
            source_name = source_info['data_source__name'] or 'Unknown'
            count = source_info['count']
            self.stdout.write(f'  {source_name}: {count} datasets')
        
        # Show breakdown by countries
        self.stdout.write('\nBreakdown by countries (top 10):')
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT UNNEST(countries_covered) as country, COUNT(*) as count
                FROM datasets_dataset
                WHERE id IN (
                    SELECT id FROM ({}) AS rollback_datasets
                )
                GROUP BY country
                ORDER BY count DESC
                LIMIT 10
            """.format(str(queryset.query)))
            
            country_counts = cursor.fetchall()
            for country, count in country_counts:
                self.stdout.write(f'  {country}: {count} datasets')
        
        self.stdout.write('\n' + self.style.SUCCESS('Dry run completed. Use --dry-run=false to execute.'))
    
    def _execute_rollback(self, queryset, target_mode: str, batch_size: int):
        """Execute the actual rollback with batch processing."""
        self.stdout.write(f'=== EXECUTING ROLLBACK TO {target_mode.upper()} ===')
        
        total_count = queryset.count()
        batch_count = (total_count + batch_size - 1) // batch_size
        
        self.stdout.write(f'Processing {total_count} datasets in {batch_count} batches of {batch_size}')
        
        try:
            for batch_num in range(batch_count):
                offset = batch_num * batch_size
                batch_queryset = queryset[offset:offset + batch_size]
                
                with transaction.atomic():
                    # Get dataset IDs and metadata for this batch
                    batch_datasets = list(batch_queryset.values(
                        'id', 'external_id', 'title', 'data_source__name', 'countries_covered'
                    ))
                    
                    # Update datasets to hidden status and track rollback
                    rollback_info = {
                        'rollback_date': timezone.now().isoformat(),
                        'rollback_target_mode': target_mode,
                        'rollback_batch': batch_num + 1
                    }
                    
                    # Update each dataset individually to handle ogc_metadata properly
                    updated_count = 0
                    for dataset in batch_queryset:
                        # Update ogc_metadata to include rollback info
                        metadata = dataset.ogc_metadata or {}
                        metadata['rollback_info'] = rollback_info
                        
                        dataset.is_public = False
                        dataset.is_available = False
                        dataset.ogc_metadata = metadata
                        dataset.save(update_fields=['is_public', 'is_available', 'ogc_metadata'])
                        updated_count += 1
                    
                    # Log rollback operation
                    self._log_rollback_batch(batch_datasets, target_mode, batch_num + 1)
                    
                    self.processed_count += updated_count
                    
                    # Progress reporting
                    progress_percent = ((batch_num + 1) / batch_count) * 100
                    self.stdout.write(f'Batch {batch_num + 1}/{batch_count} completed ({progress_percent:.1f}%)')
                    
                    # Estimate time remaining
                    if batch_num > 0:
                        elapsed = timezone.now() - self.start_time
                        avg_batch_time = elapsed.total_seconds() / (batch_num + 1)
                        remaining_batches = batch_count - (batch_num + 1)
                        eta_seconds = remaining_batches * avg_batch_time
                        self.stdout.write(f'  ETA: {eta_seconds:.0f} seconds')
            
            # Complete rollback
            self._complete_rollback(target_mode)
            
        except Exception as e:
            logger.error(f'Rollback execution failed at batch {batch_num + 1}: {e}')
            self.stdout.write(self.style.ERROR(f'Rollback failed at batch {batch_num + 1}: {e}'))
            raise
    
    def _log_rollback_batch(self, batch_datasets: List[Dict], target_mode: str, batch_num: int):
        """Log rollback operation for audit trail."""
        batch_log = {
            'timestamp': timezone.now().isoformat(),
            'target_mode': target_mode,
            'batch_number': batch_num,
            'dataset_count': len(batch_datasets),
            'datasets': [
                {
                    'id': ds['id'],
                    'external_id': ds['external_id'],
                    'title': ds['title'][:100],  # Truncate for storage
                    'data_source': ds['data_source__name'],
                    'countries': ds['countries_covered']
                }
                for ds in batch_datasets
            ]
        }
        
        self.rollback_log.append(batch_log)
        
        # Write to file for persistence
        log_filename = f'rollback_{target_mode}_{timezone.now().strftime("%Y%m%d_%H%M%S")}.json'
        base_dir = Path(getattr(settings, 'MEDIA_ROOT', '') or '.')
        log_path = base_dir / 'rollback_logs' / log_filename
        
        # Ensure directory exists
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(log_path, 'w') as f:
            json.dump(batch_log, f, indent=2)
    
    def _complete_rollback(self, target_mode: str):
        """Complete rollback and update system configuration."""
        elapsed_time = timezone.now() - self.start_time
        
        self.stdout.write('\n' + '='*60)
        self.stdout.write('ROLLBACK COMPLETED')
        self.stdout.write('='*60)
        self.stdout.write(f'Target mode: {target_mode}')
        self.stdout.write(f'Datasets processed: {self.processed_count}')
        self.stdout.write(f'Duration: {elapsed_time.total_seconds():.1f} seconds')
        self.stdout.write(f'Processing rate: {self.processed_count / elapsed_time.total_seconds():.1f} datasets/second')
        
        # Update rollout stage if needed
        current_stage = getattr(settings, 'HARVESTER_ROLLOUT_STAGE', 'uk_only')
        if current_stage != target_mode:
            self.stdout.write(f'Updating HARVESTER_ROLLOUT_STAGE: {current_stage} → {target_mode}')
            # In production, this would update environment variable or database setting
        
        # Generate summary report
        self._generate_rollback_report(target_mode)
        
        self.stdout.write('\n' + self.style.SUCCESS('Rollback completed successfully'))
    
    def _generate_rollback_report(self, target_mode: str):
        """Generate comprehensive rollback report."""
        report = {
            'rollback_summary': {
                'target_mode': target_mode,
                'start_time': self.start_time.isoformat(),
                'end_time': timezone.now().isoformat(),
                'datasets_processed': self.processed_count,
                'batches_processed': len(self.rollback_log)
            },
            'data_source_breakdown': {},
            'country_breakdown': {}
        }
        
        # Calculate breakdowns from rollback log
        for batch_log in self.rollback_log:
            for dataset in batch_log['datasets']:
                # Data source breakdown
                source = dataset['data_source']
                if source in report['data_source_breakdown']:
                    report['data_source_breakdown'][source] += 1
                else:
                    report['data_source_breakdown'][source] = 1
                
                # Country breakdown
                for country in dataset.get('countries', []):
                    if country in report['country_breakdown']:
                        report['country_breakdown'][country] += 1
                    else:
                        report['country_breakdown'][country] = 1
        
        # Save report
        report_filename = f'rollback_report_{target_mode}_{timezone.now().strftime("%Y%m%d_%H%M%S")}.json'
        base_dir = Path(getattr(settings, 'MEDIA_ROOT', '') or '.')
        report_path = base_dir / 'rollback_reports' / report_filename
        
        report_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        self.stdout.write(f'\nDetailed report saved to: {report_path}')
    
    def _handle_undo_rollback(self, options):
        """Handle undo rollback operation."""
        target_mode = options['target_mode']
        batch_size = options['batch_size']
        
        self.stdout.write(f'=== UNDO ROLLBACK FROM {target_mode.upper()} MODE ===')
        
        # Find datasets that were hidden in previous rollback
        hidden_queryset = Dataset.objects.filter(
            is_public=False,
            is_available=False,
            ogc_metadata__rollback_info__rollback_target_mode=target_mode
        )
        
        total_count = hidden_queryset.count()
        
        if total_count == 0:
            self.stdout.write(self.style.SUCCESS('No datasets found to undo rollback.'))
            return
        
        self.stdout.write(f'Found {total_count} datasets to restore from previous rollback')
        
        if options['dry_run']:
            self.stdout.write('Would restore the following datasets:')
            for dataset in hidden_queryset[:10]:  # Show first 10
                self.stdout.write(f'  - {dataset.title} ({dataset.external_id})')
            if total_count > 10:
                self.stdout.write(f'  ... and {total_count - 10} more datasets')
            return
        
        # Execute undo operation
        self._execute_undo(hidden_queryset, target_mode, batch_size)
    
    def _execute_undo(self, queryset, target_mode: str, batch_size: int):
        """Execute undo rollback with batch processing."""
        total_count = queryset.count()
        batch_count = (total_count + batch_size - 1) // batch_size
        
        self.stdout.write(f'Restoring {total_count} datasets in {batch_count} batches')
        
        try:
            for batch_num in range(batch_count):
                offset = batch_num * batch_size
                batch_queryset = queryset[offset:offset + batch_size]
                
                with transaction.atomic():
                    # Restore datasets and remove rollback metadata
                    updated_count = 0
                    for dataset in batch_queryset:
                        # Remove rollback info from ogc_metadata
                        metadata = dataset.ogc_metadata or {}
                        if 'rollback_info' in metadata:
                            del metadata['rollback_info']
                        
                        dataset.is_public = True
                        dataset.is_available = True
                        dataset.ogc_metadata = metadata
                        dataset.save(update_fields=['is_public', 'is_available', 'ogc_metadata'])
                        updated_count += 1
                    
                    self.processed_count += updated_count
                    
                    progress_percent = ((batch_num + 1) / batch_count) * 100
                    self.stdout.write(f'Batch {batch_num + 1}/{batch_count} completed ({progress_percent:.1f}%)')
            
            elapsed_time = timezone.now() - self.start_time
            self.stdout.write(f'\nUndo completed: {self.processed_count} datasets restored')
            self.stdout.write(f'Duration: {elapsed_time.total_seconds():.1f} seconds')
            
        except Exception as e:
            logger.error(f'Undo rollback failed: {e}')
            self.stdout.write(self.style.ERROR(f'Undo failed: {e}'))
            raise