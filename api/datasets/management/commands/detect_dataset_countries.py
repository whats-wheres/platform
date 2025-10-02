"""
Management command to detect and populate country associations for existing datasets.

This command processes existing datasets that have bounding box data but no country
associations, using the GlobalCountryDetectionService to create DatasetCountry relationships.
"""

import time
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from datasets.models.normalized_schema import Dataset, DatasetCountry, Country
from datasets.services.global_country_detection import get_country_detection_service
from core.models import DataSource
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Detect and populate country associations for existing datasets based on their bounding boxes'
    
    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be processed without making changes',
        )
        
        parser.add_argument(
            '--batch-size',
            type=int,
            default=100,
            help='Number of datasets to process in each batch (default: 100)',
        )
        
        parser.add_argument(
            '--data-source',
            type=str,
            help='Process datasets from specific data source only',
        )
        
        parser.add_argument(
            '--force',
            action='store_true',
            help='Re-process datasets that already have country data',
        )
        
        parser.add_argument(
            '--limit',
            type=int,
            help='Limit number of datasets to process (for testing)',
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        self.dry_run = options['dry_run']
        self.batch_size = options['batch_size']
        self.force = options['force']
        self.limit = options['limit']
        
        self.stdout.write("Starting country detection for datasets...")
        
        # Initialize the country detection service
        try:
            self.country_service = get_country_detection_service()
            self.stdout.write("✓ Country detection service initialized")
        except Exception as e:
            raise CommandError(f"Failed to initialize country detection service: {e}")
        
        # Get datasets to process
        datasets = self._get_datasets_to_process(options.get('data_source'))
        
        if not datasets.exists():
            self.stdout.write(self.style.WARNING("No datasets found to process"))
            return
        
        total_count = datasets.count()
        if self.limit:
            datasets = datasets[:self.limit]
            total_count = min(total_count, self.limit)
        
        self.stdout.write(f"Found {total_count} datasets to process")
        
        if self.dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN MODE - No changes will be made"))
            self._dry_run_analysis(datasets[:10])  # Show sample
            return
        
        # Process datasets in batches
        processed = 0
        errors = 0
        start_time = time.time()
        
        for i in range(0, total_count, self.batch_size):
            batch = datasets[i:i + self.batch_size]
            batch_processed, batch_errors = self._process_batch(batch, i + 1, total_count)
            processed += batch_processed
            errors += batch_errors
            
            # Progress update
            if (i // self.batch_size + 1) % 10 == 0:
                elapsed = time.time() - start_time
                rate = processed / elapsed if elapsed > 0 else 0
                self.stdout.write(f"Processed {processed}/{total_count} datasets ({rate:.1f}/sec)")
        
        # Final summary
        elapsed = time.time() - start_time
        self.stdout.write("\n" + "="*50)
        self.stdout.write(self.style.SUCCESS(f"✓ Country detection completed"))
        self.stdout.write(f"  Total processed: {processed}")
        self.stdout.write(f"  Errors: {errors}")
        self.stdout.write(f"  Time elapsed: {elapsed:.1f}s")
        self.stdout.write(f"  Average rate: {processed/elapsed:.1f} datasets/sec")
    
    def _get_datasets_to_process(self, data_source_name=None):
        """Get queryset of datasets that need country detection."""
        queryset = Dataset.objects.filter(
            # Must have spatial coverage data
            coverage__bbox__isnull=False,
            # Must be public and active
            is_public=True,
            is_active=True
        )
        
        # Filter by data source if specified
        if data_source_name:
            try:
                data_source = DataSource.objects.get(name=data_source_name)
                queryset = queryset.filter(data_source=data_source)
            except DataSource.DoesNotExist:
                raise CommandError(f"Data source '{data_source_name}' not found")
        
        # Filter based on force flag
        if not self.force:
            # Only process datasets with no existing country associations
            dataset_ids_with_countries = DatasetCountry.objects.values_list('dataset_id', flat=True).distinct()
            queryset = queryset.exclude(id__in=dataset_ids_with_countries)
        
        return queryset.order_by('id')
    
    def _dry_run_analysis(self, sample_datasets):
        """Show analysis of what would be processed in dry run mode."""
        self.stdout.write("\nSample datasets that would be processed:")
        self.stdout.write("-" * 80)
        
        for dataset in sample_datasets:
            countries = self._detect_countries_for_dataset(dataset)
            bbox_info = "No bbox"
            if hasattr(dataset, 'coverage') and dataset.coverage and dataset.coverage.bbox:
                extent = dataset.coverage.bbox.extent
                bbox_info = f"[{extent[0]:.2f}, {extent[1]:.2f}, {extent[2]:.2f}, {extent[3]:.2f}]"

            self.stdout.write(
                f"  {str(dataset.id)[:8]:>8} | {dataset.title[:50]:<50} | "
                f"BBOX: {bbox_info} | Countries: {countries}"
            )
    
    def _process_batch(self, batch, start_index, total_count):
        """Process a batch of datasets."""
        processed = 0
        errors = 0
        
        try:
            with transaction.atomic():
                for dataset in batch:
                    try:
                        country_codes = self._detect_countries_for_dataset(dataset)
                        created_associations = self._create_country_associations(dataset, country_codes)
                        processed += 1

                        if created_associations > 0:
                            logger.info(f"Created {created_associations} country associations for dataset {dataset.id}")

                    except Exception as e:
                        errors += 1
                        logger.error(f"Error processing dataset {dataset.id}: {e}")
                        self.stdout.write(
                            self.style.WARNING(f"  Error processing dataset {dataset.id}: {e}")
                        )
                        continue
                        
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Batch processing failed: {e}"))
            errors = len(batch)
        
        # Progress indicator
        progress = (start_index + processed - 1) / total_count * 100
        self.stdout.write(f"  Batch {start_index}-{start_index + len(batch) - 1}: {processed} processed, {errors} errors [{progress:.1f}%]")
        
        return processed, errors
    
    def _detect_countries_for_dataset(self, dataset):
        """Detect countries for a single dataset."""
        try:
            # Get bounding box from coverage geometry
            if not hasattr(dataset, 'coverage') or not dataset.coverage.bbox:
                logger.warning(f"Dataset {dataset.id} has no bbox geometry")
                return []

            bbox = dataset.coverage.bbox
            # Extract coordinates from the bbox geometry (should be a Polygon)
            extent = bbox.extent  # Returns (xmin, ymin, xmax, ymax)
            bbox_west, bbox_south, bbox_east, bbox_north = extent

            countries = self.country_service.detect_countries_from_bbox(
                bbox_west,
                bbox_south,
                bbox_east,
                bbox_north
            )
            return countries
        except Exception as e:
            logger.warning(f"Failed to detect countries for dataset {dataset.id}: {e}")
            return []

    def _create_country_associations(self, dataset, country_codes):
        """Create DatasetCountry associations for the detected countries."""
        created_count = 0

        if not country_codes:
            return created_count

        for country_code in country_codes:
            try:
                # Try to find the country by alpha-2 or alpha-3 code
                country = None
                if len(country_code) == 2:
                    try:
                        country = Country.objects.get(alpha_2=country_code)
                    except Country.DoesNotExist:
                        logger.warning(f"Country not found for alpha-2 code: {country_code}")
                        continue
                elif len(country_code) == 3:
                    try:
                        country = Country.objects.get(alpha_3=country_code)
                    except Country.DoesNotExist:
                        logger.warning(f"Country not found for alpha-3 code: {country_code}")
                        continue
                else:
                    logger.warning(f"Invalid country code format: {country_code}")
                    continue

                # Create the association if it doesn't exist
                association, created = DatasetCountry.objects.get_or_create(
                    dataset=dataset,
                    country=country,
                    defaults={'coverage_percent': 100.0}  # Default coverage
                )

                if created:
                    created_count += 1
                    logger.debug(f"Created association: dataset {dataset.id} -> country {country.name}")

            except Exception as e:
                logger.error(f"Failed to create country association for {country_code}: {e}")

        return created_count