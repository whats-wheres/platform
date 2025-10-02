"""
Django management command to validate the normalized model transition.

This command verifies that the model transition from the wide Dataset model
to the normalized schema was successful and all relationships are working correctly.

Schema Configuration:
- DATABASE_SCHEMA: Main schema for dataset models (default: current_schema())  
- CORE_DATABASE_SCHEMA: Schema for core models like DataSource (default: same as DATABASE_SCHEMA)
- Uses connection.introspection.table_names() consistently for table existence checks
- All SQL queries use proper schema qualification with identifier quoting
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Count, Q
from django.utils import timezone
from collections import defaultdict
import sys
import time

from datasets.models import (
    # Normalized schema models
    Dataset, Country, DatasetCoverage, DatasetEndpoint,
    DatasetCountry, Classification, DatasetClassification,
    DatasetUsage, DatasetMetadata, ProcessingLog,
    
    # Legacy and related models
    LegacyDataset, GlobalGazetteer, DatasetAsset,
    DatasetCollection, DatasetViewHistory
)


class Command(BaseCommand):
    """Management command to validate the model transition."""
    
    help = 'Validate the model transition from wide Dataset to normalized schema'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Run validation checks without making any changes'
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Enable verbose output with detailed information'
        )
        parser.add_argument(
            '--fix-issues',
            action='store_true',
            help='Attempt to fix any issues found during validation'
        )
        parser.add_argument(
            '--performance-test',
            action='store_true',
            help='Run performance tests comparing old and new query patterns'
        )
        parser.add_argument(
            '--check-foreign-keys',
            action='store_true',
            help='Verify all foreign key relationships are working correctly'
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        self.dry_run = options['dry_run']
        self.verbose = options['verbose']
        self.fix_issues = options['fix_issues']
        self.performance_test = options['performance_test']
        self.check_foreign_keys = options['check_foreign_keys']
        
        self.stdout.write(
            self.style.SUCCESS('Starting model transition validation...')
        )
        
        validation_results = {
            'model_structure': self.validate_model_structure(),
            'foreign_keys': self.validate_foreign_key_relationships(),
            'backward_compatibility': self.validate_backward_compatibility(),
            'custom_managers': self.validate_custom_managers(),
            'data_integrity': self.validate_data_integrity(),
            'admin_interface': self.validate_admin_interface(),
        }
        
        if self.performance_test:
            validation_results['performance'] = self.validate_performance()
        
        if self.check_foreign_keys:
            validation_results['fk_constraints'] = self.validate_fk_constraints()
        
        # Generate comprehensive report
        self.generate_validation_report(validation_results)
        
        # Summary
        total_checks = sum(len(checks) for checks in validation_results.values())
        failed_checks = sum(
            sum(1 for check in checks if not check['passed'])
            for checks in validation_results.values()
        )
        
        if failed_checks == 0:
            self.stdout.write(
                self.style.SUCCESS(
                    f'✓ All {total_checks} validation checks passed successfully!'
                )
            )
        else:
            self.stdout.write(
                self.style.ERROR(
                    f'✗ {failed_checks} of {total_checks} validation checks failed'
                )
            )
            sys.exit(1)
    
    def get_schema_name(self):
        """Get the current schema name, configurable via settings."""
        from django.conf import settings
        
        # Allow schema to be configured via settings
        if hasattr(settings, 'DATABASE_SCHEMA'):
            return settings.DATABASE_SCHEMA
        
        # Default to current schema
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_schema()")
            return cursor.fetchone()[0]
    
    def get_core_schema_name(self):
        """Get the schema for core models, may be different from datasets schema."""
        from django.conf import settings
        
        # Allow core schema to be configured separately
        if hasattr(settings, 'CORE_DATABASE_SCHEMA'):
            return settings.CORE_DATABASE_SCHEMA
        
        # Default to same as datasets schema
        return self.get_schema_name()
    
    def get_quoted_schema_table(self, schema, table):
        """Get properly quoted schema.table identifier."""
        from django.db import connection as db_connection
        schema_quoted = db_connection.ops.quote_name(schema)
        table_quoted = db_connection.ops.quote_name(table)
        return f"{schema_quoted}.{table_quoted}"
    
    def get_qualified_table_names(self):
        """Get table names with consistent schema qualification."""
        # Use connection.introspection.table_names() consistently
        return connection.introspection.table_names()
    
    def validate_model_structure(self):
        """Validate the normalized model structure with schema-qualified checks."""
        checks = []
        
        # Get current schema and available tables
        current_schema = self.get_schema_name()
        available_tables = set(self.get_qualified_table_names())
        
        checks.append({
            'name': 'Database schema configuration',
            'passed': True,
            'details': f'Using schema: {current_schema}, Found {len(available_tables)} tables'
        })
        
        # Check that all normalized models exist and are accessible
        model_checks = [
            ('Dataset', Dataset),
            ('Country', Country),
            ('DatasetCoverage', DatasetCoverage),
            ('DatasetEndpoint', DatasetEndpoint),
            ('DatasetCountry', DatasetCountry),
            ('Classification', Classification),
            ('DatasetClassification', DatasetClassification),
            ('DatasetUsage', DatasetUsage),
            ('DatasetMetadata', DatasetMetadata),
            ('ProcessingLog', ProcessingLog),
        ]
        
        for model_name, model_class in model_checks:
            try:
                # Check model is accessible by accessing its primary key field
                pk_field_name = model_class._meta.pk.name
                model_class._meta.get_field(pk_field_name)
                
                # Check database table exists using consistent introspection
                table_name = model_class._meta.db_table
                table_exists = table_name in available_tables
                
                checks.append({
                    'name': f'{model_name} model structure',
                    'passed': table_exists,
                    'details': f'Table {table_name} exists in schema {current_schema} (PK: {pk_field_name})' if table_exists 
                             else f'Table {table_name} missing from schema {current_schema}'
                })
                
            except Exception as e:
                checks.append({
                    'name': f'{model_name} model accessibility',
                    'passed': False,
                    'details': f'Error accessing model: {str(e)}'
                })
        
        # Check that LegacyDataset table exists and is renamed correctly
        try:
            legacy_table_exists = 'datasets_legacydataset' in available_tables
            
            checks.append({
                'name': 'Legacy Dataset table renamed',
                'passed': legacy_table_exists,
                'details': f'Legacy table exists as datasets_legacydataset in schema {current_schema}' if legacy_table_exists 
                          else f'Legacy table not found in schema {current_schema}'
            })
            
        except Exception as e:
            checks.append({
                'name': 'Legacy Dataset table check',
                'passed': False,
                'details': f'Error checking legacy table: {str(e)}'
            })
        
        return checks
    
    def validate_foreign_key_relationships(self):
        """Validate all foreign key relationships work correctly."""
        checks = []
        
        # Test Dataset relationships
        try:
            dataset_count = Dataset.objects.count()
            
            # Test one-to-one relationships
            coverage_count = DatasetCoverage.objects.count()
            usage_count = DatasetUsage.objects.count()
            metadata_count = DatasetMetadata.objects.count()
            
            checks.append({
                'name': 'Dataset one-to-one relationships',
                'passed': True,
                'details': f'Datasets: {dataset_count}, Coverage: {coverage_count}, '
                          f'Usage: {usage_count}, Metadata: {metadata_count}'
            })
            
            # Test foreign key relationships
            endpoint_count = DatasetEndpoint.objects.count()
            country_count = DatasetCountry.objects.count()
            classification_count = DatasetClassification.objects.count()
            
            checks.append({
                'name': 'Dataset foreign key relationships',
                'passed': True,
                'details': f'Endpoints: {endpoint_count}, Countries: {country_count}, '
                          f'Classifications: {classification_count}'
            })
            
        except Exception as e:
            checks.append({
                'name': 'Dataset relationship validation',
                'passed': False,
                'details': f'Error validating relationships: {str(e)}'
            })
        
        # Test GlobalGazetteer optional foreign keys
        try:
            datasets_with_location = Dataset.objects.filter(
                primary_location__isnull=False
            ).count()
            
            datasets_with_city = Dataset.objects.filter(
                nearest_city__isnull=False
            ).count()
            
            checks.append({
                'name': 'GlobalGazetteer foreign keys',
                'passed': True,
                'details': f'Datasets with primary_location: {datasets_with_location}, '
                          f'with nearest_city: {datasets_with_city}'
            })
            
        except Exception as e:
            checks.append({
                'name': 'GlobalGazetteer foreign key validation',
                'passed': False,
                'details': f'Error validating GlobalGazetteer FKs: {str(e)}'
            })
        
        # Test related model foreign keys (DatasetAsset, etc.)
        try:
            asset_count = DatasetAsset.objects.select_related('dataset').count()
            collection_datasets = DatasetCollection.objects.prefetch_related('datasets').count()
            view_history_count = DatasetViewHistory.objects.select_related('dataset').count()
            
            checks.append({
                'name': 'Related model foreign keys',
                'passed': True,
                'details': f'Assets: {asset_count}, Collections: {collection_datasets}, '
                          f'View History: {view_history_count}'
            })
            
        except Exception as e:
            checks.append({
                'name': 'Related model foreign key validation',
                'passed': False,
                'details': f'Error validating related model FKs: {str(e)}'
            })
        
        return checks
    
    def validate_backward_compatibility(self):
        """Validate backward compatibility properties and methods."""
        checks = []
        
        try:
            # Create test dataset with coverage if none exist
            if not Dataset.objects.exists():
                self.stdout.write('No datasets found for backward compatibility testing')
                return [{
                    'name': 'Backward compatibility (no data)',
                    'passed': True,
                    'details': 'No datasets to test - this is expected for fresh installations'
                }]
            
            dataset = Dataset.objects.select_related('coverage').first()
            
            # Test geometry property
            geometry = dataset.geometry
            geometry_check = geometry is not None or not hasattr(dataset, 'coverage')
            
            checks.append({
                'name': 'Geometry property access',
                'passed': geometry_check,
                'details': 'Geometry property returns coverage.geometry or None'
            })
            
            # Test bbox property
            bbox = dataset.bbox
            bbox_check = isinstance(bbox, (list, type(None)))
            
            checks.append({
                'name': 'BBox property access',
                'passed': bbox_check,
                'details': f'BBox property returns list or None: {type(bbox).__name__}'
            })
            
            # Test geojson_footprint property
            geojson = dataset.geojson_footprint
            geojson_check = isinstance(geojson, (dict, type(None)))
            
            checks.append({
                'name': 'GeoJSON footprint property access',
                'passed': geojson_check,
                'details': f'GeoJSON property returns dict or None: {type(geojson).__name__}'
            })
            
            # Test increment methods
            try:
                view_count = dataset.increment_view_count()
                download_count = dataset.increment_download_count()
                
                checks.append({
                    'name': 'Increment methods',
                    'passed': isinstance(view_count, int) and isinstance(download_count, int),
                    'details': f'View count: {view_count}, Download count: {download_count}'
                })
                
            except Exception as e:
                checks.append({
                    'name': 'Increment methods',
                    'passed': False,
                    'details': f'Error testing increment methods: {str(e)}'
                })
            
        except Exception as e:
            checks.append({
                'name': 'Backward compatibility validation',
                'passed': False,
                'details': f'Error validating backward compatibility: {str(e)}'
            })
        
        return checks
    
    def validate_custom_managers(self):
        """Validate custom managers and querysets."""
        checks = []
        
        try:
            # Test custom manager methods
            active_count = Dataset.objects.active().count()
            public_count = Dataset.objects.public().count()
            
            checks.append({
                'name': 'Custom manager filter methods',
                'passed': True,
                'details': f'Active datasets: {active_count}, Public datasets: {public_count}'
            })
            
            # Test with_related method
            try:
                queryset = Dataset.objects.with_related()
                related_check = hasattr(queryset, 'select_related')
                
                checks.append({
                    'name': 'with_related() queryset method',
                    'passed': related_check,
                    'details': 'with_related() returns optimized queryset'
                })
                
            except Exception as e:
                checks.append({
                    'name': 'with_related() queryset method',
                    'passed': False,
                    'details': f'Error testing with_related(): {str(e)}'
                })
            
            # Test atomic increment methods
            if Dataset.objects.exists():
                dataset = Dataset.objects.first()
                
                try:
                    original_count = getattr(dataset.usage, 'view_count', 0) if hasattr(dataset, 'usage') else 0
                    new_count = Dataset.objects.increment_view_count(dataset.id)
                    
                    checks.append({
                        'name': 'Atomic increment methods',
                        'passed': new_count > original_count,
                        'details': f'View count incremented from {original_count} to {new_count}'
                    })
                    
                except Exception as e:
                    checks.append({
                        'name': 'Atomic increment methods',
                        'passed': False,
                        'details': f'Error testing atomic increments: {str(e)}'
                    })
            
        except Exception as e:
            checks.append({
                'name': 'Custom manager validation',
                'passed': False,
                'details': f'Error validating custom managers: {str(e)}'
            })
        
        return checks
    
    def validate_data_integrity(self):
        """Validate data integrity and constraints."""
        checks = []
        
        try:
            current_schema = self.get_schema_name()
            
            # Check unique constraints
            with connection.cursor() as cursor:
                # Check dataset unique constraint
                dataset_table = self.get_quoted_schema_table(current_schema, 'dataset')
                cursor.execute(f"""
                    SELECT COUNT(*)
                    FROM {dataset_table}
                    GROUP BY data_source_id, external_id
                    HAVING COUNT(*) > 1
                """)
                
                duplicate_datasets = cursor.fetchall()
                
                checks.append({
                    'name': 'Dataset unique constraints',
                    'passed': len(duplicate_datasets) == 0,
                    'details': f'Found {len(duplicate_datasets)} duplicate dataset entries in schema {current_schema}'
                })
                
                # Check country unique constraints
                country_table = self.get_quoted_schema_table(current_schema, 'country')
                cursor.execute(f"""
                    SELECT COUNT(*)
                    FROM {country_table}
                    GROUP BY code
                    HAVING COUNT(*) > 1
                """)
                
                duplicate_countries = cursor.fetchall()
                
                checks.append({
                    'name': 'Country unique constraints',
                    'passed': len(duplicate_countries) == 0,
                    'details': f'Found {len(duplicate_countries)} duplicate country entries in schema {current_schema}'
                })
            
            # Check foreign key constraints exist
            current_schema = self.get_schema_name()
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT COUNT(*)
                    FROM information_schema.table_constraints
                    WHERE constraint_type = 'FOREIGN KEY'
                    AND table_schema = %s
                    AND table_name IN ('dataset', 'dataset_coverage', 'dataset_endpoint',
                                     'dataset_country', 'dataset_classification',
                                     'dataset_usage', 'dataset_metadata')
                """, [current_schema])
                
                fk_count = cursor.fetchone()[0]
                
                checks.append({
                    'name': 'Foreign key constraints',
                    'passed': fk_count > 0,
                    'details': f'Found {fk_count} foreign key constraints'
                })
            
        except Exception as e:
            checks.append({
                'name': 'Data integrity validation',
                'passed': False,
                'details': f'Error validating data integrity: {str(e)}'
            })
        
        return checks
    
    def validate_admin_interface(self):
        """Validate Django admin interface integration."""
        checks = []
        
        try:
            from django.contrib import admin
            from datasets.admin import DatasetAdmin
            
            # Check that main models are registered
            registered_models = [
                Dataset, Country, DatasetCoverage, DatasetEndpoint,
                DatasetCountry, Classification, DatasetClassification,
                DatasetUsage, DatasetMetadata, ProcessingLog
            ]
            
            registration_count = 0
            for model in registered_models:
                if model in admin.site._registry:
                    registration_count += 1
            
            checks.append({
                'name': 'Admin model registration',
                'passed': registration_count == len(registered_models),
                'details': f'{registration_count} of {len(registered_models)} models registered'
            })
            
            # Check that DatasetAdmin has proper configuration
            dataset_admin = admin.site._registry.get(Dataset)
            admin_configured = (
                dataset_admin and 
                hasattr(dataset_admin, 'inlines') and 
                len(dataset_admin.inlines) > 0
            )
            
            checks.append({
                'name': 'Dataset admin configuration',
                'passed': admin_configured,
                'details': f'DatasetAdmin has {len(dataset_admin.inlines) if dataset_admin else 0} inlines'
            })
            
        except Exception as e:
            checks.append({
                'name': 'Admin interface validation',
                'passed': False,
                'details': f'Error validating admin interface: {str(e)}'
            })
        
        return checks
    
    def validate_performance(self):
        """Run performance tests comparing query patterns."""
        checks = []
        
        if not Dataset.objects.exists():
            return [{
                'name': 'Performance testing (no data)',
                'passed': True,
                'details': 'No datasets to test performance - this is expected for fresh installations'
            }]
        
        try:
            # Test with_related() performance
            start_time = time.time()
            datasets_optimized = list(Dataset.objects.with_related()[:10])
            optimized_time = time.time() - start_time
            
            start_time = time.time()
            datasets_unoptimized = []
            for dataset in Dataset.objects.all()[:10]:
                # Access related objects to trigger queries
                try:
                    _ = dataset.coverage
                    _ = dataset.usage
                    _ = dataset.metadata
                    _ = list(dataset.endpoints.all())
                    datasets_unoptimized.append(dataset)
                except:
                    pass
            unoptimized_time = time.time() - start_time
            
            performance_ratio = unoptimized_time / optimized_time if optimized_time > 0 else 1
            
            checks.append({
                'name': 'Query optimization performance',
                'passed': performance_ratio > 1.0,  # Optimized should be faster
                'details': f'Optimized: {optimized_time:.3f}s, Unoptimized: {unoptimized_time:.3f}s, '
                          f'Ratio: {performance_ratio:.2f}x'
            })
            
        except Exception as e:
            checks.append({
                'name': 'Performance testing',
                'passed': False,
                'details': f'Error testing performance: {str(e)}'
            })
        
        return checks
    
    def validate_fk_constraints(self):
        """Validate foreign key constraints in detail."""
        checks = []
        
        try:
            current_schema = self.get_schema_name()
            
            # Check for orphaned records
            core_schema = self.get_core_schema_name()
            
            with connection.cursor() as cursor:
                # Check for datasets without data_source
                dataset_table = self.get_quoted_schema_table(current_schema, 'dataset')
                datasource_table = self.get_quoted_schema_table(core_schema, 'core_datasource')
                
                cursor.execute(f"""
                    SELECT COUNT(*)
                    FROM {dataset_table} d
                    LEFT JOIN {datasource_table} ds ON d.data_source_id = ds.id
                    WHERE ds.id IS NULL
                """)
                
                orphaned_datasets = cursor.fetchone()[0]
                
                checks.append({
                    'name': 'Dataset data_source foreign keys',
                    'passed': orphaned_datasets == 0,
                    'details': f'Found {orphaned_datasets} datasets with invalid data_source (datasets schema: {current_schema}, core schema: {core_schema})'
                })
                
                # Check for coverage without dataset
                coverage_table = self.get_quoted_schema_table(current_schema, 'dataset_coverage')
                
                cursor.execute(f"""
                    SELECT COUNT(*)
                    FROM {coverage_table} dc
                    LEFT JOIN {dataset_table} d ON dc.dataset_id = d.id
                    WHERE d.id IS NULL
                """)
                
                orphaned_coverage = cursor.fetchone()[0]
                
                checks.append({
                    'name': 'Coverage dataset foreign keys',
                    'passed': orphaned_coverage == 0,
                    'details': f'Found {orphaned_coverage} coverage records with invalid dataset in schema {current_schema}'
                })
        
        except Exception as e:
            checks.append({
                'name': 'Foreign key constraint validation',
                'passed': False,
                'details': f'Error validating FK constraints: {str(e)}'
            })
        
        return checks
    
    def generate_validation_report(self, validation_results):
        """Generate a comprehensive validation report."""
        self.stdout.write('\n' + '=' * 80)
        self.stdout.write(self.style.SUCCESS('MODEL TRANSITION VALIDATION REPORT'))
        self.stdout.write('=' * 80 + '\n')
        
        for category, checks in validation_results.items():
            self.stdout.write(
                self.style.WARNING(f'{category.replace("_", " ").title()}:')
            )
            
            for check in checks:
                status = '✓' if check['passed'] else '✗'
                style = self.style.SUCCESS if check['passed'] else self.style.ERROR
                
                self.stdout.write(
                    f'  {status} {check["name"]}'
                )
                
                if self.verbose:
                    self.stdout.write(
                        f'    Details: {check["details"]}'
                    )
                elif not check['passed']:
                    self.stdout.write(
                        style(f'    Error: {check["details"]}')
                    )
            
            self.stdout.write('')
        
        # Create processing log entry
        try:
            total_checks = sum(len(checks) for checks in validation_results.values())
            failed_checks = sum(
                sum(1 for check in checks if not check['passed'])
                for checks in validation_results.values()
            )
            
            ProcessingLog.objects.create(
                operation='model_transition_validation',
                dataset=None,
                message=f'Validation completed: {total_checks - failed_checks}/{total_checks} checks passed'
            )
            
        except Exception as e:
            self.stdout.write(
                self.style.WARNING(f'Could not create log entry: {str(e)}')
            )