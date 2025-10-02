"""
Django management command for normalized schema migration.

This command provides a standardized way to migrate from the legacy dataset
structure to the new normalized schema, with comprehensive validation,
rollback support, and progress monitoring.

Usage:
    python manage.py migrate_normalized_schema
    python manage.py migrate_normalized_schema --dry-run
    python manage.py migrate_normalized_schema --validate-only
    python manage.py migrate_normalized_schema --rollback
"""

import json
import logging
import sys
from datetime import datetime
from typing import Dict, List, Tuple, Optional

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, connections
from django.db.models import Count, Q
from django.contrib.gis import geos
from django.contrib.postgres.search import SearchVector
from django.utils import timezone
from django.conf import settings

from datasets.models import Dataset
from datasets.models.normalized_schema import (
    DatasetMetadata, DatasetCoverage, DatasetUsage, DatasetEndpoint,
    Country, DatasetCountry, Classification, DatasetClassification
)

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Migrate datasets from legacy structure to normalized schema'
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.stats = {
            'total_datasets': 0,
            'migrated_datasets': 0,
            'failed_datasets': 0,
            'coverage_records': 0,
            'usage_records': 0,
            'endpoint_records': 0,
            'country_relationships': 0,
            'classification_relationships': 0,
            'start_time': None,
            'end_time': None,
        }
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be migrated without making changes',
        )
        parser.add_argument(
            '--validate-only',
            action='store_true',
            help='Only validate the current state without migrating',
        )
        parser.add_argument(
            '--rollback',
            action='store_true',
            help='Rollback the normalized schema (DESTRUCTIVE)',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Number of datasets to process per batch (default: 1000)',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force migration even if normalized data already exists',
        )
        parser.add_argument(
            '--export-report',
            type=str,
            help='Export migration report to JSON file',
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        self.stats['start_time'] = timezone.now()
        
        try:
            if options['validate_only']:
                self.validate_schema_state()
            elif options['rollback']:
                self.handle_rollback(options)
            else:
                self.handle_migration(options)
                
        except Exception as e:
            logger.error(f"Command failed: {str(e)}")
            raise CommandError(f"Migration failed: {str(e)}")
        
        finally:
            self.stats['end_time'] = timezone.now()
            self.output_final_report(options)
    
    def validate_schema_state(self):
        """Validate the current state of the database schema."""
        self.stdout.write(self.style.HTTP_INFO("🔍 Validating database schema state..."))
        
        # Check if normalized tables exist
        normalized_models = [
            ('DatasetCoverage', DatasetCoverage),
            ('DatasetUsage', DatasetUsage),
            ('DatasetEndpoint', DatasetEndpoint),
            ('DatasetCountry', DatasetCountry),
            ('DatasetClassification', DatasetClassification),
        ]
        
        validation_results = {}
        
        for model_name, model_class in normalized_models:
            try:
                count = model_class.objects.count()
                validation_results[model_name] = {
                    'exists': True,
                    'count': count,
                    'status': 'OK' if count > 0 else 'EMPTY'
                }
            except Exception as e:
                validation_results[model_name] = {
                    'exists': False,
                    'error': str(e),
                    'status': 'ERROR'
                }
        
        # Check dataset integrity
        total_datasets = Dataset.objects.count()
        datasets_with_coverage = DatasetCoverage.objects.values('dataset').distinct().count()
        datasets_with_usage = DatasetUsage.objects.values('dataset').distinct().count()
        
        self.stdout.write("\n" + "="*60)
        self.stdout.write(self.style.HTTP_INFO("SCHEMA VALIDATION REPORT"))
        self.stdout.write("="*60)
        
        self.stdout.write(f"📊 Dataset Statistics:")
        self.stdout.write(f"  - Total datasets: {total_datasets}")
        self.stdout.write(f"  - Datasets with coverage: {datasets_with_coverage}")
        self.stdout.write(f"  - Datasets with usage stats: {datasets_with_usage}")
        
        self.stdout.write(f"\n🗃️  Normalized Tables:")
        for model_name, results in validation_results.items():
            status_color = {
                'OK': self.style.SUCCESS,
                'EMPTY': self.style.WARNING,
                'ERROR': self.style.ERROR
            }.get(results['status'], self.style.HTTP_INFO)
            
            if results['exists']:
                self.stdout.write(
                    f"  - {model_name}: {status_color(results['status'])} "
                    f"({results['count']} records)"
                )
            else:
                self.stdout.write(
                    f"  - {model_name}: {self.style.ERROR('MISSING')} "
                    f"({results.get('error', 'Table not found')})"
                )
        
        # Provide recommendations
        self.stdout.write(f"\n📋 Recommendations:")
        
        if total_datasets == 0:
            self.stdout.write(self.style.WARNING("  ⚠️  No datasets found - nothing to migrate"))
        elif datasets_with_coverage == 0 and datasets_with_usage == 0:
            self.stdout.write(self.style.HTTP_INFO("  ✅ Ready for initial migration"))
        elif datasets_with_coverage < total_datasets or datasets_with_usage < total_datasets:
            self.stdout.write(self.style.WARNING("  ⚠️  Partial migration detected - consider re-running"))
        else:
            self.stdout.write(self.style.SUCCESS("  ✅ Migration appears complete"))
        
        return validation_results
    
    def handle_migration(self, options):
        """Handle the main migration process."""
        dry_run = options['dry_run']
        force = options['force']
        batch_size = options['batch_size']
        
        action = "DRY RUN" if dry_run else "MIGRATION"
        self.stdout.write(
            self.style.HTTP_INFO(f"🚀 Starting normalized schema {action}...")
        )
        
        # Pre-migration validation
        if not force:
            existing_data = self.check_existing_normalized_data()
            if existing_data:
                raise CommandError(
                    "Normalized data already exists. Use --force to override or "
                    "--validate-only to check current state."
                )
        
        # Get datasets to migrate
        datasets_queryset = Dataset.objects.select_related().prefetch_related(
            'countries', 'classifications'
        ).order_by('id')
        
        self.stats['total_datasets'] = datasets_queryset.count()
        
        if self.stats['total_datasets'] == 0:
            self.stdout.write(self.style.WARNING("No datasets found to migrate."))
            return
        
        self.stdout.write(f"📊 Found {self.stats['total_datasets']} datasets to migrate")
        
        if dry_run:
            self.simulate_migration(datasets_queryset, batch_size)
        else:
            self.execute_migration(datasets_queryset, batch_size)
    
    def check_existing_normalized_data(self) -> bool:
        """Check if normalized data already exists."""
        counts = {
            'coverage': DatasetCoverage.objects.count(),
            'usage': DatasetUsage.objects.count(),
            'endpoints': DatasetEndpoint.objects.count(),
        }
        
        total_normalized = sum(counts.values())
        
        if total_normalized > 0:
            self.stdout.write(
                self.style.WARNING(
                    f"Found existing normalized data: "
                    f"{counts['coverage']} coverage, "
                    f"{counts['usage']} usage, "
                    f"{counts['endpoints']} endpoint records"
                )
            )
            return True
        
        return False
    
    def simulate_migration(self, datasets_queryset, batch_size):
        """Simulate the migration without making changes."""
        self.stdout.write(self.style.HTTP_INFO("🔍 Simulating migration (no changes will be made)..."))
        
        simulated_stats = {
            'coverage_records': 0,
            'usage_records': 0,
            'endpoint_records': 0,
            'country_relationships': 0,
            'classification_relationships': 0,
        }
        
        for dataset in datasets_queryset.iterator(chunk_size=batch_size):
            # Simulate coverage creation
            if hasattr(dataset, 'geometry') and dataset.geometry:
                simulated_stats['coverage_records'] += 1
            
            # Simulate usage stats creation
            simulated_stats['usage_records'] += 1
            
            # Simulate endpoint creation
            if hasattr(dataset, 'endpoint_url') and dataset.endpoint_url:
                simulated_stats['endpoint_records'] += 1
            
            # Simulate country relationships
            if hasattr(dataset, 'countries'):
                simulated_stats['country_relationships'] += dataset.countries.count()
            
            # Simulate classification relationships
            if hasattr(dataset, 'classifications'):
                simulated_stats['classification_relationships'] += dataset.classifications.count()
        
        # Output simulation results
        self.stdout.write("\n" + "="*50)
        self.stdout.write(self.style.HTTP_INFO("MIGRATION SIMULATION RESULTS"))
        self.stdout.write("="*50)
        
        for key, value in simulated_stats.items():
            self.stdout.write(f"  - {key.replace('_', ' ').title()}: {value}")
        
        self.stdout.write(
            self.style.SUCCESS(
                f"\n✅ Simulation complete. Would process {self.stats['total_datasets']} datasets."
            )
        )
    
    def execute_migration(self, datasets_queryset, batch_size):
        """Execute the actual migration."""
        self.stdout.write(self.style.HTTP_INFO("⚙️  Executing migration..."))
        
        total_batches = (self.stats['total_datasets'] + batch_size - 1) // batch_size
        
        for batch_num, batch_start in enumerate(range(0, self.stats['total_datasets'], batch_size)):
            batch_end = min(batch_start + batch_size, self.stats['total_datasets'])
            
            self.stdout.write(
                f"📦 Processing batch {batch_num + 1}/{total_batches} "
                f"(datasets {batch_start + 1}-{batch_end})"
            )
            
            batch_datasets = datasets_queryset[batch_start:batch_end]
            
            with transaction.atomic():
                for dataset in batch_datasets:
                    try:
                        self.migrate_single_dataset(dataset)
                        self.stats['migrated_datasets'] += 1
                        
                        if self.stats['migrated_datasets'] % 100 == 0:
                            self.stdout.write(
                                f"  ✅ Migrated {self.stats['migrated_datasets']}"
                                f"/{self.stats['total_datasets']} datasets"
                            )
                    
                    except Exception as e:
                        logger.error(f"Failed to migrate dataset {dataset.id}: {str(e)}")
                        self.stats['failed_datasets'] += 1
                        
                        # Continue with other datasets in the batch
                        continue
        
        # Final validation
        self.validate_migration_results()
    
    def migrate_single_dataset(self, dataset):
        """Migrate a single dataset to the normalized schema."""
        
        # 1. Create or update coverage data
        if hasattr(dataset, 'geometry') and dataset.geometry:
            coverage, created = DatasetCoverage.objects.get_or_create(
                dataset=dataset,
                defaults={
                    'geometry': dataset.geometry,
                    'bbox': getattr(dataset, 'bbox', None),
                    'area_km2': getattr(dataset, 'area_km2', None),
                    'centroid': dataset.geometry.centroid if dataset.geometry else None,
                }
            )
            if created:
                self.stats['coverage_records'] += 1
        
        # 2. Create or update usage statistics
        usage, created = DatasetUsage.objects.get_or_create(
            dataset=dataset,
            defaults={
                'view_count': getattr(dataset, 'view_count', 0) or 0,
                'download_count': getattr(dataset, 'download_count', 0) or 0,
                'last_accessed': getattr(dataset, 'last_accessed', None),
                'popularity_score': self.calculate_popularity_score(
                    getattr(dataset, 'view_count', 0) or 0,
                    getattr(dataset, 'download_count', 0) or 0
                ),
            }
        )
        if created:
            self.stats['usage_records'] += 1
        
        # 3. Create endpoint information if available
        if hasattr(dataset, 'endpoint_url') and dataset.endpoint_url:
            endpoint, created = DatasetEndpoint.objects.get_or_create(
                dataset=dataset,
                defaults={
                    'url': dataset.endpoint_url,
                    'endpoint_type': getattr(dataset, 'endpoint_type', 'api'),
                    'format': getattr(dataset, 'format', 'json'),
                    'is_active': getattr(dataset, 'is_active', True),
                }
            )
            if created:
                self.stats['endpoint_records'] += 1
        
        # 4. Migrate country relationships
        self.migrate_country_relationships(dataset)
        
        # 5. Migrate classification relationships
        self.migrate_classification_relationships(dataset)
    
    def migrate_country_relationships(self, dataset):
        """Migrate country relationships for a dataset."""
        if hasattr(dataset, 'countries') and dataset.countries.exists():
            for country in dataset.countries.all():
                relationship, created = DatasetCountry.objects.get_or_create(
                    dataset=dataset,
                    country=country
                )
                if created:
                    self.stats['country_relationships'] += 1
    
    def migrate_classification_relationships(self, dataset):
        """Migrate classification relationships for a dataset."""
        if hasattr(dataset, 'classifications') and dataset.classifications.exists():
            for classification in dataset.classifications.all():
                relationship, created = DatasetClassification.objects.get_or_create(
                    dataset=dataset,
                    classification=classification
                )
                if created:
                    self.stats['classification_relationships'] += 1
    
    def calculate_popularity_score(self, view_count: int, download_count: int) -> float:
        """Calculate popularity score based on views and downloads."""
        if not view_count:
            return 0.0
        return float(view_count * 0.7 + (download_count or 0) * 0.3)
    
    def validate_migration_results(self):
        """Validate that migration completed successfully."""
        self.stdout.write(self.style.HTTP_INFO("🔍 Validating migration results..."))
        
        # Check data consistency
        original_count = self.stats['total_datasets']
        migrated_count = self.stats['migrated_datasets']
        
        if migrated_count != original_count:
            raise CommandError(
                f"Migration incomplete: {migrated_count}/{original_count} datasets migrated"
            )
        
        # Check normalized data counts
        actual_coverage = DatasetCoverage.objects.count()
        actual_usage = DatasetUsage.objects.count()
        
        self.stdout.write(
            self.style.SUCCESS(
                f"✅ Migration validation passed: "
                f"{migrated_count} datasets, "
                f"{actual_coverage} coverage records, "
                f"{actual_usage} usage records"
            )
        )
    
    def handle_rollback(self, options):
        """Handle rollback of normalized schema."""
        if not options['force']:
            confirm = input(
                "⚠️  This will DELETE all normalized schema data. "
                "Are you sure? Type 'DELETE' to confirm: "
            )
            if confirm != 'DELETE':
                self.stdout.write(self.style.WARNING("Rollback cancelled."))
                return
        
        self.stdout.write(self.style.ERROR("🗑️  Rolling back normalized schema..."))
        
        # Count records before deletion
        counts = {
            'DatasetCountry': DatasetCountry.objects.count(),
            'DatasetClassification': DatasetClassification.objects.count(),
            'DatasetEndpoint': DatasetEndpoint.objects.count(),
            'DatasetUsage': DatasetUsage.objects.count(),
            'DatasetCoverage': DatasetCoverage.objects.count(),
        }
        
        total_records = sum(counts.values())
        
        if total_records == 0:
            self.stdout.write(self.style.WARNING("No normalized data found to rollback."))
            return
        
        # Delete in reverse dependency order
        with transaction.atomic():
            for model_name, count in counts.items():
                if count > 0:
                    self.stdout.write(f"  🗑️  Deleting {count} {model_name} records...")
                    
                    if model_name == 'DatasetCountry':
                        DatasetCountry.objects.all().delete()
                    elif model_name == 'DatasetClassification':
                        DatasetClassification.objects.all().delete()
                    elif model_name == 'DatasetEndpoint':
                        DatasetEndpoint.objects.all().delete()
                    elif model_name == 'DatasetUsage':
                        DatasetUsage.objects.all().delete()
                    elif model_name == 'DatasetCoverage':
                        DatasetCoverage.objects.all().delete()
        
        self.stdout.write(
            self.style.SUCCESS(f"✅ Rollback complete. Deleted {total_records} records.")
        )
    
    def output_final_report(self, options):
        """Output the final migration report."""
        duration = self.stats['end_time'] - self.stats['start_time']
        
        self.stdout.write("\n" + "="*60)
        self.stdout.write(self.style.HTTP_INFO("MIGRATION REPORT"))
        self.stdout.write("="*60)
        
        self.stdout.write(f"📅 Started: {self.stats['start_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        self.stdout.write(f"📅 Completed: {self.stats['end_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        self.stdout.write(f"⏱️  Duration: {duration}")
        
        self.stdout.write(f"\n📊 Dataset Statistics:")
        self.stdout.write(f"  - Total datasets: {self.stats['total_datasets']}")
        self.stdout.write(f"  - Successfully migrated: {self.stats['migrated_datasets']}")
        self.stdout.write(f"  - Failed: {self.stats['failed_datasets']}")
        
        self.stdout.write(f"\n🗃️  Normalized Records Created:")
        self.stdout.write(f"  - Coverage records: {self.stats['coverage_records']}")
        self.stdout.write(f"  - Usage records: {self.stats['usage_records']}")
        self.stdout.write(f"  - Endpoint records: {self.stats['endpoint_records']}")
        self.stdout.write(f"  - Country relationships: {self.stats['country_relationships']}")
        self.stdout.write(f"  - Classification relationships: {self.stats['classification_relationships']}")
        
        # Export report if requested
        if options.get('export_report'):
            self.export_report_json(options['export_report'])
        
        # Final status
        if self.stats['failed_datasets'] == 0:
            self.stdout.write(
                self.style.SUCCESS(f"\n🎉 Migration completed successfully!")
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f"\n⚠️  Migration completed with {self.stats['failed_datasets']} failures. "
                    f"Check logs for details."
                )
            )
    
    def export_report_json(self, filename):
        """Export migration report to JSON file."""
        report_data = {
            'migration_report': {
                'timestamp': self.stats['end_time'].isoformat(),
                'duration_seconds': (self.stats['end_time'] - self.stats['start_time']).total_seconds(),
                'statistics': self.stats,
                'success': self.stats['failed_datasets'] == 0,
            }
        }
        
        try:
            with open(filename, 'w') as f:
                json.dump(report_data, f, indent=2, default=str)
            
            self.stdout.write(
                self.style.SUCCESS(f"📄 Migration report exported to: {filename}")
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"Failed to export report to {filename}: {str(e)}")
            )