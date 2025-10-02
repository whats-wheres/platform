"""
Management command to update existing dataset extents using the new extent detection system.

This command fixes the issue where global datasets (SRTM, ASTER, Landsat, etc.)
have incorrect UK-only bounds in the database instead of their correct global extents.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.contrib.gis.geos import Polygon
from django.core.cache import cache
from datasets.models.normalized_schema import Dataset, DatasetCoverage
from datasets.extent_detection import detect_dataset_extent, extent_detection_service
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Update existing dataset extents using the new extent detection system'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dataset-id',
            type=str,
            help='Update specific dataset by external_id (e.g., usgs-srtm-global-30m)',
        )
        parser.add_argument(
            '--source',
            type=str,
            help='Update all datasets from specific source (e.g., USGS)',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without making changes',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Update even if current extent appears to be global',
        )
        parser.add_argument(
            '--clear-cache',
            action='store_true',
            help='Clear extent detection cache before processing',
        )

    def handle(self, *args, **options):
        if options['clear_cache']:
            self.stdout.write('Clearing extent detection cache...')
            cache.delete_pattern('dataset_extent:*')
            cache.delete_pattern('dataset_extent_meta:*')
            self.stdout.write(self.style.SUCCESS('Cache cleared.'))

        # Determine which datasets to update
        datasets_query = Dataset.objects.select_related('data_source').prefetch_related('coverage')

        if options['dataset_id']:
            datasets_query = datasets_query.filter(external_id=options['dataset_id'])
        elif options['source']:
            datasets_query = datasets_query.filter(data_source__name__icontains=options['source'])
        else:
            # Default: Update known global datasets that likely have incorrect extents
            global_dataset_ids = [
                'usgs-srtm-global-30m',
                'usgs-aster-gdem-v3',
                'usgs-landsat-c2-l2',
                'usgs-global-geology',
                'usgs-earthquake-catalog-region',
                'usgs-earthquake-global'
            ]
            datasets_query = datasets_query.filter(external_id__in=global_dataset_ids)

        datasets = list(datasets_query)

        if not datasets:
            self.stdout.write(self.style.WARNING('No datasets found matching criteria.'))
            return

        self.stdout.write(f'Found {len(datasets)} datasets to process.')

        updated_count = 0
        skipped_count = 0
        error_count = 0

        for dataset in datasets:
            try:
                result = self.update_dataset_extent(dataset, options)
                if result == 'updated':
                    updated_count += 1
                elif result == 'skipped':
                    skipped_count += 1
            except Exception as e:
                error_count += 1
                self.stdout.write(
                    self.style.ERROR(f'Error updating {dataset.external_id}: {e}')
                )
                logger.error(f'Error updating dataset {dataset.external_id}: {e}', exc_info=True)

        # Summary
        self.stdout.write('\n' + '='*50)
        self.stdout.write(f'Update completed:')
        self.stdout.write(f'  Updated: {updated_count}')
        self.stdout.write(f'  Skipped: {skipped_count}')
        self.stdout.write(f'  Errors: {error_count}')

        if options['dry_run']:
            self.stdout.write(self.style.WARNING('DRY RUN: No actual changes were made.'))

    def update_dataset_extent(self, dataset, options):
        """Update extent for a single dataset."""
        self.stdout.write(f'\nProcessing: {dataset.external_id} - {dataset.title}')

        try:
            # Get current coverage
            coverage = getattr(dataset, 'coverage', None)
            if not coverage:
                self.stdout.write('  No coverage data found - skipping')
                return 'skipped'

            current_bbox = coverage.bbox.extent if coverage.bbox else None
            self.stdout.write(f'  Current bbox: {current_bbox}')

            # Check if current extent looks like UK bounds
            uk_bounds = (-8.74, 49.84, 1.96, 60.9)
            is_uk_bounds = (current_bbox and
                          abs(current_bbox[0] - uk_bounds[0]) < 0.1 and
                          abs(current_bbox[1] - uk_bounds[1]) < 0.1 and
                          abs(current_bbox[2] - uk_bounds[2]) < 0.1 and
                          abs(current_bbox[3] - uk_bounds[3]) < 0.1)

            # Check if current extent is already global
            is_global = (current_bbox and
                        current_bbox[0] <= -170 and current_bbox[2] >= 170)

            if is_global and not options['force'] and not is_uk_bounds:
                self.stdout.write('  Already has global extent - skipping (use --force to override)')
                return 'skipped'

            # Prepare metadata for extent detection
            metadata = {
                'external_id': dataset.external_id,
                'title': dataset.title,
                'description': dataset.description or '',
                'source': dataset.data_source.name.lower() if dataset.data_source else '',
                'source_name': dataset.data_source.name if dataset.data_source else ''
            }

            # Detect new extent
            new_extent, detection_method = detect_dataset_extent(metadata)
            self.stdout.write(f'  Detected extent: {new_extent} (via {detection_method})')

            # Check if the new extent is different
            if current_bbox:
                extent_changed = (
                    abs(current_bbox[0] - new_extent[0]) > 0.01 or
                    abs(current_bbox[1] - new_extent[1]) > 0.01 or
                    abs(current_bbox[2] - new_extent[2]) > 0.01 or
                    abs(current_bbox[3] - new_extent[3]) > 0.01
                )
                if not extent_changed and not options['force']:
                    self.stdout.write('  Extent unchanged - skipping')
                    return 'skipped'

            # Create new geometry from detected extent
            new_geometry = extent_detection_service.create_geometry_from_extent(new_extent)
            self.stdout.write(f'  New geometry: {new_geometry[:60]}...')

            if options['dry_run']:
                self.stdout.write(self.style.WARNING('  DRY RUN: Would update extent'))
                return 'updated'

            # Update the coverage in the database
            with transaction.atomic():
                # Create polygon objects
                west, south, east, north = new_extent
                bbox_coords = [
                    [west, south],
                    [east, south],
                    [east, north],
                    [west, north],
                    [west, south]
                ]

                bbox_polygon = Polygon(bbox_coords)
                bbox_polygon.srid = 4326

                # For geometry, we can use the same polygon for simple cases
                geometry_polygon = Polygon(bbox_coords)
                geometry_polygon.srid = 4326

                # Update coverage
                coverage.bbox = bbox_polygon
                coverage.geometry = geometry_polygon
                coverage.save()

                self.stdout.write(self.style.SUCCESS(f'  ✅ Updated extent via {detection_method}'))
                return 'updated'

        except Exception as e:
            self.stdout.write(self.style.ERROR(f'  ❌ Failed to update: {e}'))
            raise

    def is_uk_bounds(self, bbox):
        """Check if bbox coordinates match UK bounds."""
        if not bbox or len(bbox) != 4:
            return False

        uk_bounds = (-8.74, 49.84, 1.96, 60.9)
        tolerance = 0.1

        return all(abs(bbox[i] - uk_bounds[i]) < tolerance for i in range(4))

    def is_global_bounds(self, bbox):
        """Check if bbox coordinates represent global or near-global coverage."""
        if not bbox or len(bbox) != 4:
            return False

        west, south, east, north = bbox

        # Consider it global if it spans most of the world
        return (west <= -170 and east >= 170 and
                south <= -60 and north >= 60)