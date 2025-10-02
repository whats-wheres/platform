"""
Django management command to safely drop legacy database structures.

This command performs comprehensive cleanup of the legacy wide table structure
after successful migration to the normalized schema. It includes extensive
validation, backup procedures, and rollback capabilities to ensure safe
removal of the legacy datasets_dataset table and associated structures.

Usage:
    python manage.py cleanup_legacy_schema --dry-run
    python manage.py cleanup_legacy_schema --create-backup
    python manage.py cleanup_legacy_schema --force
"""

import os
import sys
import time
import psutil
import subprocess
from datetime import datetime
from typing import Dict, List, Optional, Any
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.conf import settings
from django.utils import timezone

from ...models.normalized_schema import (
    Dataset, DatasetCoverage, DatasetEndpoint, DatasetCountry,
    DatasetClassification, DatasetUsage, DatasetMetadata, Country, Classification
)
from ...datasets_models import LegacyDataset


class Command(BaseCommand):
    help = 'Safely drop legacy database structures after schema migration'
    
    def add_arguments(self, parser):
        # Execution mode options
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview cleanup operations without making changes',
        )
        
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force cleanup without interactive confirmation (use with caution)',
        )
        
        parser.add_argument(
            '--auto-confirm',
            action='store_true',
            help='Automatically confirm prompts when combined with --confirm-data-loss',
        )
        
        # Backup options
        parser.add_argument(
            '--create-backup',
            action='store_true',
            help='Create full backup of legacy table before cleanup',
        )
        
        parser.add_argument(
            '--backup-location',
            type=str,
            help='Directory for backup files (default: /tmp/gis_platform_backups)',
        )
        
        # Validation options
        parser.add_argument(
            '--skip-validation',
            action='store_true',
            help='Skip data integrity validation (not recommended)',
        )
        
        parser.add_argument(
            '--validation-sample-size',
            type=int,
            default=1000,
            help='Sample size for data validation checks (default: 1000)',
        )
        
        # Performance options
        parser.add_argument(
            '--batch-size',
            type=int,
            default=100,
            help='Batch size for validation operations (default: 100)',
        )
        
        parser.add_argument(
            '--max-time',
            type=int,
            help='Maximum execution time in minutes',
        )
        
        # Safety options
        parser.add_argument(
            '--confirm-data-loss',
            action='store_true',
            help='Confirm understanding that this operation will permanently delete legacy data',
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        start_time = time.time()
        
        self.stdout.write(
            self.style.SUCCESS('Starting legacy schema cleanup process...')
        )
        
        # Initialize cleanup state
        self.options = options
        self.backup_location = options.get('backup_location') or '/tmp/gis_platform_backups'
        self.dry_run = options['dry_run']
        self.legacy_table = self._detect_legacy_table_name()
        
        # Set up timeout deadline if specified
        self.deadline = None
        if options.get('max_time'):
            self.deadline = start_time + (options['max_time'] * 60)
            self.stdout.write(f'Timeout set to {options["max_time"]} minutes')
        
        self.stats = {
            'start_time': start_time,
            'tables_dropped': 0,
            'indexes_dropped': 0,
            'constraints_dropped': 0,
            'sequences_cleaned': 0,
            'disk_space_reclaimed': 0,
            'validation_errors': 0,
            'backup_created': False
        }
        
        try:
            # Phase 1: Pre-flight validation
            self.stdout.write('\n=== PHASE 1: PRE-FLIGHT VALIDATION ===')
            if not options['skip_validation']:
                self.run_preflight_validation()
            else:
                self.stdout.write(self.style.WARNING('Skipping validation as requested'))
            
            # Phase 2: Safety confirmations
            self.stdout.write('\n=== PHASE 2: SAFETY CONFIRMATIONS ===')
            if not self.confirm_cleanup_operations():
                self.stdout.write(self.style.ERROR('Cleanup cancelled by user'))
                return
            
            # Phase 3: Backup creation
            if options['create_backup'] or not options['force']:
                self.stdout.write('\n=== PHASE 3: BACKUP CREATION ===')
                self._check_timeout()
                self.create_legacy_backup()
            
            # Phase 4: Dependency analysis
            self.stdout.write('\n=== PHASE 4: DEPENDENCY ANALYSIS ===')
            self._check_timeout()
            dependencies = self.analyze_dependencies()
            legacy_model_references = self.scan_codebase_for_legacy_model()
            
            if (dependencies or legacy_model_references) and not options['force']:
                if dependencies:
                    self.stdout.write(self.style.ERROR('Database dependencies found - cleanup not safe'))
                    self.display_dependencies(dependencies)
                if legacy_model_references:
                    self.stdout.write(self.style.ERROR('Legacy model references found in codebase'))
                    self.stdout.write('The following files reference the LegacyDataset model:')
                    for ref in legacy_model_references:
                        self.stdout.write(f'  {ref["file_path"]}: {ref["term"]}')
                self.stdout.write('\nPlease resolve these dependencies before proceeding.')
                self.stdout.write('Use --force to ignore dependencies (may cause errors).')
                return
            
            # Phase 5: Legacy schema cleanup
            self.stdout.write('\n=== PHASE 5: LEGACY SCHEMA CLEANUP ===')
            self._check_timeout()
            if not self.dry_run:
                self.execute_cleanup()
            else:
                self.preview_cleanup()
            
            # Phase 6: Post-cleanup validation
            if not self.dry_run and not options['skip_validation']:
                self.stdout.write('\n=== PHASE 6: POST-CLEANUP VALIDATION ===')
                self.run_postcleanup_validation()
            
            # Phase 7: Final report
            self.stdout.write('\n=== PHASE 7: CLEANUP SUMMARY ===')
            self.generate_final_report()
            
        except KeyboardInterrupt:
            self.stdout.write(self.style.ERROR('\nCleanup interrupted by user'))
            raise CommandError('Cleanup was interrupted')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error during cleanup: {e}'))
            self.handle_cleanup_error(e)
            raise CommandError(f'Cleanup failed: {e}')
    
    def _detect_legacy_table_name(self) -> str:
        """Detect the actual legacy table name from the database schema."""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT table_name FROM information_schema.tables
                WHERE table_schema = current_schema()
                  AND table_name IN ('datasets_legacydataset','datasets_dataset')
                ORDER BY CASE table_name WHEN 'datasets_legacydataset' THEN 0 ELSE 1 END
                LIMIT 1
            """)
            row = cursor.fetchone()
            if not row:
                raise CommandError('Legacy table not found')
            detected_table = row[0]
            self.stdout.write(f'Detected legacy table: {detected_table}')
            return detected_table
    
    def _check_timeout(self) -> bool:
        """Check if operation has timed out."""
        if self.deadline and time.time() > self.deadline:
            remaining_time = (self.deadline - time.time()) / 60
            self.stdout.write(self.style.ERROR(f'Operation timed out (exceeded --max-time limit)'))
            self.stdout.write(f'Time limit exceeded by {abs(remaining_time):.1f} minutes')
            raise CommandError('Cleanup operation timed out')
        return False
    
    def run_preflight_validation(self):
        """Run comprehensive pre-flight validation checks."""
        self.stdout.write('Running pre-flight validation checks...')
        
        validation_results = {}
        
        # Check 1: Data migration completeness
        self.stdout.write('  Checking data migration completeness...')
        migration_check = self.validate_data_migration()
        validation_results['migration_completeness'] = migration_check
        
        if not migration_check['valid']:
            self.stdout.write(
                self.style.ERROR(f'  Migration validation failed: {migration_check["error"]}')
            )
            self.stats['validation_errors'] += 1
        else:
            self.stdout.write(self.style.SUCCESS('  Data migration validation passed'))
        
        # Check 2: Relationship integrity
        self.stdout.write('  Checking relationship integrity...')
        relationship_check = self.validate_relationships()
        validation_results['relationships'] = relationship_check
        
        if not relationship_check['valid']:
            self.stdout.write(
                self.style.ERROR(f'  Relationship validation failed: {relationship_check["error"]}')
            )
            self.stats['validation_errors'] += 1
        else:
            self.stdout.write(self.style.SUCCESS('  Relationship validation passed'))
        
        # Check 3: Orphaned records
        self.stdout.write('  Checking for orphaned records...')
        orphan_check = self.check_orphaned_records()
        validation_results['orphaned_records'] = orphan_check
        
        if orphan_check['orphaned_count'] > 0:
            self.stdout.write(
                self.style.WARNING(f'  Found {orphan_check["orphaned_count"]} orphaned records')
            )
        else:
            self.stdout.write(self.style.SUCCESS('  No orphaned records found'))
        
        # Check 4: Performance validation
        self.stdout.write('  Running performance validation...')
        performance_check = self.validate_performance()
        validation_results['performance'] = performance_check
        
        if performance_check['performance_degradation'] > 20:  # 20% threshold
            self.stdout.write(
                self.style.WARNING(f'  Performance degradation detected: {performance_check["performance_degradation"]:.1f}%')
            )
        else:
            self.stdout.write(self.style.SUCCESS('  Performance validation passed'))
        
        # Summary
        total_errors = sum(1 for check in validation_results.values() if not check.get('valid', True))
        if total_errors > 0:
            self.stdout.write(
                self.style.ERROR(f'\nValidation completed with {total_errors} errors')
            )
            if not self.options['force']:
                raise CommandError('Validation failed - use --force to proceed anyway')
        else:
            self.stdout.write(
                self.style.SUCCESS('\nAll validation checks passed')
            )
    
    def validate_data_migration(self) -> Dict[str, Any]:
        """Validate that all data has been successfully migrated."""
        try:
            # Count records in legacy table
            legacy_count = LegacyDataset.objects.count()
            
            # Count records in normalized tables
            normalized_count = Dataset.objects.count()
            
            # Validate counts match
            if legacy_count != normalized_count:
                return {
                    'valid': False,
                    'error': f'Record count mismatch: legacy={legacy_count}, normalized={normalized_count}',
                    'legacy_count': legacy_count,
                    'normalized_count': normalized_count
                }
            
            # Sample validation - compare subset of records
            sample_size = min(self.options['validation_sample_size'], legacy_count)
            sample_errors = []
            
            if sample_size > 0:
                legacy_sample = LegacyDataset.objects.order_by('id')[:sample_size]
                
                for legacy_record in legacy_sample:
                    try:
                        # Check if corresponding record exists in normalized schema
                        normalized_record = Dataset.objects.get(
                            data_source=legacy_record.data_source,
                            external_id=legacy_record.external_id,
                        )
                        
                        # Validate key fields match
                        if legacy_record.title != normalized_record.title:
                            sample_errors.append(f'Title mismatch for {legacy_record.data_source}:{legacy_record.external_id}')
                        
                        if legacy_record.data_type != normalized_record.data_type:
                            sample_errors.append(f'Data type mismatch for {legacy_record.data_source}:{legacy_record.external_id}')
                        
                    except Dataset.DoesNotExist:
                        sample_errors.append(f'Missing normalized record for {legacy_record.data_source}:{legacy_record.external_id}')
                    except Dataset.MultipleObjectsReturned:
                        # Multiple records found - could indicate data integrity issue
                        sample_errors.append(f'Multiple normalized records found for {legacy_record.data_source}:{legacy_record.external_id}')
                        # For resilience, get first record ordered by id
                        try:
                            normalized_record = Dataset.objects.filter(
                                data_source=legacy_record.data_source,
                                external_id=legacy_record.external_id,
                            ).order_by('id').first()
                            if normalized_record:
                                # Continue validation with first record
                                if legacy_record.title != normalized_record.title:
                                    sample_errors.append(f'Title mismatch (first record) for {legacy_record.data_source}:{legacy_record.external_id}')
                        except Exception as e:
                            sample_errors.append(f'Error handling multiple records for {legacy_record.data_source}:{legacy_record.external_id}: {e}')
            
            if sample_errors:
                return {
                    'valid': False,
                    'error': f'Sample validation failed: {len(sample_errors)} errors',
                    'sample_errors': sample_errors[:10],  # First 10 errors
                    'legacy_count': legacy_count,
                    'normalized_count': normalized_count
                }
            
            return {
                'valid': True,
                'legacy_count': legacy_count,
                'normalized_count': normalized_count,
                'sample_validated': sample_size
            }
            
        except Exception as e:
            return {
                'valid': False,
                'error': f'Validation query failed: {e}'
            }
    
    def validate_relationships(self) -> Dict[str, Any]:
        """Validate that all foreign key relationships are properly established."""
        try:
            relationship_checks = {}
            
            # Check Dataset -> DatasetCoverage relationships
            datasets_without_coverage = Dataset.objects.filter(coverage__isnull=True).count()
            relationship_checks['datasets_without_coverage'] = datasets_without_coverage
            
            # Check Dataset -> DatasetUsage relationships
            datasets_without_usage = Dataset.objects.filter(usage__isnull=True).count()
            relationship_checks['datasets_without_usage'] = datasets_without_usage
            
            # Check Dataset -> DatasetMetadata relationships
            datasets_without_metadata = Dataset.objects.filter(metadata__isnull=True).count()
            relationship_checks['datasets_without_metadata'] = datasets_without_metadata
            
            # Check orphaned coverage records
            orphaned_coverage = DatasetCoverage.objects.filter(dataset__isnull=True).count()
            relationship_checks['orphaned_coverage'] = orphaned_coverage
            
            # Check orphaned usage records
            orphaned_usage = DatasetUsage.objects.filter(dataset__isnull=True).count()
            relationship_checks['orphaned_usage'] = orphaned_usage
            
            # Determine if relationships are valid
            critical_issues = (
                orphaned_coverage > 0 or 
                orphaned_usage > 0 or
                datasets_without_coverage > Dataset.objects.count() * 0.1  # More than 10% missing
            )
            
            return {
                'valid': not critical_issues,
                'error': 'Critical relationship integrity issues found' if critical_issues else None,
                'details': relationship_checks
            }
            
        except Exception as e:
            return {
                'valid': False,
                'error': f'Relationship validation failed: {e}'
            }
    
    def check_orphaned_records(self) -> Dict[str, Any]:
        """Check for orphaned records that might indicate incomplete migration."""
        orphaned_counts = {}
        
        try:
            # Check for classification links without datasets
            orphaned_counts['classification_links'] = DatasetClassification.objects.filter(
                dataset__isnull=True
            ).count()
            
            # Check for country links without datasets
            orphaned_counts['country_links'] = DatasetCountry.objects.filter(
                dataset__isnull=True
            ).count()
            
            # Check for endpoints without datasets
            orphaned_counts['endpoints'] = DatasetEndpoint.objects.filter(
                dataset__isnull=True
            ).count()
            
            total_orphaned = sum(orphaned_counts.values())
            
            return {
                'orphaned_count': total_orphaned,
                'details': orphaned_counts
            }
            
        except Exception as e:
            return {
                'orphaned_count': -1,
                'error': f'Orphan check failed: {e}'
            }
    
    def validate_performance(self) -> Dict[str, Any]:
        """Run performance validation to ensure normalized schema performs well."""
        try:
            performance_metrics = {}
            
            # Test query: Get datasets with coverage and usage
            start_time = time.time()
            test_query = Dataset.objects.select_related(
                'coverage', 'usage', 'metadata'
            ).prefetch_related(
                'endpoints', 'classification_links', 'country_links'
            )[:100]
            
            # Force evaluation
            list(test_query)
            query_time = (time.time() - start_time) * 1000  # Convert to ms
            
            performance_metrics['complex_query_time_ms'] = query_time
            
            # Test spatial query performance
            start_time = time.time()
            from django.contrib.gis.geos import Point
            test_point = Point(-0.1276, 51.5074, srid=4326)  # London
            
            spatial_query = Dataset.objects.filter(
                coverage__geometry__dwithin=(test_point, 0.1)
            )[:50]
            list(spatial_query)
            spatial_time = (time.time() - start_time) * 1000
            
            performance_metrics['spatial_query_time_ms'] = spatial_time
            
            # Simple baseline - assume degradation if queries are very slow
            performance_degradation = 0
            if query_time > 500:  # More than 500ms for 100 records is concerning
                performance_degradation = min(100, query_time / 5)  # Cap at 100%
            
            return {
                'valid': performance_degradation < 50,  # 50% threshold
                'performance_degradation': performance_degradation,
                'metrics': performance_metrics
            }
            
        except Exception as e:
            return {
                'valid': False,
                'error': f'Performance validation failed: {e}',
                'performance_degradation': 0
            }
    
    def confirm_cleanup_operations(self) -> bool:
        """Get user confirmation for cleanup operations."""
        if self.options['force']:
            self.stdout.write(self.style.WARNING('Force mode enabled - skipping confirmations'))
            return True
        
        if self.dry_run:
            self.stdout.write('Running in dry-run mode - no confirmations needed')
            return True
        
        # Display what will be deleted
        self.stdout.write('\n' + '='*60)
        self.stdout.write(self.style.WARNING('WARNING: The following operations will be performed:'))
        self.stdout.write('='*60)
        self.stdout.write(f'1. DROP TABLE {self.legacy_table} CASCADE')
        self.stdout.write('2. Remove associated indexes and constraints')
        self.stdout.write('3. Clean up unused sequences')
        self.stdout.write('4. Remove orphaned database objects')
        self.stdout.write('='*60)
        
        # Risk warning
        if not self.options['confirm_data_loss']:
            self.stdout.write(self.style.ERROR('\nRISK WARNING:'))
            self.stdout.write('This operation will permanently delete the legacy table.')
            self.stdout.write('Ensure you have verified the data migration is complete.')
            self.stdout.write('Ensure you have created backups of critical data.')
            self.stdout.write('\nUse --confirm-data-loss flag to acknowledge this risk.')
            return False
        
        # Auto-confirm if flag is set
        if self.options['auto_confirm']:
            self.stdout.write('\nAuto-confirmation enabled - proceeding with cleanup')
            return True
        
        # Final confirmation
        if not sys.stdin.isatty():
            self.stdout.write('\nNon-interactive environment detected - skipping confirmation prompt')
            self.stdout.write('Use --auto-confirm or --force in non-interactive environments')
            return False
            
        confirmation = input('\nType "DELETE LEGACY SCHEMA" to confirm cleanup: ')
        if confirmation != 'DELETE LEGACY SCHEMA':
            self.stdout.write('Confirmation failed - cleanup cancelled')
            return False
        
        return True
    
    def create_legacy_backup(self):
        """Create comprehensive backup of legacy table before deletion."""
        if self.dry_run:
            self.stdout.write('DRY RUN: Would create backup of legacy table')
            return
        
        try:
            # Ensure backup directory exists
            os.makedirs(self.backup_location, exist_ok=True)
            
            # Generate backup filename with timestamp
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = f'legacy_datasets_table_backup_{timestamp}.sql'
            backup_path = os.path.join(self.backup_location, backup_filename)
            
            # Get database connection info
            db_config = settings.DATABASES['default']
            
            # Get current schema and create qualified table name
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_schema()")
                current_schema = cursor.fetchone()[0]
            
            # Quote table name for robustness
            quoted_table = f'"{current_schema}"."{self.legacy_table}"'
            
            # Create pg_dump command
            dump_command = [
                'pg_dump',
                '-h', db_config['HOST'],
                '-p', str(db_config['PORT']),
                '-U', db_config['USER'],
                '-d', db_config['NAME'],
                '-t', quoted_table,
                '--verbose',
                '-f', backup_path
            ]
            
            # Set environment variable for password
            env = os.environ.copy()
            env['PGPASSWORD'] = db_config['PASSWORD']
            
            self.stdout.write(f'Creating backup: {backup_path}')
            
            # Execute backup
            result = subprocess.run(
                dump_command,
                env=env,
                capture_output=True,
                text=True,
                timeout=3600  # 1 hour timeout
            )
            
            if result.returncode != 0:
                raise Exception(f'pg_dump failed: {result.stderr}')
            
            # Verify backup file was created and has content
            if os.path.exists(backup_path) and os.path.getsize(backup_path) > 0:
                backup_size_mb = os.path.getsize(backup_path) / (1024 * 1024)
                self.stdout.write(
                    self.style.SUCCESS(f'Backup created successfully: {backup_size_mb:.1f} MB')
                )
                self.stats['backup_created'] = True
            else:
                raise Exception('Backup file is empty or not created')
                
        except subprocess.TimeoutExpired:
            raise Exception('Backup operation timed out')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Backup creation failed: {e}'))
            if not self.options['force']:
                raise CommandError('Cannot proceed without backup')
    
    def restore_legacy_backup(self, backup_path: str):
        """Restore legacy table from backup file."""
        if not os.path.exists(backup_path):
            raise Exception(f'Backup file not found: {backup_path}')
        
        try:
            # Get database connection info
            db_config = settings.DATABASES['default']
            
            # Create psql restore command
            restore_command = [
                'psql',
                '-h', db_config['HOST'],
                '-p', str(db_config['PORT']),
                '-U', db_config['USER'],
                '-d', db_config['NAME'],
                '-f', backup_path
            ]
            
            # Set environment variable for password
            env = os.environ.copy()
            env['PGPASSWORD'] = db_config['PASSWORD']
            
            self.stdout.write(f'Restoring backup from: {backup_path}')
            
            # Execute restore
            result = subprocess.run(
                restore_command,
                env=env,
                capture_output=True,
                text=True,
                timeout=3600  # 1 hour timeout
            )
            
            if result.returncode != 0:
                raise Exception(f'psql restore failed: {result.stderr}')
            
            self.stdout.write(self.style.SUCCESS('Backup restored successfully'))
            
        except subprocess.TimeoutExpired:
            raise Exception('Restore operation timed out')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Backup restore failed: {e}'))
            raise
    
    def analyze_dependencies(self) -> List[Dict[str, Any]]:
        """Analyze database dependencies on the legacy table."""
        dependencies = []
        
        try:
            with connection.cursor() as cursor:
                # Check for views that reference the legacy table
                cursor.execute("""
                    SELECT schemaname, viewname, definition 
                    FROM pg_views 
                    WHERE definition ILIKE %s
                """, [f'%{self.legacy_table}%'])
                
                for schema, view_name, definition in cursor.fetchall():
                    dependencies.append({
                        'type': 'view',
                        'name': f'{schema}.{view_name}',
                        'dependency': f'References {self.legacy_table} table'
                    })
                
                # Check for functions that reference the legacy table
                cursor.execute("""
                    SELECT n.nspname, p.proname, pg_get_functiondef(p.oid) AS definition
                    FROM pg_proc p
                    JOIN pg_namespace n ON n.oid = p.pronamespace
                    WHERE pg_get_functiondef(p.oid) ILIKE %s
                """, [f'%{self.legacy_table}%'])
                
                for schema, func_name, definition in cursor.fetchall():
                    dependencies.append({
                        'type': 'function',
                        'name': f'{schema}.{func_name}',
                        'dependency': f'References {self.legacy_table} table in definition'
                    })
                
                # Check for foreign keys pointing to the legacy table
                cursor.execute("""
                    SELECT conname, conrelid::regclass, confrelid::regclass
                    FROM pg_constraint 
                    WHERE confrelid = %s::regclass
                    AND contype = 'f'
                """, [self.legacy_table])
                
                for constraint_name, referencing_table, referenced_table in cursor.fetchall():
                    dependencies.append({
                        'type': 'foreign_key',
                        'name': constraint_name,
                        'dependency': f'{referencing_table} references {referenced_table}'
                    })
                
                # Check for materialized views that reference the legacy table
                cursor.execute("""
                    SELECT schemaname, matviewname, definition
                    FROM pg_matviews 
                    WHERE definition ILIKE %s
                """, [f'%{self.legacy_table}%'])
                
                for schema, matview_name, definition in cursor.fetchall():
                    dependencies.append({
                        'type': 'materialized_view',
                        'name': f'{schema}.{matview_name}',
                        'dependency': f'References {self.legacy_table} table in definition'
                    })
                
                # Check for rules that reference the legacy table
                cursor.execute("""
                    SELECT schemaname, rulename, definition
                    FROM pg_rules 
                    WHERE definition ILIKE %s
                """, [f'%{self.legacy_table}%'])
                
                for schema, rule_name, definition in cursor.fetchall():
                    dependencies.append({
                        'type': 'rule',
                        'name': f'{schema}.{rule_name}',
                        'dependency': f'References {self.legacy_table} table in definition'
                    })
                
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'Dependency analysis failed: {e}'))
        
        return dependencies
    
    def scan_codebase_for_legacy_model(self) -> List[Dict[str, Any]]:
        """Scan codebase for references to LegacyDataset model."""
        self.stdout.write('Scanning codebase for legacy model references...')
        
        references = []
        
        try:
            from pathlib import Path
            
            # Get the project root directory
            project_root = Path(settings.BASE_DIR)
            
            # Files to scan for references
            scan_patterns = ['*.py']
            exclude_patterns = ['.git', '__pycache__', '.pytest_cache', 'node_modules', 'venv', 'env']
            
            search_terms = [
                'LegacyDataset',
                'datasets_models.LegacyDataset',
                'from ...datasets_models import LegacyDataset',
                self.legacy_table,  # Table name
                'datasets_legacydataset',  # Alternative table name
            ]
            
            for pattern in scan_patterns:
                for file_path in project_root.rglob(pattern):
                    # Skip excluded directories
                    if any(exclude in str(file_path) for exclude in exclude_patterns):
                        continue
                    
                    # Skip the current command file itself
                    if 'cleanup_legacy_schema.py' in str(file_path):
                        continue
                    
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            lines = content.split('\n')
                        
                        # Check for legacy model references
                        for term in search_terms:
                            if term in content:
                                # Find the specific lines containing the reference
                                matching_lines = []
                                for line_num, line in enumerate(lines, 1):
                                    if term in line:
                                        matching_lines.append({
                                            'line_number': line_num,
                                            'line_content': line.strip()
                                        })
                                
                                if matching_lines:
                                    references.append({
                                        'file_path': str(file_path),
                                        'term': term,
                                        'matches': matching_lines
                                    })
                                break  # Only record each file once
                    
                    except Exception:
                        # Skip files that can't be read
                        continue
        
        except Exception as e:
            self.stdout.write(f'Warning: Legacy model scan failed: {e}')
        
        if references:
            self.stdout.write(f'  Found legacy model references in {len(references)} files')
            for ref in references[:10]:  # Show first 10 references
                self.stdout.write(f'    {ref["file_path"]}: {ref["term"]} ({len(ref["matches"])} occurrences)')
        else:
            self.stdout.write('  No legacy model references found')
        
        return references
    
    def display_dependencies(self, dependencies: List[Dict[str, Any]]):
        """Display found dependencies to the user."""
        self.stdout.write('\n' + self.style.ERROR('DEPENDENCIES FOUND:'))
        self.stdout.write('The following database objects depend on the legacy table:')
        self.stdout.write('-' * 60)
        
        for dep in dependencies:
            self.stdout.write(f"  {dep['type'].upper()}: {dep['name']}")
            self.stdout.write(f"    {dep['dependency']}")
        
        self.stdout.write('-' * 60)
        self.stdout.write('Please resolve these dependencies before proceeding.')
        self.stdout.write('Use --force to ignore dependencies (may cause errors).')
    
    def execute_cleanup(self):
        """Execute the actual cleanup operations."""
        self.stdout.write('Executing legacy schema cleanup...')
        
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    # Step 1: Drop foreign key constraints first
                    self.stdout.write('  Dropping foreign key constraints...')
                    cursor.execute("""
                        SELECT conname, conrelid::regclass
                        FROM pg_constraint 
                        WHERE confrelid = %s::regclass
                        AND contype = 'f'
                    """, [self.legacy_table])
                    
                    for constraint_name, referencing_table in cursor.fetchall():
                        cursor.execute(f'ALTER TABLE {referencing_table} DROP CONSTRAINT IF EXISTS {constraint_name} CASCADE')
                        self.stats['constraints_dropped'] += 1
                    
                    # Step 2: Drop indexes
                    self.stdout.write('  Dropping indexes...')
                    cursor.execute("""
                        SELECT indexname 
                        FROM pg_indexes 
                        WHERE tablename = %s
                    """, [self.legacy_table])
                    
                    for (index_name,) in cursor.fetchall():
                        cursor.execute(f'DROP INDEX IF EXISTS {index_name} CASCADE')
                        self.stats['indexes_dropped'] += 1
                    
                    # Step 3: Drop triggers
                    self.stdout.write('  Dropping triggers...')
                    cursor.execute("""
                        SELECT trigger_name 
                        FROM information_schema.triggers 
                        WHERE event_object_table = %s
                    """, [self.legacy_table])
                    
                    for (trigger_name,) in cursor.fetchall():
                        cursor.execute(f'DROP TRIGGER IF EXISTS {trigger_name} ON {self.legacy_table} CASCADE')
                    
                    # Step 4: Get table size before deletion
                    cursor.execute("""
                        SELECT pg_total_relation_size(%s)
                    """, [self.legacy_table])
                    result = cursor.fetchone()
                    table_size = result[0] if result else 0
                    self.stats['disk_space_reclaimed'] = table_size
                    
                    # Step 5: Drop the legacy table
                    self.stdout.write(f'  Dropping legacy table {self.legacy_table}...')
                    cursor.execute(f'DROP TABLE IF EXISTS {self.legacy_table} CASCADE')
                    self.stats['tables_dropped'] += 1
                    
                    # Step 6: Clean up sequences
                    self.stdout.write('  Cleaning up unused sequences...')
                    cursor.execute("""
                        SELECT c.relname
                        FROM pg_class c
                        JOIN pg_depend d ON d.objid = c.oid
                        JOIN pg_class t ON d.refobjid = t.oid
                        WHERE c.relkind = 'S' AND t.relname = %s
                    """, [self.legacy_table])
                    
                    for (sequence_name,) in cursor.fetchall():
                        cursor.execute(f'DROP SEQUENCE IF EXISTS {sequence_name} CASCADE')
                        self.stats['sequences_cleaned'] += 1
            
            self.stdout.write(self.style.SUCCESS('Legacy schema cleanup completed successfully'))
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Cleanup failed: {e}'))
            raise
    
    def preview_cleanup(self):
        """Preview cleanup operations without making changes."""
        self.stdout.write('PREVIEW: The following cleanup operations would be performed:')
        
        try:
            with connection.cursor() as cursor:
                # Preview constraints to drop
                cursor.execute("""
                    SELECT conname, conrelid::regclass
                    FROM pg_constraint 
                    WHERE confrelid = %s::regclass
                    AND contype = 'f'
                """, [self.legacy_table])
                constraints = [(row[0], row[1]) for row in cursor.fetchall()]
                
                # Preview indexes to drop
                cursor.execute("""
                    SELECT indexname 
                    FROM pg_indexes 
                    WHERE tablename = %s
                """, [self.legacy_table])
                indexes = [row[0] for row in cursor.fetchall()]
                
                # Preview triggers to drop
                cursor.execute("""
                    SELECT trigger_name 
                    FROM information_schema.triggers 
                    WHERE event_object_table = %s
                """, [self.legacy_table])
                triggers = [row[0] for row in cursor.fetchall()]
                
                # Preview sequences to drop
                cursor.execute("""
                    SELECT c.relname
                    FROM pg_class c
                    JOIN pg_depend d ON d.objid = c.oid
                    JOIN pg_class t ON d.refobjid = t.oid
                    WHERE c.relkind = 'S' AND t.relname = %s
                """, [self.legacy_table])
                sequences = [row[0] for row in cursor.fetchall()]
                
                # Get table size
                cursor.execute("SELECT pg_total_relation_size(%s)", [self.legacy_table])
                result = cursor.fetchone()
                table_size = result[0] if result else 0
                table_size_mb = table_size / (1024 * 1024)
        
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Preview failed: {e}'))
            return
        
        # Display preview
        self.stdout.write(f'\n  Table to drop: {self.legacy_table} ({table_size_mb:.1f} MB)')
        self.stdout.write(f'  Constraints to drop: {len(constraints)}')
        for constraint_name, referencing_table in constraints:
            self.stdout.write(f'    - {constraint_name} on {referencing_table}')
        
        self.stdout.write(f'  Indexes to drop: {len(indexes)}')
        for index in indexes:
            self.stdout.write(f'    - {index}')
        
        self.stdout.write(f'  Triggers to drop: {len(triggers)}')
        for trigger in triggers:
            self.stdout.write(f'    - {trigger}')
        
        self.stdout.write(f'  Sequences to drop: {len(sequences)}')
        for sequence in sequences:
            self.stdout.write(f'    - {sequence}')
        
        self.stdout.write(f'\n  Estimated disk space to reclaim: {table_size_mb:.1f} MB')
    
    def run_postcleanup_validation(self):
        """Run validation after cleanup to ensure everything is working."""
        self.stdout.write('Running post-cleanup validation...')
        
        try:
            # Test that normalized schema still works
            dataset_count = Dataset.objects.count()
            self.stdout.write(f'  Normalized schema accessible: {dataset_count} datasets')
            
            # Test relationships still work
            datasets_with_coverage = Dataset.objects.filter(coverage__isnull=False).count()
            self.stdout.write(f'  Coverage relationships: {datasets_with_coverage} datasets')
            
            # Test that legacy table is gone
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT COUNT(*) FROM information_schema.tables 
                    WHERE table_name = %s
                """, [self.legacy_table])
                legacy_exists = cursor.fetchone()[0] > 0
            
            if legacy_exists:
                self.stdout.write(self.style.ERROR('  Legacy table still exists'))
            else:
                self.stdout.write(self.style.SUCCESS('  Legacy table successfully removed'))
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Post-cleanup validation failed: {e}'))
            raise
    
    def generate_final_report(self):
        """Generate comprehensive final report."""
        total_time = time.time() - self.stats['start_time']
        
        self.stdout.write('\n' + '='*80)
        self.stdout.write(self.style.SUCCESS('LEGACY SCHEMA CLEANUP REPORT'))
        self.stdout.write('='*80)
        
        if self.dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No actual changes were made'))
        
        self.stdout.write(f'Total execution time: {total_time:.1f} seconds')
        self.stdout.write(f'Tables dropped: {self.stats["tables_dropped"]}')
        self.stdout.write(f'Indexes dropped: {self.stats["indexes_dropped"]}')
        self.stdout.write(f'Constraints dropped: {self.stats["constraints_dropped"]}')
        self.stdout.write(f'Sequences cleaned: {self.stats["sequences_cleaned"]}')
        
        if self.stats['disk_space_reclaimed'] > 0:
            space_mb = self.stats['disk_space_reclaimed'] / (1024 * 1024)
            self.stdout.write(f'Disk space reclaimed: {space_mb:.1f} MB')
        
        if self.stats['backup_created']:
            self.stdout.write(f'Backup created in: {self.backup_location}')
        
        if self.stats['validation_errors'] > 0:
            self.stdout.write(f'Validation errors encountered: {self.stats["validation_errors"]}')
        
        self.stdout.write('\n' + self.style.SUCCESS('Legacy schema cleanup completed!'))
        
        if not self.dry_run:
            self.stdout.write('\nNext steps:')
            self.stdout.write('1. Run optimize_database_performance command')
            self.stdout.write('2. Set up monitoring with monitoring views')
            self.stdout.write('3. Update application documentation')
    
    def handle_cleanup_error(self, error):
        """Handle cleanup errors with recovery suggestions."""
        self.stdout.write(self.style.ERROR('\n=== ERROR RECOVERY GUIDANCE ==='))
        
        if 'backup' in str(error).lower():
            self.stdout.write('Backup-related error detected:')
            self.stdout.write('- Check disk space in backup location')
            self.stdout.write('- Verify pg_dump is installed and accessible')
            self.stdout.write('- Check database connection parameters')
        
        elif 'dependency' in str(error).lower() or 'constraint' in str(error).lower():
            self.stdout.write('Dependency-related error detected:')
            self.stdout.write('- Run dependency analysis to identify blocking objects')
            self.stdout.write('- Consider using --force flag if dependencies are acceptable')
            self.stdout.write('- Manually resolve dependencies before retrying')
        
        else:
            self.stdout.write('General cleanup error:')
            self.stdout.write('- Check database connectivity')
            self.stdout.write('- Verify sufficient privileges')
            self.stdout.write('- Review error details above')
        
        if self.stats['backup_created']:
            self.stdout.write(f'\nBackup available for recovery: {self.backup_location}')
        else:
            self.stdout.write('\nNo backup was created - data recovery may be limited')