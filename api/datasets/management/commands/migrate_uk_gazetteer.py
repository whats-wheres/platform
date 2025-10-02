"""
Management command to backfill UK gazetteer entries with default country information.

This command updates existing UK gazetteer entries to set:
- country_code='GB'  
- country_name='United Kingdom'
- high default confidence_score (e.g., 0.9)

Includes safety checks, dry-run mode, and batching with bulk_update for performance.
"""

import logging
from typing import List, Dict, Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.conf import settings

from datasets.models import GlobalGazetteer


class Command(BaseCommand):
    help = 'Backfill UK gazetteer entries with default country information'

    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without making actual changes'
        )
        
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of records to process per batch (default: 1000)'
        )
        
        parser.add_argument(
            '--confidence-score',
            type=float,
            default=0.9,
            help='Default confidence score for UK entries (default: 0.9)'
        )
        
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force update even if entries already have country information'
        )
        
        parser.add_argument(
            '--limit',
            type=int,
            help='Limit number of records to process (for testing)'
        )
        
        parser.add_argument(
            '--filter-place-types',
            type=str,
            help='Only process specific place types (comma-separated, e.g., "city,town,village")'
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.processed_count = 0
        self.updated_count = 0
        self.skipped_count = 0
        self.error_count = 0
        self.start_time = None

    def handle(self, *args, **options):
        """Main command handler."""
        self.start_time = timezone.now()
        
        try:
            # Validate arguments
            self._validate_arguments(options)
            
            # Get queryset of records to process
            queryset = self._get_queryset(options)
            total_count = queryset.count()
            
            if total_count == 0:
                self.stdout.write(self.style.WARNING("No records found to process."))
                return
            
            self.stdout.write(f"Found {total_count:,} records to process")
            
            if options['dry_run']:
                self.stdout.write(self.style.WARNING("DRY RUN MODE - No changes will be made"))
                self._perform_dry_run(queryset, options)
            else:
                self._perform_migration(queryset, options)
            
            # Summary
            duration = timezone.now() - self.start_time
            self.stdout.write(
                self.style.SUCCESS(
                    f"Migration completed in {duration}\n"
                    f"Processed: {self.processed_count:,}\n"
                    f"Updated: {self.updated_count:,}\n" 
                    f"Skipped: {self.skipped_count:,}\n"
                    f"Errors: {self.error_count:,}"
                )
            )
            
        except Exception as e:
            raise CommandError(f'Migration failed: {e}')

    def _validate_arguments(self, options):
        """Validate command arguments."""
        if options['batch_size'] < 1 or options['batch_size'] > 10000:
            raise CommandError("Batch size must be between 1 and 10000")
        
        if not 0.0 <= options['confidence_score'] <= 1.0:
            raise CommandError("Confidence score must be between 0.0 and 1.0")
        
        if options['limit'] and options['limit'] < 1:
            raise CommandError("Limit must be greater than 0")

    def _get_queryset(self, options):
        """Get queryset of records to process."""
        # Base query for UK entries that need migration
        base_query = GlobalGazetteer.objects.filter(
            Q(country='United Kingdom') | Q(country='')
        )
        
        if not options['force']:
            # Only process entries that don't already have country_code set
            base_query = base_query.filter(
                Q(country_code__isnull=True) | Q(country_code='') |
                Q(country_name__isnull=True) | Q(country_name='')
            )
        
        # Filter by place types if specified
        if options['filter_place_types']:
            place_types = [pt.strip() for pt in options['filter_place_types'].split(',')]
            base_query = base_query.filter(place_type__in=place_types)
        
        # Apply limit if specified
        if options['limit']:
            base_query = base_query[:options['limit']]
        
        return base_query.select_for_update()

    def _perform_dry_run(self, queryset, options):
        """Perform dry run analysis."""
        self.stdout.write("Analyzing records that would be updated...")
        
        batch_size = options['batch_size']
        
        # Sample analysis
        sample_records = list(queryset[:100])
        
        if sample_records:
            self.stdout.write(f"\nSample of records to be updated (first 10):")
            for i, record in enumerate(sample_records[:10]):
                self.stdout.write(
                    f"  {i+1}. {record.name} ({record.place_type}) - "
                    f"Current country_code: {record.country_code or 'None'}, "
                    f"country_name: {record.country_name or 'None'}, "
                    f"confidence: {record.confidence_score or 'None'}"
                )
        
        # Count by place type
        place_type_counts = {}
        for batch_start in range(0, queryset.count(), batch_size):
            batch = queryset[batch_start:batch_start + batch_size]
            for record in batch:
                place_type_counts[record.place_type] = place_type_counts.get(record.place_type, 0) + 1
                self.processed_count += 1
        
        self.stdout.write(f"\nRecords by place type:")
        for place_type, count in sorted(place_type_counts.items()):
            self.stdout.write(f"  {place_type}: {count:,}")
        
        self.stdout.write(f"\nChanges that would be made:")
        self.stdout.write(f"  - Set country_code to 'GB'")
        self.stdout.write(f"  - Set country_name to 'United Kingdom'")
        self.stdout.write(f"  - Set confidence_score to {options['confidence_score']}")

    def _perform_migration(self, queryset, options):
        """Perform the actual migration."""
        batch_size = options['batch_size']
        confidence_score = options['confidence_score']
        
        self.stdout.write("Starting migration...")
        
        # Process in batches using bulk_update
        total_count = queryset.count()
        
        for batch_start in range(0, total_count, batch_size):
            try:
                with transaction.atomic():
                    # Get batch of records
                    batch_queryset = queryset[batch_start:batch_start + batch_size]
                    batch_records = list(batch_queryset)
                    
                    if not batch_records:
                        break
                    
                    # Update records
                    updates_made = self._update_batch(batch_records, options)
                    
                    # Use bulk_update for efficiency
                    if updates_made:
                        GlobalGazetteer.objects.bulk_update(
                            batch_records,
                            ['country_code', 'country_name', 'confidence_score', 'updated_at'],
                            batch_size=batch_size
                        )
                        self.updated_count += len(batch_records)
                    else:
                        self.skipped_count += len(batch_records)
                    
                    self.processed_count += len(batch_records)
                    
                    # Progress reporting
                    if self.processed_count % 10000 == 0 or batch_start + batch_size >= total_count:
                        progress = (self.processed_count / total_count) * 100
                        self.stdout.write(
                            f"Progress: {self.processed_count:,}/{total_count:,} "
                            f"({progress:.1f}%) - Updated: {self.updated_count:,}"
                        )
                    
            except Exception as e:
                self.error_count += len(batch_records) if 'batch_records' in locals() else 1
                self.stdout.write(
                    self.style.ERROR(f"Error processing batch starting at {batch_start}: {e}")
                )
                continue

    def _update_batch(self, batch_records: List[GlobalGazetteer], options) -> bool:
        """Update a batch of records. Returns True if any updates were made."""
        confidence_score = options['confidence_score']
        updates_made = False
        
        for record in batch_records:
            record_updated = False
            
            # Set country_code if not set or forcing
            if not record.country_code or options['force']:
                record.country_code = 'GB'
                record_updated = True
            
            # Set country_name if not set or forcing  
            if not record.country_name or options['force']:
                record.country_name = 'United Kingdom'
                record_updated = True
            
            # Set confidence_score if not set or current score is lower
            if (not record.confidence_score or 
                record.confidence_score < confidence_score or 
                options['force']):
                record.confidence_score = confidence_score
                record_updated = True
            
            # Update timestamp if any changes made
            if record_updated:
                record.updated_at = timezone.now()
                updates_made = True
        
        return updates_made

    def _perform_safety_checks(self, queryset):
        """Perform safety checks before migration."""
        # Check for obviously non-UK entries
        suspicious_entries = queryset.filter(
            Q(name__icontains='france') |
            Q(name__icontains='germany') |
            Q(name__icontains='spain') |
            Q(name__icontains='italy') |
            Q(display_name__icontains='france') |
            Q(display_name__icontains='germany')
        )
        
        if suspicious_entries.exists():
            self.stdout.write(
                self.style.WARNING(
                    f"Found {suspicious_entries.count()} potentially non-UK entries. "
                    "Review these carefully:"
                )
            )
            
            for entry in suspicious_entries[:10]:
                self.stdout.write(f"  - {entry.name} ({entry.display_name})")
            
            if suspicious_entries.count() > 10:
                self.stdout.write(f"  ... and {suspicious_entries.count() - 10} more")
        
        return True