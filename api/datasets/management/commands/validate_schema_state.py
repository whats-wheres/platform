"""
Django management command to validate that the database schema matches the expected normalized schema state.
Usage: python manage.py validate_schema_state
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.apps import apps
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Validate that the database schema matches the expected normalized schema state'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--fix',
            action='store_true',
            help='Attempt to fix simple schema issues if found',
        )
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Enable verbose output for debugging',
        )
    
    def handle(self, *args, **options):
        self.verbose = options.get('verbose', False)
        fix_issues = options.get('fix', False)
        
        self.stdout.write(self.style.SUCCESS('Starting database schema validation...'))
        
        errors = []
        warnings = []
        
        # 1. Check table existence
        table_errors, table_warnings = self._check_table_existence()
        errors.extend(table_errors)
        warnings.extend(table_warnings)
        
        # 2. Validate Country table structure
        country_errors, country_warnings = self._validate_country_table()
        errors.extend(country_errors)
        warnings.extend(country_warnings)
        
        # 3. Check foreign key relationships
        fk_errors, fk_warnings = self._check_foreign_keys()
        errors.extend(fk_errors)
        warnings.extend(fk_warnings)
        
        # 4. Migration status check
        migration_errors, migration_warnings = self._check_migration_status()
        errors.extend(migration_errors)
        warnings.extend(migration_warnings)
        
        # 5. Data consistency check
        data_errors, data_warnings = self._check_data_consistency()
        errors.extend(data_errors)
        warnings.extend(data_warnings)
        
        # Report results
        self._report_results(errors, warnings, fix_issues)
    
    def _check_table_existence(self):
        """Check that all normalized schema tables exist."""
        errors = []
        warnings = []
        
        expected_tables = [
            'dataset', 'country', 'dataset_coverage', 'dataset_endpoint', 
            'dataset_country', 'dataset_classification', 'classification', 
            'dataset_usage', 'dataset_metadata', 'processing_log'
        ]
        
        with connection.cursor() as cursor:
            # Get existing tables
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            """)
            existing_tables = {row[0] for row in cursor.fetchall()}
        
        for table in expected_tables:
            if table not in existing_tables:
                errors.append(f"Missing table: {table}")
            elif self.verbose:
                self.stdout.write(f"✓ Table exists: {table}")
        
        return errors, warnings
    
    def _validate_country_table(self):
        """Validate Country table structure specifically."""
        errors = []
        warnings = []
        
        with connection.cursor() as cursor:
            # Check if country table exists
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' AND table_name = 'country'
            """)
            
            if not cursor.fetchone():
                errors.append("Country table does not exist")
                return errors, warnings
            
            # Check for required fields
            cursor.execute("""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns 
                WHERE table_schema = 'public' AND table_name = 'country'
                ORDER BY ordinal_position
            """)
            
            columns = {row[0]: {'type': row[1], 'nullable': row[2]} for row in cursor.fetchall()}
            
            # Check for id field (UUID primary key)
            if 'id' not in columns:
                errors.append("Country table missing 'id' field")
            elif columns['id']['type'] != 'uuid':
                errors.append(f"Country.id field should be UUID, found: {columns['id']['type']}")
            elif self.verbose:
                self.stdout.write("✓ Country table has UUID id field")
            
            # Check for alpha_3 field
            if 'alpha_3' not in columns:
                errors.append("Country table missing 'alpha_3' field")
            elif columns['alpha_3']['type'] not in ['character varying', 'varchar']:
                warnings.append(f"Country.alpha_3 field type: {columns['alpha_3']['type']}")
            elif self.verbose:
                self.stdout.write("✓ Country table has alpha_3 field")
            
            # Check for other required fields from normalized schema
            required_fields = ['name', 'alpha_2']  # alpha_2 is optional but should be present after migration 0015
            for field in required_fields:
                if field not in columns:
                    warnings.append(f"Country table missing '{field}' field")
                elif self.verbose:
                    self.stdout.write(f"✓ Country table has {field} field")
            
            # Check for geometry field (should be present after migration 0016)
            if 'geometry' not in columns:
                warnings.append("Country table missing 'geometry' field (MultiPolygon)")
            else:
                # Verify geometry field type via geometry_columns table
                cursor.execute("""
                    SELECT f_geometry_column, type 
                    FROM geometry_columns 
                    WHERE f_table_name = 'country' AND f_geometry_column = 'geometry'
                """)
                geom_info = cursor.fetchone()
                if not geom_info:
                    warnings.append("Country.geometry not registered in geometry_columns")
                elif geom_info[1].upper() not in ['MULTIPOLYGON', 'GEOMETRY']:
                    warnings.append(f"Country.geometry type '{geom_info[1]}' should be MULTIPOLYGON")
                elif self.verbose:
                    self.stdout.write(f"✓ Country table has geometry field ({geom_info[1]})")
            
            # Check for created_at field (should be present after migration 0016)  
            if 'created_at' not in columns:
                warnings.append("Country table missing 'created_at' field")
            elif self.verbose:
                self.stdout.write("✓ Country table has created_at field")
        
        return errors, warnings
    
    def _check_foreign_keys(self):
        """Check foreign key relationships."""
        errors = []
        warnings = []
        
        # Define all expected foreign key relationships
        expected_fks = [
            ('dataset_country', 'country_id', 'country', 'id'),
            ('dataset_endpoint', 'dataset_id', 'dataset', 'id'),
            ('dataset_coverage', 'dataset_id', 'dataset', 'id'),
            ('dataset_classification', 'dataset_id', 'dataset', 'id'),
            ('dataset_classification', 'classification_id', 'classification', 'id'),
            ('dataset_usage', 'dataset_id', 'dataset', 'id'),
            ('dataset_metadata', 'dataset_id', 'dataset', 'id'),
        ]
        
        with connection.cursor() as cursor:
            for table, column, ref_table, ref_column in expected_fks:
                cursor.execute("""
                    SELECT 
                        tc.table_name, 
                        kcu.column_name, 
                        ccu.table_name AS foreign_table_name,
                        ccu.column_name AS foreign_column_name 
                    FROM 
                        information_schema.table_constraints AS tc 
                        JOIN information_schema.key_column_usage AS kcu
                            ON tc.constraint_name = kcu.constraint_name
                            AND tc.table_schema = kcu.table_schema
                        JOIN information_schema.constraint_column_usage AS ccu
                            ON ccu.constraint_name = tc.constraint_name
                            AND ccu.table_schema = tc.table_schema
                    WHERE tc.constraint_type = 'FOREIGN KEY' 
                        AND tc.table_name = %s
                        AND kcu.column_name = %s
                """, [table, column])
                
                fk_info = cursor.fetchall()
                if not fk_info:
                    errors.append(f"Missing foreign key: {table}.{column} -> {ref_table}.{ref_column}")
                else:
                    found_correct = False
                    for fk in fk_info:
                        if fk[2] == ref_table and fk[3] == ref_column:
                            found_correct = True
                            if self.verbose:
                                self.stdout.write(f"✓ Foreign key correct: {table}.{column} -> {ref_table}.{ref_column}")
                            break
                    
                    if not found_correct:
                        # Show what was found instead
                        actual_refs = [f"{fk[2]}.{fk[3]}" for fk in fk_info]
                        errors.append(f"Incorrect foreign key: {table}.{column} -> {', '.join(actual_refs)} (expected: {ref_table}.{ref_column})")
        
        return errors, warnings
    
    def _check_migration_status(self):
        """Check migration status."""
        errors = []
        warnings = []
        
        try:
            from django.db.migrations.executor import MigrationExecutor
            from django.db import connections
            
            executor = MigrationExecutor(connections['default'])
            plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
            
            if plan:
                errors.append(f"Unapplied migrations found: {len(plan)} migrations pending")
                if self.verbose:
                    for migration, backwards in plan:
                        self.stdout.write(f"  - {migration}")
            else:
                if self.verbose:
                    self.stdout.write("✓ All migrations applied")
            
            # Check for specific normalized schema migrations
            applied_migrations = executor.loader.applied_migrations
            required_migrations = [
                ('datasets', '0010_create_normalized_schema'),
                ('datasets', '0011_populate_normalized_schema'),
                ('datasets', '0012_migrate_legacy_data'),
                ('datasets', '0013_add_search_improvements'),
                ('datasets', '0014_finalize_normalized_schema'),
            ]
            
            for app, migration in required_migrations:
                if (app, migration) not in applied_migrations:
                    errors.append(f"Required migration not applied: {app}.{migration}")
                elif self.verbose:
                    self.stdout.write(f"✓ Migration applied: {app}.{migration}")
        
        except Exception as e:
            warnings.append(f"Could not check migration status: {e}")
        
        return errors, warnings
    
    def _check_data_consistency(self):
        """Check data consistency."""
        errors = []
        warnings = []
        
        try:
            with connection.cursor() as cursor:
                # Check if Country table has data
                cursor.execute("SELECT COUNT(*) FROM country")
                country_count = cursor.fetchone()[0]
                
                if country_count == 0:
                    warnings.append("Country table is empty - no reference data available")
                elif self.verbose:
                    self.stdout.write(f"✓ Country table has {country_count} records")
                
                # Check for orphaned records
                cursor.execute("""
                    SELECT COUNT(*) FROM dataset_country dc
                    LEFT JOIN country c ON dc.country_id = c.id
                    WHERE c.id IS NULL
                """)
                
                orphaned_count = cursor.fetchone()[0]
                if orphaned_count > 0:
                    errors.append(f"Found {orphaned_count} orphaned dataset_country records")
                elif self.verbose:
                    self.stdout.write("✓ No orphaned dataset_country records")
        
        except Exception as e:
            warnings.append(f"Could not check data consistency: {e}")
        
        return errors, warnings
    
    def _report_results(self, errors, warnings, fix_issues):
        """Report validation results."""
        
        if warnings:
            self.stdout.write(self.style.WARNING('\nWarnings:'))
            for warning in warnings:
                self.stdout.write(self.style.WARNING(f"  ⚠ {warning}"))
        
        if errors:
            self.stdout.write(self.style.ERROR('\nErrors:'))
            for error in errors:
                self.stdout.write(self.style.ERROR(f"  ✗ {error}"))
            
            self.stdout.write(self.style.ERROR(f'\nSchema validation failed with {len(errors)} errors and {len(warnings)} warnings.'))
            
            if fix_issues:
                self.stdout.write(self.style.WARNING('\nAttempting to fix issues...'))
                # Note: Fix implementation would go here
                self.stdout.write(self.style.WARNING('Fix functionality not yet implemented.'))
            else:
                self.stdout.write(self.style.ERROR('\nTo attempt fixes, run with --fix flag.'))
                self.stdout.write(self.style.ERROR('Recommended actions:'))
                self.stdout.write(self.style.ERROR('  1. Run: python manage.py migrate'))
                self.stdout.write(self.style.ERROR('  2. Check migration files in datasets/migrations/'))
                self.stdout.write(self.style.ERROR('  3. Ensure database schema matches normalized_schema.py'))
            
            raise CommandError('Schema validation failed')
        
        else:
            success_msg = '✓ Schema validation passed!'
            if warnings:
                success_msg += f' ({len(warnings)} warnings)'
            self.stdout.write(self.style.SUCCESS(success_msg))