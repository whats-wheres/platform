"""
Django management command to run auto-classification enrichment on existing datasets.

This command processes datasets in batches to add geographic classifications based on
GlobalGazetteer analysis, with comprehensive options for filtering, validation, and
progress tracking.

Usage:
    python manage.py enrich_geographic_classifications
    python manage.py enrich_geographic_classifications --sources=os,usgs --dry-run
    python manage.py enrich_geographic_classifications --batch-size=50 --confidence=0.7
"""

import logging
import time
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.db.models import Q, Count

from ...models.normalized_schema import (
    Dataset, DatasetClassification, Classification, Country
)
from ...utils.auto_classification import GeographicFeatureAnalyzer, auto_classify_datasets_batch
from core.models import DataSource

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Enrich datasets with geographic classifications based on GlobalGazetteer analysis'
    
    def add_arguments(self, parser):
        # Dataset selection options
        parser.add_argument(
            '--sources',
            type=str,
            nargs='+',
            help='Data sources to process (e.g., os, usgs, cmr, osm)',
        )
        
        parser.add_argument(
            '--data-types',
            type=str,
            nargs='+',
            help='Data types to process (e.g., raster, vector, tabular)',
        )
        
        parser.add_argument(
            '--dataset-ids',
            type=str,
            nargs='+',
            help='Specific dataset IDs to process',
        )
        
        parser.add_argument(
            '--since',
            type=str,
            help='Process datasets created/modified since date (YYYY-MM-DD)',
        )
        
        parser.add_argument(
            '--limit',
            type=int,
            help='Maximum number of datasets to process',
        )
        
        # Processing options
        parser.add_argument(
            '--batch-size',
            type=int,
            default=100,
            help='Number of datasets to process per batch (default: 100)',
        )
        
        parser.add_argument(
            '--confidence-threshold',
            type=float,
            default=0.6,
            help='Minimum confidence threshold for classifications (default: 0.6)',
        )
        
        parser.add_argument(
            '--skip-classified',
            action='store_true',
            help='Skip datasets that already have classifications',
        )
        
        parser.add_argument(
            '--spatial-only',
            action='store_true',
            help='Only process datasets with spatial coverage',
        )
        
        # Execution options
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview classifications without saving to database',
        )
        
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force processing even if recent enrichment exists',
        )
        
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Enable verbose output with detailed progress',
        )
        
        # Performance options
        parser.add_argument(
            '--max-time',
            type=int,
            help='Maximum runtime in minutes before stopping',
        )
        
        parser.add_argument(
            '--parallel',
            action='store_true',
            help='Enable parallel processing (experimental)',
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        start_time = time.time()
        
        # Configure logging level
        if options['verbose']:
            logging.getLogger('datasets.utils.auto_classification').setLevel(logging.DEBUG)
        
        self.stdout.write(
            self.style.SUCCESS('Starting geographic classification enrichment...')
        )
        
        try:
            # Build dataset queryset
            queryset = self.build_dataset_queryset(options)
            total_datasets = queryset.count()
            
            if total_datasets == 0:
                self.stdout.write(self.style.WARNING('No datasets match the specified criteria'))
                return
            
            self.stdout.write(f'Found {total_datasets} datasets to process')
            
            if options['dry_run']:
                self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be saved'))
            
            # Process datasets in batches
            results = self.process_datasets(queryset, options, start_time)
            
            # Generate summary report
            self.generate_summary_report(results, start_time, options)
            
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING('\\nProcessing interrupted by user'))
            raise CommandError('Processing was interrupted')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error during processing: {e}'))
            logger.error(f"Command error: {e}", exc_info=True)
            raise CommandError(f'Processing failed: {e}')
    
    def build_dataset_queryset(self, options):
        """Build queryset based on command options."""
        queryset = Dataset.objects.select_related('coverage', 'data_source')
        
        # Filter by data sources
        if options['sources']:
            queryset = queryset.filter(data_source__name__in=options['sources'])
        
        # Filter by data types
        if options['data_types']:
            queryset = queryset.filter(data_type__in=options['data_types'])
        
        # Filter by specific IDs
        if options['dataset_ids']:
            queryset = queryset.filter(id__in=options['dataset_ids'])
        
        # Filter by creation/modification date
        if options['since']:
            try:
                since_date = datetime.strptime(options['since'], '%Y-%m-%d').date()
                queryset = queryset.filter(
                    Q(created_at__date__gte=since_date) | Q(updated_at__date__gte=since_date)
                )
            except ValueError:
                raise CommandError('Invalid date format. Use YYYY-MM-DD')
        
        # Skip datasets that already have classifications
        if options['skip_classified']:
            queryset = queryset.annotate(
                classification_count=Count('classification_links')
            ).filter(classification_count=0)
        
        # Only datasets with spatial coverage
        if options['spatial_only']:
            queryset = queryset.filter(coverage__geometry__isnull=False)
        
        # Apply limit if specified
        if options['limit']:
            queryset = queryset[:options['limit']]
        
        return queryset.order_by('id')  # Consistent ordering for batch processing
    
    def process_datasets(self, queryset, options, start_time):
        """Process datasets in batches."""
        batch_size = options['batch_size']
        confidence_threshold = options['confidence_threshold']
        dry_run = options['dry_run']
        max_time = options.get('max_time')
        
        # Initialize analyzer
        analyzer = GeographicFeatureAnalyzer(
            confidence_threshold=confidence_threshold,
            min_feature_count=3
        )
        
        # Process statistics
        stats = {
            'total_processed': 0,
            'successful': 0,
            'suggestions_generated': 0,
            'classifications_added': 0,
            'errors': 0,
            'skipped': 0,
            'batches_processed': 0,
            'average_suggestions_per_dataset': 0.0,
            'processing_times': []
        }
        
        total_count = queryset.count()
        batch_count = (total_count + batch_size - 1) // batch_size
        
        self.stdout.write(f'Processing {total_count} datasets in {batch_count} batches')
        
        for batch_num in range(batch_count):
            # Check time limit
            if max_time:
                elapsed_minutes = (time.time() - start_time) / 60
                if elapsed_minutes >= max_time:
                    self.stdout.write(
                        self.style.WARNING(f'Time limit ({max_time}min) reached, stopping...')
                    )
                    break
            
            batch_start_time = time.time()
            offset = batch_num * batch_size
            batch = queryset[offset:offset + batch_size]
            
            self.stdout.write(f'\\nProcessing batch {batch_num + 1}/{batch_count} '
                            f'(datasets {offset + 1}-{min(offset + batch_size, total_count)})')
            
            # Process current batch
            batch_results = self.process_batch(batch, analyzer, dry_run, options)
            
            # Update statistics
            self.update_stats(stats, batch_results)
            
            batch_time = time.time() - batch_start_time
            stats['processing_times'].append(batch_time)
            stats['batches_processed'] += 1
            
            # Progress update
            if options['verbose']:
                self.print_batch_summary(batch_results, batch_time)
            else:
                self.stdout.write(f'  Processed: {batch_results["processed"]}, '
                                f'Suggestions: {batch_results["suggestions_generated"]}, '
                                f'Added: {batch_results["classifications_added"]}, '
                                f'Errors: {batch_results["errors"]}')
        
        # Calculate final averages
        if stats['total_processed'] > 0:
            stats['average_suggestions_per_dataset'] = (
                stats['suggestions_generated'] / stats['total_processed']
            )
        
        return stats
    
    def process_batch(self, batch, analyzer, dry_run, options):
        """Process a single batch of datasets."""
        batch_results = {
            'processed': 0,
            'suggestions_generated': 0,
            'classifications_added': 0,
            'errors': 0,
            'skipped': 0
        }
        
        for dataset in batch:
            try:
                # Check if dataset has spatial coverage
                if not hasattr(dataset, 'coverage') or not dataset.coverage or not dataset.coverage.geometry:
                    batch_results['skipped'] += 1
                    if options['verbose']:
                        self.stdout.write(f'  Skipped dataset {dataset.id}: no spatial coverage')
                    continue
                
                # Generate classification suggestions
                suggestions = analyzer.suggest_classifications_for_dataset(dataset)
                batch_results['processed'] += 1
                batch_results['suggestions_generated'] += len(suggestions)
                
                if options['verbose'] and suggestions:
                    self.stdout.write(f'  Dataset {dataset.id}: {len(suggestions)} suggestions')
                
                # Save classifications if not dry run
                if not dry_run and suggestions:
                    added_count = self.save_classifications(dataset, suggestions)
                    batch_results['classifications_added'] += added_count
                
            except Exception as e:
                batch_results['errors'] += 1
                logger.error(f"Error processing dataset {dataset.id}: {e}")
                if options['verbose']:
                    self.stdout.write(f'  Error processing dataset {dataset.id}: {e}')
        
        return batch_results
    
    def save_classifications(self, dataset, suggestions):
        """Save classification suggestions to the database."""
        added_count = 0
        
        try:
            with transaction.atomic():
                for suggestion in suggestions:
                    # Get or create classification
                    classification, created = Classification.objects.get_or_create(
                        scheme=suggestion['scheme'],
                        code=suggestion['code'],
                        defaults={'label': suggestion['label']}
                    )
                    
                    # Create dataset-classification link if it doesn't exist
                    link, created = DatasetClassification.objects.get_or_create(
                        dataset=dataset,
                        classification=classification,
                        defaults={
                            'confidence': Decimal(str(suggestion['confidence'])),
                            'is_primary': False,
                        }
                    )
                    
                    if created:
                        added_count += 1
        
        except Exception as e:
            logger.error(f"Error saving classifications for dataset {dataset.id}: {e}")
            raise
        
        return added_count
    
    def update_stats(self, stats, batch_results):
        """Update overall statistics with batch results."""
        stats['total_processed'] += batch_results['processed']
        stats['successful'] += batch_results['processed'] - batch_results['errors']
        stats['suggestions_generated'] += batch_results['suggestions_generated']
        stats['classifications_added'] += batch_results['classifications_added']
        stats['errors'] += batch_results['errors']
        stats['skipped'] += batch_results['skipped']
    
    def print_batch_summary(self, batch_results, batch_time):
        """Print detailed batch summary."""
        self.stdout.write(f'  Batch completed in {batch_time:.1f}s:')
        self.stdout.write(f'    Processed: {batch_results["processed"]}')
        self.stdout.write(f'    Suggestions: {batch_results["suggestions_generated"]}')
        self.stdout.write(f'    Classifications added: {batch_results["classifications_added"]}')
        self.stdout.write(f'    Errors: {batch_results["errors"]}')
        self.stdout.write(f'    Skipped: {batch_results["skipped"]}')
    
    def generate_summary_report(self, stats, start_time, options):
        """Generate and display summary report."""
        total_time = time.time() - start_time
        
        self.stdout.write(f'\\n{"="*60}')
        self.stdout.write(self.style.SUCCESS('GEOGRAPHIC ENRICHMENT SUMMARY'))
        self.stdout.write(f'{"="*60}')
        
        if options['dry_run']:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes were made'))
        
        self.stdout.write(f'Total processing time: {total_time:.1f} seconds')
        self.stdout.write(f'Batches processed: {stats["batches_processed"]}')
        self.stdout.write(f'Datasets processed: {stats["total_processed"]}')
        self.stdout.write(f'Successful analyses: {stats["successful"]}')
        self.stdout.write(f'Datasets skipped: {stats["skipped"]}')
        self.stdout.write(f'Processing errors: {stats["errors"]}')
        
        self.stdout.write(f'\\nClassification Results:')
        self.stdout.write(f'  Total suggestions generated: {stats["suggestions_generated"]}')
        self.stdout.write(f'  Classifications added: {stats["classifications_added"]}')
        self.stdout.write(f'  Average suggestions per dataset: {stats["average_suggestions_per_dataset"]:.1f}')
        
        # Performance metrics
        if stats['processing_times']:
            avg_batch_time = sum(stats['processing_times']) / len(stats['processing_times'])
            self.stdout.write(f'\\nPerformance:')
            self.stdout.write(f'  Average batch processing time: {avg_batch_time:.1f}s')
            if stats['total_processed'] > 0:
                avg_per_dataset = total_time / stats['total_processed']
                self.stdout.write(f'  Average time per dataset: {avg_per_dataset:.2f}s')
        
        # Quality metrics
        if stats['total_processed'] > 0:
            success_rate = (stats['successful'] / stats['total_processed']) * 100
            self.stdout.write(f'\\nQuality Metrics:')
            self.stdout.write(f'  Success rate: {success_rate:.1f}%')
            
            if stats['suggestions_generated'] > 0:
                application_rate = (stats['classifications_added'] / stats['suggestions_generated']) * 100
                self.stdout.write(f'  Classification application rate: {application_rate:.1f}%')
        
        # Recommendations
        self.stdout.write(f'\\nRecommendations:')
        
        if stats['errors'] > 0:
            error_rate = (stats['errors'] / stats['total_processed']) * 100
            if error_rate > 10:
                self.stdout.write(self.style.WARNING(
                    f'  High error rate ({error_rate:.1f}%) - check logs for issues'
                ))
        
        if stats['skipped'] > 0:
            skip_rate = (stats['skipped'] / (stats['total_processed'] + stats['skipped'])) * 100
            if skip_rate > 20:
                self.stdout.write(self.style.WARNING(
                    f'  Many datasets skipped ({skip_rate:.1f}%) - consider --spatial-only flag'
                ))
        
        if not options['dry_run'] and stats['classifications_added'] > 0:
            self.stdout.write(self.style.SUCCESS(
                f'\\n{stats["classifications_added"]} new classifications have been added to the database!'
            ))
            self.stdout.write('You can now use these classifications for enhanced search and filtering.')
        
        if options['dry_run']:
            self.stdout.write(self.style.WARNING(
                '\\nTo apply these classifications, re-run the command without --dry-run'
            ))
        
        self.stdout.write(f'\\nEnrichment completed successfully!')