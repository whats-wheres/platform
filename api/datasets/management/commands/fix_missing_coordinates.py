"""
Management command to identify and fix datasets with missing coordinate data.

Usage:
    python manage.py fix_missing_coordinates --dry-run
    python manage.py fix_missing_coordinates --fix
"""

from django.core.management.base import BaseCommand
from django.contrib.gis.geos import Polygon
from datasets.models import LegacyDataset
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Identify and fix datasets with missing coordinate data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Only identify issues without making changes',
        )
        parser.add_argument(
            '--fix',
            action='store_true',
            help='Fix identified coordinate issues',
        )
        parser.add_argument(
            '--dataset-id',
            type=str,
            help='Fix specific dataset by ID',
        )

    def handle(self, *args, **options):
        self.stdout.write('Analysing dataset coordinate data...')

        # Use the correct normalized Dataset model
        from datasets.models import Dataset, DatasetCoverage
        from django.contrib.gis.geos import Polygon

        # Query datasets with missing or invalid coordinates
        datasets_with_issues = []

        # Check for datasets without coverage records (missing spatial data entirely)
        datasets_without_coverage = Dataset.objects.filter(
            coverage__isnull=True,
            is_public=True,
            is_active=True
        ).values('id', 'title', 'data_type', 'data_source__name')

        self.stdout.write(f'\n=== Datasets without coverage records ({datasets_without_coverage.count()}) ===')
        for dataset in datasets_without_coverage:
            self.stdout.write(f"ID: {dataset['id']}")
            self.stdout.write(f"Title: {dataset['title']}")
            self.stdout.write(f"Data Type: {dataset['data_type']}")
            self.stdout.write(f"Data Source: {dataset['data_source__name']}")
            self.stdout.write('-' * 80)

            datasets_with_issues.append({
                'dataset': dataset,
                'issue_type': 'missing_coverage',
                'has_potential_fix': True  # Can create coverage from global bounds if needed
            })

        # Check for datasets with null geometry in coverage records
        datasets_with_null_geometry = Dataset.objects.filter(
            coverage__geometry__isnull=True,
            is_public=True,
            is_active=True
        ).select_related('coverage').values('id', 'title', 'data_type', 'data_source__name', 'coverage__bbox')

        self.stdout.write(f'\n=== Datasets with NULL geometry in coverage ({datasets_with_null_geometry.count()}) ===')
        for dataset in datasets_with_null_geometry:
            self.stdout.write(f"ID: {dataset['id']}")
            self.stdout.write(f"Title: {dataset['title']}")
            self.stdout.write(f"Data Type: {dataset['data_type']}")
            self.stdout.write(f"Data Source: {dataset['data_source__name']}")
            self.stdout.write(f"Has BBox: {'Yes' if dataset['coverage__bbox'] else 'No'}")
            self.stdout.write('-' * 80)

            datasets_with_issues.append({
                'dataset': dataset,
                'issue_type': 'null_geometry',
                'has_bbox': dataset['coverage__bbox'] is not None
            })

        # Check for datasets with invalid bounding boxes (empty or point geometries)
        invalid_bbox_datasets = []
        try:
            from django.db import connection
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT d.id, d.title, d.data_type, ds.name as data_source_name
                    FROM dataset d
                    INNER JOIN dataset_coverage dc ON d.id = dc.dataset_id
                    INNER JOIN core_datasource ds ON d.data_source_id = ds.id
                    WHERE d.is_public = true AND d.is_active = true
                    AND (
                        dc.bbox IS NULL OR
                        ST_IsEmpty(dc.bbox) = true OR
                        ST_Area(dc.bbox) = 0
                    )
                    LIMIT 50
                """)
                invalid_bbox_datasets = cursor.fetchall()
        except Exception as e:
            self.stdout.write(f"Error checking invalid bbox datasets: {e}")

        self.stdout.write(f'\n=== Datasets with invalid bounding boxes ({len(invalid_bbox_datasets)}) ===')
        for dataset in invalid_bbox_datasets:
            self.stdout.write(f"ID: {dataset[0]}")
            self.stdout.write(f"Title: {dataset[1]}")
            self.stdout.write(f"Data Type: {dataset[2]}")
            self.stdout.write(f"Data Source: {dataset[3]}")
            self.stdout.write('-' * 80)

        # Specific check for the datasets mentioned in the logs
        problem_titles = [
            "SRTM Global 30m Digital Elevation Model",
            "USGS Earthquake Catalog - Configured Region",
            "Global Geologic Map Database",
            "Landsat Collection 2 Level-2 Surface Reflectance",
            "ASTER Global Digital Elevation Model V3"
        ]

        self.stdout.write(f'\n=== Specific Problem Datasets ===')
        for title in problem_titles:
            datasets = Dataset.objects.filter(
                title__icontains=title.split()[0]
            ).select_related('coverage', 'data_source')
            
            for dataset in datasets:
                self.stdout.write(f"ID: {dataset.id}")
                self.stdout.write(f"Title: {dataset.title}")
                self.stdout.write(f"Data Source: {dataset.data_source.name}")
                
                if hasattr(dataset, 'coverage') and dataset.coverage:
                    coverage = dataset.coverage
                    self.stdout.write(f"Coverage Record: Present")
                    self.stdout.write(f"Geometry: {'Present' if coverage.geometry else 'NULL'}")
                    self.stdout.write(f"BBox: {'Present' if coverage.bbox else 'NULL'}")
                    self.stdout.write(f"Area (sq km): {coverage.area_sqkm or 'Unknown'}")
                    
                    if coverage.geometry:
                        self.stdout.write(f"Geometry Type: {coverage.geometry.geom_type}")
                        self.stdout.write(f"Geometry SRID: {coverage.geometry.srid}")
                        self.stdout.write(f"Geometry Valid: {coverage.geometry.valid}")
                        self.stdout.write(f"Geometry Empty: {coverage.geometry.empty}")
                else:
                    self.stdout.write(f"Coverage Record: MISSING")

                self.stdout.write('-' * 80)

        # Fix logic
        if options['fix'] and not options['dry_run']:
            self.stdout.write('\n=== FIXING COORDINATE ISSUES ===')
            fixed_count = 0

            # Fix datasets without coverage records
            for issue in datasets_with_issues:
                if issue['issue_type'] == 'missing_coverage':
                    dataset_data = issue['dataset']
                    
                    try:
                        dataset = Dataset.objects.get(id=dataset_data['id'])
                        
                        # Create global coverage for global datasets
                        if any(keyword in dataset.title.lower() for keyword in ['global', 'world', 'worldwide', 'earth', 'srtm', 'aster']):
                            global_bbox = Polygon.from_bbox((-180, -90, 180, 90))
                            global_bbox.srid = 4326
                            
                            coverage, created = DatasetCoverage.objects.get_or_create(
                                dataset=dataset,
                                defaults={
                                    'geometry': global_bbox,
                                    'bbox': global_bbox,
                                    'area_sqkm': 510000000  # Approximate Earth surface area
                                }
                            )
                            
                            if created:
                                self.stdout.write(f"Created global coverage for: {dataset.title}")
                                fixed_count += 1
                            else:
                                self.stdout.write(f"Coverage already exists for: {dataset.title}")

                    except Exception as e:
                        self.stdout.write(f"Error fixing coverage for {dataset_data['title']}: {e}")

                elif issue['issue_type'] == 'null_geometry' and issue.get('has_bbox'):
                    dataset_data = issue['dataset']
                    
                    try:
                        dataset = Dataset.objects.get(id=dataset_data['id'])
                        
                        if hasattr(dataset, 'coverage') and dataset.coverage and dataset.coverage.bbox:
                            coverage = dataset.coverage
                            # Use existing bbox as geometry if geometry is null
                            if not coverage.geometry and coverage.bbox:
                                coverage.geometry = coverage.bbox
                                coverage.save(update_fields=['geometry'])
                                
                                self.stdout.write(f"Fixed null geometry using bbox for: {dataset.title}")
                                fixed_count += 1

                    except Exception as e:
                        self.stdout.write(f"Error fixing geometry for {dataset_data['title']}: {e}")

            self.stdout.write(f'\n=== SUMMARY ===')
            self.stdout.write(f"Fixed {fixed_count} datasets with coordinate issues")

        elif options['dry_run']:
            self.stdout.write('\n=== DRY RUN MODE - No changes made ===')
            self.stdout.write(f"Found {len(datasets_with_issues)} datasets with coordinate issues")
            self.stdout.write("Use --fix to apply fixes")

        else:
            self.stdout.write('\n=== Use --dry-run to analyse or --fix to apply changes ===')