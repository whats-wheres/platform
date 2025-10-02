"""
Django management command to migrate existing Dataset records to the normalized schema.

This script transforms the wide Dataset model structure into the new normalized
schema with 8 specialized tables, using GlobalGazetteer for spatial validation.

Usage:
    python manage.py migrate_to_normalized_schema [--batch-size=1000] [--start-id=123] [--dry-run]
"""

import logging
import time
from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, connection
from django.db.models import Q, Count, Max, IntegerField
from django.db.models.functions import Cast
from django.contrib.gis.geos import GEOSGeometry
from django.utils import timezone

from datasets.datasets_models import Dataset as OldDataset, GlobalGazetteer
from datasets.models.normalized_schema import (
    Dataset, DatasetCoverage, DatasetCountry, DatasetClassification,
    DatasetEndpoint, DatasetUsage, DatasetMetadata, Country, Classification
)
from datasets.services.global_country_detection import GlobalCountryDetectionService
from core.models import DataSource

# Configure logging
logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Migrate existing Dataset records to the normalized schema structure'

    def __init__(self):
        super().__init__()
        self.stats = {
            'datasets_processed': 0,
            'datasets_migrated': 0,
            'coverage_records': 0,
            'country_relationships': 0,
            'classification_relationships': 0,
            'endpoint_records': 0,
            'usage_records': 0,
            'metadata_records': 0,
            'errors': 0,
            'skipped': 0
        }
        self.country_detection_service = GlobalCountryDetectionService()
        self.classification_cache = {}
        self.batch_start_time = None

    def add_arguments(self, parser):
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of datasets to process per batch'
        )
        parser.add_argument(
            '--start-id',
            type=int,
            help='Start migration from specific dataset ID'
        )
        parser.add_argument(
            '--end-id',
            type=int,
            help='End migration at specific dataset ID'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Simulate migration without making changes'
        )
        parser.add_argument(
            '--skip-spatial',
            action='store_true',
            help='Skip spatial country detection (use existing countries_covered)'
        )
        parser.add_argument(
            '--skip-validation',
            action='store_true',
            help='Skip pre-migration validation checks'
        )
        parser.add_argument(
            '--resume',
            action='store_true',
            help='Resume from last successful batch'
        )

    def handle(self, *args, **options):
        """Main migration handler."""
        self.verbosity = options['verbosity']
        self.batch_size = options['batch_size']
        self.dry_run = options['dry_run']
        self.skip_spatial = options['skip_spatial']
        self.skip_validation = options['skip_validation']

        if self.dry_run:
            self.stdout.write(
                self.style.WARNING('DRY RUN MODE - No changes will be made')
            )

        try:
            self.stdout.write(
                self.style.SUCCESS('Starting Dataset migration to normalized schema...')
            )
            
            # Pre-flight checks (unless skipped)
            if not self.skip_validation:
                self.run_preflight_checks()
            else:
                self.stdout.write('Skipping pre-flight validation checks...')
            
            # Build classification cache
            self.build_classification_cache()
            
            # Determine migration range
            start_id, end_id = self.determine_migration_range(options)
            
            # Run migration in batches
            self.migrate_datasets_batched(start_id, end_id, options)
            
            # Post-migration tasks
            self.run_post_migration_tasks()
            
            # Display final summary
            self.display_migration_summary()
            
            self.stdout.write(
                self.style.SUCCESS('Dataset migration completed successfully!')
            )

        except Exception as e:
            logger.exception("Migration failed")
            self.stdout.write(
                self.style.ERROR(f'Migration failed: {str(e)}')
            )
            raise CommandError(f'Migration failed: {str(e)}')

    def run_preflight_checks(self):
        """Perform pre-migration validation checks."""
        self.stdout.write('Running pre-flight checks...')
        
        checks = [
            ('Old Dataset model accessible', lambda: OldDataset.objects.count()),
            ('New Dataset table exists', self._check_new_dataset_table_exists),
            ('Country reference data populated', lambda: Country.objects.count() > 0),
            ('Classification reference data populated', lambda: Classification.objects.count() > 0),
            ('GlobalGazetteer accessible', lambda: GlobalGazetteer.objects.filter(country_code__isnull=False).count()),
        ]
        
        for check_name, check_func in checks:
            try:
                result = check_func()
                if isinstance(result, bool):
                    if result:
                        self.stdout.write(f'  ✓ {check_name}: Available')
                    else:
                        raise CommandError(f'Pre-flight check failed - {check_name}: Table does not exist')
                else:
                    self.stdout.write(f'  ✓ {check_name}: {result} records')
            except Exception as e:
                raise CommandError(f'Pre-flight check failed - {check_name}: {str(e)}')
    
    def _check_new_dataset_table_exists(self):
        """Check if the new Dataset table exists and is accessible."""
        try:
            # Try to check if any records exist - this will fail if table doesn't exist
            Dataset.objects.exists()
            return True
        except Exception:
            # If any exception occurs, the table likely doesn't exist
            return False

    def build_classification_cache(self):
        """Build cache of classification mappings for performance."""
        self.stdout.write('Building classification cache...')
        
        classifications = Classification.objects.all()
        for cls in classifications:
            # Use helper function to generate cache keys consistently
            key = self._generate_cache_key(cls.scheme, cls.code)
            if key:  # Only cache if key is valid (not None)
                self.classification_cache[key] = cls
            
            # Also cache by scheme and label for fuzzy matching (only if label is non-empty)
            if cls.label:
                label_key = self._generate_cache_key(cls.scheme, cls.label)
                if label_key and label_key not in self.classification_cache:
                    self.classification_cache[label_key] = cls
        
        self.stdout.write(f'  ✓ Cached {len(self.classification_cache)} classification mappings')
    
    def _generate_cache_key(self, scheme: str, value: str) -> Optional[str]:
        """Generate cache key with consistent normalisation and validation."""
        if not scheme or not value:
            return None
        
        # Normalise both scheme and value to lowercase and strip whitespace
        normalised_scheme = str(scheme).strip().lower()
        normalised_value = str(value).strip().lower()
        
        if not normalised_scheme or not normalised_value:
            return None
        
        return f"{normalised_scheme}:{normalised_value}"

    def determine_migration_range(self, options) -> Tuple[Optional[int], Optional[int]]:
        """Determine the range of dataset IDs to migrate."""
        start_id = options.get('start_id')
        end_id = options.get('end_id')
        
        if options.get('resume'):
            # Find last successfully migrated dataset using external_id (which stores old ID)
            max_old_id = Dataset.objects.filter(
                external_id__regex=r'^\d+$'
            ).annotate(
                old_id=Cast('external_id', IntegerField())
            ).aggregate(Max('old_id'))['old_id__max']
            
            if max_old_id:
                start_id = max_old_id + 1
                self.stdout.write(f'Resuming from old dataset ID {start_id} (last migrated: {max_old_id})')
            else:
                self.stdout.write('No migrated datasets found, starting from beginning')
        
        total_datasets = OldDataset.objects.count()
        if start_id or end_id:
            filtered_count = OldDataset.objects.filter(
                **{k: v for k, v in [('id__gte', start_id), ('id__lte', end_id)] if v}
            ).count()
            self.stdout.write(f'Will migrate {filtered_count} of {total_datasets} datasets')
        else:
            self.stdout.write(f'Will migrate all {total_datasets} datasets')
        
        return start_id, end_id

    def migrate_datasets_batched(self, start_id: Optional[int], end_id: Optional[int], options: Dict):
        """Migrate datasets in batches for memory efficiency using id-based pagination."""
        base_queryset = OldDataset.objects.all().order_by('id')
        
        if start_id:
            base_queryset = base_queryset.filter(id__gte=start_id)
        if end_id:
            base_queryset = base_queryset.filter(id__lte=end_id)
        
        total_count = base_queryset.count()
        processed_count = 0
        last_id = start_id or 0
        
        self.stdout.write(f'Processing {total_count} datasets in batches of {self.batch_size}...')
        
        while processed_count < total_count:
            self.batch_start_time = time.time()
            
            # Get batch of datasets using id-based pagination
            queryset = base_queryset.filter(id__gt=last_id)
            if end_id:
                queryset = queryset.filter(id__lte=end_id)
            
            batch = list(queryset[:self.batch_size])
            
            if not batch:
                break
            
            # Process batch
            batch_stats = self.process_dataset_batch(batch, options)
            
            # Update overall stats
            for key, value in batch_stats.items():
                self.stats[key] += value
            
            processed_count += len(batch)
            last_id = batch[-1].id  # Remember last processed ID for next iteration
            
            # Progress report
            self.report_batch_progress(processed_count, total_count, len(batch))

    def process_dataset_batch(self, datasets: List[OldDataset], options: Dict) -> Dict[str, int]:
        """Process a batch of datasets."""
        batch_stats = defaultdict(int)
        
        if not self.dry_run:
            with transaction.atomic():
                for old_dataset in datasets:
                    try:
                        self.migrate_single_dataset(old_dataset, options)
                        batch_stats['datasets_migrated'] += 1
                    except Exception as e:
                        logger.error(f"Failed to migrate dataset {old_dataset.id}: {str(e)}")
                        batch_stats['errors'] += 1
                        if self.verbosity >= 2:
                            self.stdout.write(
                                self.style.ERROR(f'Error migrating dataset {old_dataset.id}: {str(e)}')
                            )
                    
                    batch_stats['datasets_processed'] += 1
        else:
            # Dry run - just validate
            for old_dataset in datasets:
                try:
                    self.validate_dataset_migration(old_dataset)
                    batch_stats['datasets_migrated'] += 1
                except Exception as e:
                    batch_stats['errors'] += 1
                
                batch_stats['datasets_processed'] += 1
        
        return dict(batch_stats)

    def migrate_single_dataset(self, old_dataset: OldDataset, options: Dict):
        """Migrate a single dataset to the normalized schema."""
        
        # 1. Create core dataset record
        new_dataset = self.create_core_dataset(old_dataset)
        
        # 2. Create spatial coverage
        if old_dataset.geometry or any([old_dataset.bbox_west, old_dataset.bbox_south, 
                                       old_dataset.bbox_east, old_dataset.bbox_north]):
            self.create_dataset_coverage(new_dataset, old_dataset)
            self.stats['coverage_records'] += 1
        
        # 3. Create country relationships
        country_count = self.create_country_relationships(new_dataset, old_dataset, options)
        self.stats['country_relationships'] += country_count
        
        # 4. Create classification relationships
        classification_count = self.create_classification_relationships(new_dataset, old_dataset)
        self.stats['classification_relationships'] += classification_count
        
        # 5. Create endpoint records
        endpoint_count = self.create_dataset_endpoints(new_dataset, old_dataset)
        self.stats['endpoint_records'] += endpoint_count
        
        # 6. Create usage statistics
        if old_dataset.view_count or old_dataset.download_count:
            self.create_dataset_usage(new_dataset, old_dataset)
            self.stats['usage_records'] += 1
        
        # 7. Create metadata record
        self.create_dataset_metadata(new_dataset, old_dataset)
        self.stats['metadata_records'] += 1

    def create_core_dataset(self, old_dataset: OldDataset) -> Dataset:
        """Create the core dataset record with essential fields."""
        
        # Map data type
        data_type = self.map_data_type(old_dataset.resource_type or 'tabular')
        
        # Map licensing
        licensing = self.map_licensing(old_dataset.license_name or 'unknown')
        
        # Map coordinate system with validation
        coordinate_system = self.validate_coordinate_system(old_dataset.coordinate_system or 'EPSG:4326')
        
        new_dataset = Dataset.objects.create(
            # Use original ID if possible, otherwise let Django assign UUID
            title=old_dataset.title[:255] if old_dataset.title else f"Dataset {old_dataset.id}",
            description=old_dataset.description or '',
            data_source=old_dataset.data_source,
            external_id=old_dataset.external_id or str(old_dataset.id),
            data_type=data_type,
            licensing=licensing,
            temporal_start=old_dataset.temporal_start,
            temporal_end=old_dataset.temporal_end,
            coordinate_system=coordinate_system,
            resolution=old_dataset.resolution,
            quality_completeness=old_dataset.completeness_score or 1.0,
            quality_accuracy=old_dataset.accuracy_score or 1.0,
            quality_currentness=old_dataset.currentness_score or 1.0,
            is_active=old_dataset.is_active,
            is_public=old_dataset.is_public,
            created_at=old_dataset.created_at or timezone.now(),
            updated_at=old_dataset.updated_at or timezone.now()
        )
        
        return new_dataset

    def create_dataset_coverage(self, dataset: Dataset, old_dataset: OldDataset):
        """Create spatial coverage record."""
        geometry = None
        bbox = None
        
        # Use geometry if available
        if old_dataset.geometry:
            geometry = old_dataset.geometry
        
        # Create bbox from coordinates if available
        elif all([old_dataset.bbox_west is not None, old_dataset.bbox_south is not None,
                 old_dataset.bbox_east is not None, old_dataset.bbox_north is not None]):
            # Create polygon from bbox coordinates
            bbox_wkt = f"POLYGON(({old_dataset.bbox_west} {old_dataset.bbox_south}, " \
                      f"{old_dataset.bbox_east} {old_dataset.bbox_south}, " \
                      f"{old_dataset.bbox_east} {old_dataset.bbox_north}, " \
                      f"{old_dataset.bbox_west} {old_dataset.bbox_north}, " \
                      f"{old_dataset.bbox_west} {old_dataset.bbox_south}))"
            geometry = GEOSGeometry(bbox_wkt, srid=4326)
        
        if geometry:
            # Generate bbox if not provided
            if not bbox:
                bbox = geometry.envelope
            
            # Calculate area for polygonal geometries only
            area_sqkm = None
            if geometry.geom_type in ('Polygon', 'MultiPolygon'):
                # Convert to square kilometres using Web Mercator projection
                area_sqkm = geometry.transform(3857, clone=True).area / 1000000.0
            
            DatasetCoverage.objects.create(
                dataset=dataset,
                geometry=geometry,
                bbox=bbox,
                area_sqkm=area_sqkm
            )

    def create_country_relationships(self, dataset: Dataset, old_dataset: OldDataset, options: Dict) -> int:
        """Create country relationships using spatial detection or existing data."""
        country_count = 0
        
        if options.get('skip_spatial') and old_dataset.countries_covered:
            # Use existing countries_covered array
            for country_code in old_dataset.countries_covered:
                try:
                    # Try to find country by alpha2 or alpha3 code
                    country = None
                    if len(country_code) == 2:
                        country = Country.objects.get(alpha2=country_code)
                    elif len(country_code) == 3:
                        country = Country.objects.get(code=country_code)
                    
                    if country:
                        DatasetCountry.objects.create(
                            dataset=dataset,
                            country=country,
                            coverage_percent=100.0  # Default since we don't have percentage data
                        )
                        country_count += 1
                
                except Country.DoesNotExist:
                    if self.verbosity >= 2:
                        self.stdout.write(
                            self.style.WARNING(f'Country code {country_code} not found for dataset {old_dataset.id}')
                        )
        
        else:
            # Use spatial detection via SQL comprehensive function
            try:
                coverage = DatasetCoverage.objects.get(dataset=dataset)
                if coverage.geometry:
                    # Call SQL function to detect countries with accurate coverage percentages
                    with connection.cursor() as cursor:
                        cursor.execute("""
                            SELECT country_code, coverage_percent
                            FROM detect_countries_comprehensive(ST_GeomFromEWKT(%s))
                        """, [coverage.geometry.ewkt])
                        
                        country_results = cursor.fetchall()
                        
                        # Convert results to Country objects and create relationships
                        for country_code, coverage_percent in country_results:
                            try:
                                # Try lookup by alpha2 first; if not found, fallback to alpha3 (code)
                                country = None
                                try:
                                    country = Country.objects.get(alpha2=country_code)
                                except Country.DoesNotExist:
                                    country = Country.objects.get(code=country_code)
                                
                                DatasetCountry.objects.create(
                                    dataset=dataset,
                                    country=country,
                                    coverage_percent=max(coverage_percent, 0.1)  # Use actual coverage from SQL function
                                )
                                country_count += 1
                            
                            except Country.DoesNotExist:
                                continue
            
            except DatasetCoverage.DoesNotExist:
                # No spatial data available, fall back to countries_covered if available
                if old_dataset.countries_covered:
                    country_count = self.create_country_relationships(dataset, old_dataset, {'skip_spatial': True})
        
        return country_count

    def create_classification_relationships(self, dataset: Dataset, old_dataset: OldDataset) -> int:
        """Create classification relationships from ArrayFields."""
        classification_count = 0
        
        # Map topic categories (ISO 19115)
        if old_dataset.topic_categories:
            for topic in old_dataset.topic_categories:
                cls = self.find_classification('iso19115', topic)
                if cls:
                    DatasetClassification.objects.create(
                        dataset=dataset,
                        classification=cls,
                        confidence=1.0,  # High confidence for ISO standards
                        is_primary=True if topic == old_dataset.topic_categories[0] else False
                    )
                    classification_count += 1
        
        # Map INSPIRE themes
        if old_dataset.inspire_themes:
            for theme in old_dataset.inspire_themes:
                cls = self.find_classification('inspire', theme)
                if cls:
                    DatasetClassification.objects.create(
                        dataset=dataset,
                        classification=cls,
                        confidence=1.0,  # High confidence for INSPIRE
                        is_primary=False
                    )
                    classification_count += 1
        
        # Map semantic themes
        if old_dataset.themes:
            for theme in old_dataset.themes:
                cls = self.find_classification('theme', theme)
                if cls:
                    DatasetClassification.objects.create(
                        dataset=dataset,
                        classification=cls,
                        confidence=0.8,  # Medium confidence for themes
                        is_primary=False
                    )
                    classification_count += 1
        
        # Map keywords as tags
        if old_dataset.keywords:
            for keyword in old_dataset.keywords[:10]:  # Limit to first 10 keywords
                cls = self.find_or_create_tag_classification(keyword)
                if cls:
                    DatasetClassification.objects.create(
                        dataset=dataset,
                        classification=cls,
                        confidence=0.6,  # Lower confidence for keywords
                        is_primary=False
                    )
                    classification_count += 1
        
        # Map semantic tags
        if old_dataset.semantic_tags:
            for tag in old_dataset.semantic_tags:
                cls = self.find_classification('tag', tag)
                if cls:
                    DatasetClassification.objects.create(
                        dataset=dataset,
                        classification=cls,
                        confidence=0.7,  # Medium confidence for semantic tags
                        is_primary=False
                    )
                    classification_count += 1
        
        return classification_count

    def create_dataset_endpoints(self, dataset: Dataset, old_dataset: OldDataset) -> int:
        """Create endpoint records from access methods and formats."""
        endpoint_count = 0
        
        if old_dataset.access_methods:
            for i, method in enumerate(old_dataset.access_methods):
                # Map method type
                method_type = self.map_access_method(method)
                
                # Set formats only for download/ftp endpoints to avoid over-attribution
                # Service endpoints (WMS/WFS/etc) typically don't expose file formats
                if method_type in {'download', 'ftp'}:
                    formats = old_dataset.formats_available or []
                else:
                    formats = []  # Service endpoints don't expose file formats
                
                # Create endpoint
                DatasetEndpoint.objects.create(
                    dataset=dataset,
                    method=method_type,
                    url=old_dataset.access_url or f"https://example.com/dataset/{dataset.external_id}",
                    layer_name=old_dataset.layer_name,
                    formats_available=formats,
                    is_primary=i == 0  # First method is primary
                )
                endpoint_count += 1
        
        elif old_dataset.access_url:
            # Create default endpoint if URL exists but no methods specified
            DatasetEndpoint.objects.create(
                dataset=dataset,
                method='download',
                url=old_dataset.access_url,
                layer_name=old_dataset.layer_name,
                formats_available=old_dataset.formats_available or [],
                is_primary=True
            )
            endpoint_count += 1
        
        return endpoint_count

    def create_dataset_usage(self, dataset: Dataset, old_dataset: OldDataset):
        """Create usage statistics record."""
        DatasetUsage.objects.create(
            dataset=dataset,
            view_count=old_dataset.view_count or 0,
            download_count=old_dataset.download_count or 0,
            api_call_count=0,  # Not available in old schema
            last_accessed=old_dataset.last_accessed,
            daily_stats={}  # Initialize empty
        )

    def create_dataset_metadata(self, dataset: Dataset, old_dataset: OldDataset):
        """Create metadata record with JSONB fields."""
        
        # Build OGC metadata
        ogc_metadata = {}
        if old_dataset.metadata_url:
            ogc_metadata['metadata_url'] = old_dataset.metadata_url
        if old_dataset.metadata_format:
            ogc_metadata['format'] = old_dataset.metadata_format
        
        # Build source payload
        source_payload = {
            'original_id': old_dataset.id,
            'source_url': old_dataset.source_url,
            'harvest_date': old_dataset.last_updated.isoformat() if old_dataset.last_updated else None
        }
        
        # Build lineage
        lineage = {}
        if old_dataset.lineage_statement:
            lineage['statement'] = old_dataset.lineage_statement
        if old_dataset.data_source:
            lineage['data_source'] = old_dataset.data_source.name
        
        # Contact info
        contact_info = {}
        if old_dataset.contact_name:
            contact_info['name'] = old_dataset.contact_name
        if old_dataset.contact_email:
            contact_info['email'] = old_dataset.contact_email
        if old_dataset.contact_organisation:
            contact_info['organisation'] = old_dataset.contact_organisation
        
        # Custom fields for other metadata
        custom_fields = {}
        if old_dataset.feature_types:
            custom_fields['feature_types'] = old_dataset.feature_types
        if old_dataset.scale_denominator:
            custom_fields['scale_denominator'] = old_dataset.scale_denominator
        if old_dataset.vertical_extent_min is not None:
            custom_fields['vertical_extent'] = {
                'min': old_dataset.vertical_extent_min,
                'max': old_dataset.vertical_extent_max
            }
        
        DatasetMetadata.objects.create(
            dataset=dataset,
            ogc_metadata=ogc_metadata,
            source_payload=source_payload,
            lineage=lineage,
            processing_level=old_dataset.processing_level,
            platform=old_dataset.platform,
            instruments=old_dataset.instruments or [],
            contact_info=contact_info,
            custom_fields=custom_fields
        )

    def find_classification(self, scheme: str, value: str) -> Optional[Classification]:
        """Find classification by scheme and value with fallback to database."""
        # Use helper function to generate normalised cache key
        key = self._generate_cache_key(scheme, value)
        if key and key in self.classification_cache:
            return self.classification_cache[key]
        
        # Cache miss - query database as fallback
        try:
            normalised_scheme = str(scheme).strip().lower()
            normalised_value = str(value).strip().lower()
            
            # Try exact code match first
            cls = Classification.objects.filter(
                scheme__iexact=normalised_scheme,
                code__iexact=normalised_value
            ).first()
            
            if not cls:
                # Try label match
                cls = Classification.objects.filter(
                    scheme__iexact=normalised_scheme,
                    label__iexact=normalised_value
                ).first()
            
            # Cache the result if found
            if cls and key:
                self.classification_cache[key] = cls
            
            return cls
            
        except Exception as e:
            if self.verbosity >= 2:
                self.stdout.write(
                    self.style.WARNING(f'Error querying classification for {scheme}:{value}: {str(e)}')
                )
            return None

    def find_or_create_tag_classification(self, keyword: str) -> Optional[Classification]:
        """Find or create a tag classification for keywords."""
        # Normalise keyword before lookup
        normalised_keyword = str(keyword).strip().lower() if keyword else None
        if not normalised_keyword:
            return None
        
        cls = self.find_classification('tag', normalised_keyword)
        
        if not cls and not self.dry_run:
            # Create new tag classification
            try:
                cls = Classification.objects.create(
                    code=normalised_keyword.replace(' ', '-'),
                    label=keyword,  # Use original keyword for label
                    scheme='tag',
                    description=f'Auto-generated tag from keyword: {keyword}',
                    is_active=True
                )
                # Add to cache using helper function
                key = self._generate_cache_key('tag', normalised_keyword)
                if key:
                    self.classification_cache[key] = cls
            
            except Exception:
                # Handle duplicate creation gracefully
                cls = self.find_classification('tag', normalised_keyword)
        
        return cls

    def map_data_type(self, resource_type: str) -> str:
        """Map old resource type to new data type enum."""
        mapping = {
            'dataset': 'tabular',
            'map': 'raster',
            'image': 'raster',
            'vector': 'vector',
            'raster': 'raster',
            'point_cloud': 'point_cloud',
            'mesh': 'mesh',
            'time_series': 'timeseries',
            'service': 'tabular'
        }
        return mapping.get(resource_type.lower(), 'tabular')

    def map_licensing(self, license_name: str) -> str:
        """Map old license name to new licensing enum."""
        license_lower = license_name.lower()
        
        if 'open' in license_lower or 'cc' in license_lower or 'ogl' in license_lower:
            return 'open'
        elif 'commercial' in license_lower or 'proprietary' in license_lower:
            return 'commercial'
        elif 'restricted' in license_lower or 'limited' in license_lower:
            return 'restricted'
        elif 'government' in license_lower or 'crown' in license_lower:
            return 'government'
        elif 'academic' in license_lower or 'research' in license_lower:
            return 'academic'
        else:
            return 'restricted'  # Default to most restrictive

    def map_access_method(self, method: str) -> str:
        """Map old access method to new method enum."""
        method_lower = method.lower()
        
        mapping = {
            'wms': 'wms',
            'wfs': 'wfs',
            'wcs': 'wcs',
            'wmts': 'wmts',
            'api': 'api',
            'rest': 'api',
            'download': 'download',
            'http': 'download',
            'ftp': 'ftp',
            'ogc': 'ogcapi'
        }
        
        for key, value in mapping.items():
            if key in method_lower:
                return value
        
        return 'download'  # Default

    def validate_coordinate_system(self, coordinate_system: str) -> str:
        """Validate coordinate system against allowed choices and return valid system."""
        # Valid coordinate system choices from Dataset model
        valid_choices = [
            'EPSG:4326',    # WGS84 Geographic
            'EPSG:3857',    # Web Mercator
            'EPSG:27700',   # British National Grid
            'EPSG:32630',   # UTM Zone 30N
            'EPSG:32631',   # UTM Zone 31N
        ]
        
        if not coordinate_system:
            return 'EPSG:4326'  # Default
        
        # Check if the coordinate system is in our allowed list
        if coordinate_system in valid_choices:
            return coordinate_system
        
        # Try to map common variations
        coordinate_system_upper = coordinate_system.upper()
        
        # Map common EPSG formats
        if coordinate_system_upper in ['4326', 'WGS84']:
            return 'EPSG:4326'
        elif coordinate_system_upper in ['3857', 'WEB MERCATOR', 'WEBMERCATOR']:
            return 'EPSG:3857'
        elif coordinate_system_upper in ['27700', 'OSGB36', 'BNG']:
            return 'EPSG:27700'
        elif coordinate_system_upper in ['32630']:
            return 'EPSG:32630'
        elif coordinate_system_upper in ['32631']:
            return 'EPSG:32631'
        
        # Log warning about unsupported coordinate system
        if self.verbosity >= 2:
            self.stdout.write(
                self.style.WARNING(f'Unsupported coordinate system "{coordinate_system}", defaulting to EPSG:4326')
            )
        
        return 'EPSG:4326'  # Default fallback

    def validate_dataset_migration(self, old_dataset: OldDataset):
        """Validate that a dataset can be migrated (dry run)."""
        # Check title (migration provides fallback, so warn instead of error)
        if not old_dataset.title:
            if self.verbosity >= 1:
                self.stdout.write(
                    self.style.WARNING(f"Dataset {old_dataset.id} missing title, will use fallback: 'Dataset {old_dataset.id}'")
                )
        
        # Check data source (required for migration)
        if not old_dataset.data_source:
            raise ValueError(f"Dataset {old_dataset.id} missing required data source")
        
        # Check data type mapping against model choices
        data_type = self.map_data_type(old_dataset.resource_type or 'tabular')
        valid_data_types = {choice[0] for choice in Dataset.DATA_TYPE_CHOICES}
        if data_type not in valid_data_types:
            raise ValueError(f"Dataset {old_dataset.id} has invalid data type: {data_type}")

    def run_post_migration_tasks(self):
        """Run post-migration optimization tasks."""
        if not self.dry_run:
            self.stdout.write('Running post-migration tasks...')
            
            with connection.cursor() as cursor:
                # Search vectors are now maintained by triggers
                # Update statistics
                tables = ['dataset', 'dataset_coverage', 'dataset_country', 
                         'dataset_classification', 'dataset_endpoint', 'dataset_usage', 'dataset_metadata']
                for table in tables:
                    cursor.execute(f"ANALYZE {table};")
            
            self.stdout.write('  ✓ Updated search vectors and table statistics')

    def report_batch_progress(self, processed: int, total: int, batch_size: int):
        """Report progress for current batch."""
        batch_time = time.time() - self.batch_start_time
        rate = batch_size / batch_time if batch_time > 0 else 0
        percentage = (processed / total) * 100
        
        eta_seconds = ((total - processed) / rate) if rate > 0 else 0
        eta_minutes = int(eta_seconds // 60)
        eta_hours = int(eta_minutes // 60)
        eta_minutes = eta_minutes % 60
        
        eta_str = f"{eta_hours:02d}:{eta_minutes:02d}" if eta_hours > 0 else f"{eta_minutes}m"
        
        self.stdout.write(
            f'Progress: {processed:,}/{total:,} ({percentage:.1f}%) - '
            f'{rate:.1f} datasets/sec - ETA: {eta_str}'
        )

    def display_migration_summary(self):
        """Display final migration summary."""
        self.stdout.write('\n' + '='*60)
        self.stdout.write('MIGRATION SUMMARY')
        self.stdout.write('='*60)
        
        summary_items = [
            ('Datasets processed', self.stats['datasets_processed']),
            ('Datasets migrated', self.stats['datasets_migrated']),
            ('Coverage records created', self.stats['coverage_records']),
            ('Country relationships created', self.stats['country_relationships']),
            ('Classification relationships created', self.stats['classification_relationships']),
            ('Endpoint records created', self.stats['endpoint_records']),
            ('Usage records created', self.stats['usage_records']),
            ('Metadata records created', self.stats['metadata_records']),
            ('Errors encountered', self.stats['errors']),
            ('Records skipped', self.stats['skipped']),
        ]
        
        for item, count in summary_items:
            self.stdout.write(f'{item:.<40} {count:>15,}')
        
        self.stdout.write('='*60)
        
        if self.stats['errors'] > 0:
            self.stdout.write(
                self.style.WARNING(f'Migration completed with {self.stats["errors"]} errors. Check logs for details.')
            )
        else:
            self.stdout.write(
                self.style.SUCCESS('Migration completed successfully with no errors!')
            )