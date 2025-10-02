"""
Django management command to set up the normalized database schema.

This command coordinates all the schema setup tasks in the correct order
with proper dependency management and error handling.

Usage:
    python manage.py create_normalized_schema [--force] [--skip-migration] [--skip-data]
"""

import os
import logging
import re
from pathlib import Path
from typing import List, Dict, Any

from django.core.management.base import BaseCommand, CommandError
from django.core.management import call_command
from django.db import connection, transaction
from django.conf import settings

# Configure logging
logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Set up the normalized database schema with reference data and optimizations'

    def __init__(self):
        super().__init__()
        self.sql_dir = Path(__file__).parent.parent.parent / 'sql'
        self.stats = {
            'countries_created': 0,
            'classifications_created': 0,
            'functions_created': 0,
            'indexes_created': 0,
            'views_created': 0,
            'constraints_added': 0
        }

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force FK creation even if there are unknown country codes'
        )
        parser.add_argument(
            '--skip-migration',
            action='store_true',
            help='Skip applying the Django migration (assume already applied)'
        )
        parser.add_argument(
            '--skip-data',
            action='store_true',
            help='Skip populating reference data (countries and classifications)'
        )
        parser.add_argument(
            '--skip-functions',
            action='store_true',
            help='Skip creating SQL functions and triggers'
        )
        parser.add_argument(
            '--skip-indexes',
            action='store_true',
            help='Skip creating performance indexes'
        )
        parser.add_argument(
            '--refresh-views',
            action='store_true',
            help='Refresh existing materialized views instead of creating new schema'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes'
        )

    def execute_sql_file(self, file_path, description=""):
        """
        Execute SQL file with proper handling of concurrent operations.
        
        Splits file content into individual statements and executes them separately,
        using autocommit mode for concurrent operations to avoid transaction conflicts.
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        # Split content into individual statements
        # Simple split by semicolon, skip empty/comment-only segments
        statements = []
        for stmt in re.split(r';\s*(?=\n|$)', sql_content):
            stmt = stmt.strip()
            if stmt and not stmt.startswith('--') and stmt != '':
                statements.append(stmt)
        
        concurrent_statements = 0
        regular_statements = 0
        failed_statements = []
        
        for i, statement in enumerate(statements):
            try:
                # Check if this is a concurrent operation
                is_concurrent = (
                    'CREATE INDEX CONCURRENTLY' in statement.upper() or
                    'REFRESH MATERIALIZED VIEW CONCURRENTLY' in statement.upper()
                )
                
                if is_concurrent:
                    # Use autocommit for concurrent operations
                    with connection.cursor() as cursor:
                        old_autocommit = connection.get_autocommit()
                        try:
                            connection.set_autocommit(True)
                            cursor.execute(statement)
                            concurrent_statements += 1
                            if self.verbosity >= 2:
                                self.stdout.write(f"  ✓ Executed concurrent statement {i+1}")
                        finally:
                            connection.set_autocommit(old_autocommit)
                else:
                    # Execute regular statements normally
                    with connection.cursor() as cursor:
                        cursor.execute(statement)
                        regular_statements += 1
                        if self.verbosity >= 2:
                            self.stdout.write(f"  ✓ Executed statement {i+1}")
                            
            except Exception as e:
                failed_statements.append((i+1, str(e)))
                if self.verbosity >= 1:
                    self.stdout.write(
                        self.style.WARNING(f"  ⚠ Statement {i+1} failed: {str(e)}")
                    )
                continue  # Continue with remaining statements
        
        # Log summary
        total_executed = concurrent_statements + regular_statements
        if description:
            self.stdout.write(f"  {description}: {total_executed} statements executed")
        
        if concurrent_statements > 0:
            self.stdout.write(f"    - {concurrent_statements} concurrent operations")
        if regular_statements > 0:
            self.stdout.write(f"    - {regular_statements} regular statements")
        if failed_statements:
            self.stdout.write(f"    - {len(failed_statements)} failed (continuing)")
        
        return total_executed, len(failed_statements)

    def handle(self, *args, **options):
        """Main command handler."""
        self.verbosity = options['verbosity']
        self.dry_run = options['dry_run']
        
        if self.dry_run:
            self.stdout.write(
                self.style.WARNING('DRY RUN MODE - No changes will be made')
            )

        # Handle refresh-views option separately
        if options['refresh_views']:
            return self.refresh_materialized_views()

        try:
            self.stdout.write('Starting normalized schema setup...')

            # Step 1: Apply Django migration
            if not options['skip_migration']:
                self.apply_migration()

            # Step 2: Execute SQL functions and triggers
            if not options['skip_functions']:
                self.create_sql_functions()

            # Step 3: Populate reference data
            if not options['skip_data']:
                self.populate_reference_data()

            # Step 4: Create performance indexes
            if not options['skip_indexes']:
                self.create_performance_indexes()

            # Step 5: Set up materialized views and constraints
            self.create_materialized_views()
            self.add_additional_constraints(options['force'])

            # Step 6: Optimize database statistics
            self.optimize_database_statistics()

            # Step 7: Validate schema integrity
            self.validate_schema_integrity()

            # Display summary
            self.display_summary()

            self.stdout.write(
                self.style.SUCCESS(
                    'Normalized schema setup completed successfully!'
                )
            )

        except Exception as e:
            logger.exception("Schema setup failed")
            self.stdout.write(
                self.style.ERROR(f'Schema setup failed: {str(e)}')
            )
            raise CommandError(f'Schema setup failed: {str(e)}')

    def apply_migration(self):
        """Apply the normalized schema Django migration."""
        self.stdout.write('Applying normalized schema migration...')
        
        if not self.dry_run:
            try:
                call_command('migrate', 'datasets', verbosity=0)
                self.stdout.write(
                    self.style.SUCCESS('✓ Migration applied successfully')
                )
            except Exception as e:
                raise CommandError(f'Migration failed: {str(e)}')
        else:
            self.stdout.write(
                self.style.WARNING('• Would apply all pending datasets migrations')
            )

    def create_sql_functions(self):
        """Create SQL functions and triggers from file."""
        self.stdout.write('Creating SQL functions and triggers...')
        
        functions_file = self.sql_dir / 'normalized_schema_functions.sql'
        if not functions_file.exists():
            raise CommandError(f'Functions file not found: {functions_file}')

        if not self.dry_run:
            try:
                executed_count, failed_count = self.execute_sql_file(functions_file, 'SQL functions and triggers')
                
                self.stats['functions_created'] = executed_count
                self.stdout.write(
                    self.style.SUCCESS(
                        f'✓ Executed {executed_count} SQL statements'
                    )
                )
                if failed_count > 0:
                    self.stdout.write(
                        self.style.WARNING(f'⚠ {failed_count} statements failed but continuing')
                    )
            except Exception as e:
                raise CommandError(f'Function creation failed: {str(e)}')
        else:
            self.stdout.write(
                self.style.WARNING('• Would create SQL functions from normalized_schema_functions.sql')
            )

    def populate_reference_data(self):
        """Populate country and classification reference tables."""
        self.stdout.write('Populating reference data...')
        
        # Populate countries
        self.populate_countries()
        
        # Populate classifications
        self.populate_classifications()

    def populate_countries(self):
        """Populate the country reference table."""
        self.stdout.write('  - Loading country data...')
        
        country_file = self.sql_dir / 'country_data.sql'
        if not country_file.exists():
            raise CommandError(f'Country data file not found: {country_file}')

        if not self.dry_run:
            try:
                with open(country_file, 'r', encoding='utf-8') as f:
                    sql_content = f.read()
                
                with connection.cursor() as cursor:
                    # Check if data already exists
                    cursor.execute("SELECT COUNT(*) FROM country")
                    existing_count = cursor.fetchone()[0]
                    
                    if existing_count == 0:
                        # Use the helper to safely execute the SQL file
                        executed, failed = self.execute_sql_file(
                            country_file, 
                            "Country data"
                        )
                        cursor.execute("SELECT COUNT(*) FROM country")
                        self.stats['countries_created'] = cursor.fetchone()[0]
                        
                        self.stdout.write(
                            self.style.SUCCESS(
                                f'✓ Created {self.stats["countries_created"]} country records'
                            )
                        )
                    else:
                        self.stdout.write(
                            self.style.WARNING(
                                f'⚠ Skipped country data (already exists: {existing_count} records)'
                            )
                        )
                        self.stats['countries_created'] = existing_count

            except Exception as e:
                raise CommandError(f'Country data population failed: {str(e)}')
        else:
            self.stdout.write(
                self.style.WARNING('• Would populate country reference data')
            )

    def populate_classifications(self):
        """Populate the classification reference table."""
        self.stdout.write('  - Loading classification data...')
        
        classification_file = self.sql_dir / 'classification_data.sql'
        if not classification_file.exists():
            raise CommandError(f'Classification data file not found: {classification_file}')

        if not self.dry_run:
            try:
                with open(classification_file, 'r', encoding='utf-8') as f:
                    sql_content = f.read()
                
                with connection.cursor() as cursor:
                    # Check if data already exists
                    cursor.execute("SELECT COUNT(*) FROM classification")
                    existing_count = cursor.fetchone()[0]
                    
                    if existing_count == 0:
                        cursor.execute(sql_content)
                        cursor.execute("SELECT COUNT(*) FROM classification")
                        self.stats['classifications_created'] = cursor.fetchone()[0]
                        
                        self.stdout.write(
                            self.style.SUCCESS(
                                f'✓ Created {self.stats["classifications_created"]} classification records'
                            )
                        )
                    else:
                        self.stdout.write(
                            self.style.WARNING(
                                f'⚠ Skipped classification data (already exists: {existing_count} records)'
                            )
                        )
                        self.stats['classifications_created'] = existing_count

            except Exception as e:
                raise CommandError(f'Classification data population failed: {str(e)}')
        else:
            self.stdout.write(
                self.style.WARNING('• Would populate classification reference data')
            )

    def create_performance_indexes(self):
        """Create additional performance indexes."""
        self.stdout.write('Creating performance indexes...')
        
        indexes_file = self.sql_dir / 'normalized_schema_indexes.sql'
        if not indexes_file.exists():
            raise CommandError(f'Indexes file not found: {indexes_file}')

        if not self.dry_run:
            try:
                executed, failed = self.execute_sql_file(
                    indexes_file, 
                    "Performance indexes"
                )
                
                self.stats['indexes_created'] = executed
                if failed == 0:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'✓ Created {self.stats["indexes_created"]} performance indexes'
                        )
                    )
                else:
                    self.stdout.write(
                        self.style.WARNING(
                            f'⚠ Created {executed} indexes, {failed} failed (continuing)'
                        )
                    )
            except Exception as e:
                # Index creation might partially fail, so warn but don't stop
                self.stdout.write(
                    self.style.WARNING(f'⚠ Index creation error: {str(e)}')
                )
        else:
            self.stdout.write(
                self.style.WARNING('• Would create performance indexes from normalized_schema_indexes.sql')
            )

    def create_materialized_views(self):
        """Create essential materialized views for initial schema setup.
        
        Note: Comprehensive materialized views (materialized_views.sql) are not
        created during initial migration to keep the setup lean. These can be
        added later via run_complete_migration.py when full analytics are needed.
        """
        self.stdout.write('Creating essential materialized views...')
        
        materialized_views_sql = """
        -- Materialized view for dataset-country spatial joins
        CREATE MATERIALIZED VIEW IF NOT EXISTS mv_dataset_country_coverage AS
        SELECT 
            d.id as dataset_id,
            c.code as country_id,
            c.name as country_name,
            c.continent,
            ST_Area(ST_Transform(ST_Intersection(dc.geometry, c.bbox), 6933)) / ST_Area(ST_Transform(c.bbox, 6933)) * 100 as coverage_percent
        FROM dataset d
        JOIN dataset_coverage dc ON d.id = dc.dataset_id
        JOIN country c ON c.bbox IS NOT NULL
        WHERE ST_Intersects(dc.geometry, c.bbox)
        AND (ST_Area(ST_Transform(ST_Intersection(dc.geometry, c.bbox), 6933)) / 
             ST_Area(ST_Transform(c.bbox, 6933))) >= 0.001; -- >= 0.1%

        CREATE UNIQUE INDEX IF NOT EXISTS mv_dataset_country_coverage_pkey 
        ON mv_dataset_country_coverage (dataset_id, country_id);

        CREATE INDEX IF NOT EXISTS mv_dataset_country_coverage_country 
        ON mv_dataset_country_coverage (country_id);

        CREATE INDEX IF NOT EXISTS mv_dataset_country_coverage_continent 
        ON mv_dataset_country_coverage (continent);

        -- Materialized view for dataset search with aggregated classifications
        CREATE MATERIALIZED VIEW IF NOT EXISTS mv_dataset_search AS
        SELECT 
            d.id,
            d.title,
            d.description,
            d.data_type,
            d.licensing,
            d.is_active,
            d.is_public,
            d.created_at,
            d.updated_at,
            d.search_vector,
            STRING_AGG(DISTINCT c.label, ', ') as classification_labels,
            STRING_AGG(DISTINCT dc2.country_name, ', ') as country_names,
            ARRAY_AGG(DISTINCT dc2.continent) as continents
        FROM dataset d
        LEFT JOIN dataset_classification dc ON d.id = dc.dataset_id
        LEFT JOIN classification c ON dc.classification_id = c.id
        LEFT JOIN mv_dataset_country_coverage dc2 ON d.id = dc2.dataset_id
        GROUP BY d.id, d.title, d.description, d.data_type, d.licensing, 
                 d.is_active, d.is_public, d.created_at, d.updated_at, d.search_vector;

        CREATE UNIQUE INDEX IF NOT EXISTS mv_dataset_search_pkey ON mv_dataset_search (id);
        CREATE INDEX IF NOT EXISTS mv_dataset_search_active_public 
        ON mv_dataset_search (is_active, is_public);
        """

        if not self.dry_run:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(materialized_views_sql)
                
                self.stats['views_created'] = 2
                self.stdout.write(
                    self.style.SUCCESS('✓ Created 2 materialized views')
                )
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠ Materialized view creation warning: {str(e)}')
                )
        else:
            self.stdout.write(
                self.style.WARNING('• Would create materialized views')
            )

    def refresh_materialized_views(self):
        """Refresh existing materialized views with current data."""
        self.stdout.write('Refreshing materialized views...')
        
        refresh_sql = """
        REFRESH MATERIALIZED VIEW CONCURRENTLY mv_dataset_country_coverage;
        REFRESH MATERIALIZED VIEW CONCURRENTLY mv_dataset_search;
        """
        
        if not self.dry_run:
            try:
                # Execute refresh statements with concurrent support
                total_executed, failed_count = self.execute_sql_file_content(
                    refresh_sql, "materialized view refresh"
                )
                
                if failed_count == 0:
                    self.stdout.write(
                        self.style.SUCCESS('✓ Refreshed 2 materialized views successfully')
                    )
                else:
                    self.stdout.write(
                        self.style.WARNING(f'⚠ {failed_count} views failed to refresh')
                    )
                    
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Failed to refresh materialized views: {str(e)}')
                )
                raise CommandError(f'View refresh failed: {str(e)}')
        else:
            self.stdout.write(
                self.style.WARNING('• Would refresh 2 materialized views concurrently')
            )

    def add_additional_constraints(self, force=False):
        """Add additional database constraints for data integrity."""
        self.stdout.write('Adding additional constraints...')
        
        if not self.dry_run:
            try:
                with connection.cursor() as cursor:
                    # Check if country.alpha2 column exists before proceeding
                    cursor.execute("""
                        SELECT 1 FROM information_schema.columns 
                        WHERE table_name='country' AND column_name='alpha2'
                    """)
                    alpha2_exists = cursor.fetchone() is not None
                    
                    if not alpha2_exists:
                        self.stdout.write(
                            self.style.WARNING(
                                '⚠ Country.alpha2 column does not exist yet. Skipping FK creation.'
                            )
                        )
                        # Add other constraints that don't depend on alpha2
                        self.add_other_constraints()
                        return
                    
                    # First, check for unknown country codes
                    validation_sql = """
                    SELECT COUNT(*) 
                    FROM datasets_globalgazetteer g
                    WHERE g.country_code IS NOT NULL 
                    AND NOT EXISTS (SELECT 1 FROM country c WHERE c.alpha2 = g.country_code);
                    """
                    
                    cursor.execute(validation_sql)
                    unknown_count = cursor.fetchone()[0]
                    
                    if unknown_count > 0:
                        self.stdout.write(
                            self.style.WARNING(
                                f'⚠ Found {unknown_count} gazetteer entries with unknown country codes'
                            )
                        )
                        if not force:
                            self.stdout.write(
                                self.style.WARNING(
                                    '⚠ Skipping FK creation due to unknown country codes. Use --force to proceed anyway.'
                                )
                            )
                            # Skip FK creation but still add other constraints
                            self.add_other_constraints()
                            return
                        else:
                            self.stdout.write(
                                self.style.WARNING(
                                    '⚠ Proceeding with FK creation despite unknown codes due to --force flag'
                                )
                            )
                    
                    # Proceed with FK creation
                    self.add_gazetteer_fk_constraint()
                    self.add_other_constraints()
                    
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠ Constraint validation warning: {str(e)}')
                )
        else:
            self.stdout.write(
                self.style.WARNING('• Would validate and add constraints')
            )

    def add_gazetteer_fk_constraint(self):
        """Add the GlobalGazetteer foreign key constraint."""
        fk_sql = """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.table_constraints 
                WHERE constraint_name = 'fk_gazetteer_country' 
                AND table_name = 'datasets_globalgazetteer'
            ) THEN
                ALTER TABLE datasets_globalgazetteer 
                ADD CONSTRAINT fk_gazetteer_country 
                FOREIGN KEY (country_code) REFERENCES country(alpha2) 
                ON DELETE RESTRICT ON UPDATE CASCADE;
            END IF;
        END $$;
        """
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(fk_sql)
            self.stdout.write(
                self.style.SUCCESS('✓ Added GlobalGazetteer foreign key constraint')
            )
            self.stats['constraints_added'] += 1
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'✗ Failed to add GlobalGazetteer FK: {str(e)}')
            )

    def add_other_constraints(self):
        """Add other non-FK constraints."""
        constraints_sql = """
        -- Add check constraint for valid coverage percentages
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.check_constraints 
                WHERE constraint_name = 'valid_coverage_percentage'
            ) THEN
                ALTER TABLE dataset_country 
                ADD CONSTRAINT valid_coverage_percentage 
                CHECK (coverage_percent >= 0 AND coverage_percent <= 100);
            END IF;
        END $$;
        """

        if not self.dry_run:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(constraints_sql)
                
                self.stats['constraints_added'] += 1
                self.stdout.write(
                    self.style.SUCCESS('✓ Added coverage percentage constraint')
                )
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠ Constraint addition warning: {str(e)}')
                )
        else:
            self.stdout.write(
                self.style.WARNING('• Would add additional constraints')
            )

    def optimize_database_statistics(self):
        """Update database statistics for query optimization."""
        self.stdout.write('Optimizing database statistics...')
        
        analyze_sql = """
        ANALYZE dataset;
        ANALYZE dataset_coverage;
        ANALYZE dataset_country;
        ANALYZE dataset_classification;
        ANALYZE dataset_endpoint;
        ANALYZE dataset_usage;
        ANALYZE dataset_metadata;
        ANALYZE country;
        ANALYZE classification;
        """

        if not self.dry_run:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(analyze_sql)
                
                self.stdout.write(
                    self.style.SUCCESS('✓ Updated database statistics')
                )
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠ Statistics update warning: {str(e)}')
                )
        else:
            self.stdout.write(
                self.style.WARNING('• Would update database statistics')
            )

    def validate_schema_integrity(self):
        """Validate the integrity of the created schema."""
        self.stdout.write('Validating schema integrity...')
        
        validation_queries = [
            ("Country table populated", "SELECT COUNT(*) FROM country WHERE code NOT IN ('XXT', 'XXX', 'UNK')"),
            ("Classification table populated", "SELECT COUNT(*) FROM classification WHERE is_active = true"),
            ("Functions created", "SELECT COUNT(*) FROM information_schema.routines WHERE routine_schema = 'public' AND routine_name LIKE '%dataset%'"),
            ("Triggers created", "SELECT COUNT(*) FROM information_schema.triggers WHERE trigger_schema = 'public'"),
            ("Indexes created", "SELECT COUNT(*) FROM pg_indexes WHERE tablename LIKE '%dataset%' OR tablename IN ('country', 'classification')"),
        ]

        if not self.dry_run:
            try:
                with connection.cursor() as cursor:
                    for description, query in validation_queries:
                        cursor.execute(query)
                        count = cursor.fetchone()[0]
                        status = '✓' if count > 0 else '✗'
                        self.stdout.write(f'  {status} {description}: {count}')
                        
                self.stdout.write(
                    self.style.SUCCESS('✓ Schema integrity validation completed')
                )
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠ Validation warning: {str(e)}')
                )
        else:
            self.stdout.write(
                self.style.WARNING('• Would validate schema integrity')
            )

    def display_summary(self):
        """Display a summary of what was created."""
        self.stdout.write('\n' + '='*50)
        self.stdout.write('NORMALIZED SCHEMA SETUP SUMMARY')
        self.stdout.write('='*50)
        
        summary_items = [
            ('Countries created', self.stats['countries_created']),
            ('Classifications created', self.stats['classifications_created']),
            ('SQL functions created', self.stats['functions_created']),
            ('Performance indexes created', self.stats['indexes_created']),
            ('Materialized views created', self.stats['views_created']),
            ('Additional constraints', self.stats['constraints_added']),
        ]
        
        for item, count in summary_items:
            self.stdout.write(f'{item:.<30} {count:>15}')
        
        self.stdout.write('='*50)
        
        # Database size information
        if not self.dry_run:
            try:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT 
                            pg_size_pretty(pg_total_relation_size('dataset')) as dataset_size,
                            pg_size_pretty(pg_total_relation_size('country')) as country_size,
                            pg_size_pretty(pg_total_relation_size('classification')) as classification_size
                    """)
                    sizes = cursor.fetchone()
                    
                    self.stdout.write('\nTable sizes:')
                    self.stdout.write(f'  Dataset table: {sizes[0]}')
                    self.stdout.write(f'  Country table: {sizes[1]}')
                    self.stdout.write(f'  Classification table: {sizes[2]}')
                    
            except Exception:
                pass  # Size information is optional

        self.stdout.write('\nNext steps:')
        self.stdout.write('1. Review the created schema structure')
        self.stdout.write('2. Test data migration from old to new schema')
        self.stdout.write('3. Update application code to use new models')
        self.stdout.write('4. Run performance tests with representative data')
        
        if not self.dry_run:
            self.stdout.write('\nMonitoring queries available in:')
            self.stdout.write('- SELECT * FROM monitor_migration_progress();')
            self.stdout.write('- SELECT * FROM classification_usage_stats;')
            self.stdout.write('- SELECT * FROM continent_country_stats;')
        
        self.stdout.write('='*50)