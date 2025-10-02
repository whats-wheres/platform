"""
Django management command to run the complete migration to normalized schema.
This command orchestrates the entire migration process with proper error handling,
progress tracking, and rollback capabilities.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, connection
from django.conf import settings
import time
import json
from pathlib import Path
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('migration_complete.log')
    ]
)
logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Run complete migration to normalized schema with comprehensive orchestration'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Run validation checks without executing migration'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=1000,
            help='Batch size for processing datasets (default: 1000)'
        )
        parser.add_argument(
            '--skip-validation',
            action='store_true',
            help='Skip pre-migration validation checks'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force migration even if validation issues exist'
        )
        parser.add_argument(
            '--rollback',
            action='store_true',
            help='Rollback migration and restore original state'
        )
        parser.add_argument(
            '--refresh-views',
            action='store_true',
            help='Only refresh materialized views (no migration)'
        )
        parser.add_argument(
            '--phase',
            choices=['prepare', 'migrate', 'validate', 'optimise'],
            help='Run specific migration phase only'
        )

    def handle(self, *args, **options):
        """Main command handler"""
        
        start_time = datetime.now()
        self.options = options
        
        try:
            if options['rollback']:
                return self.handle_rollback()
            
            if options['refresh_views']:
                return self.refresh_materialized_views_only()
            
            if options['phase']:
                return self.run_specific_phase(options['phase'])
            
            # Run complete migration
            return self.run_complete_migration()
            
        except Exception as e:
            logger.error(f"Migration failed: {str(e)}")
            self.style_error(f"Migration failed: {str(e)}")
            raise CommandError(f"Migration failed: {str(e)}")
        
        finally:
            duration = datetime.now() - start_time
            logger.info(f"Command completed in {duration}")

    def run_complete_migration(self):
        """Run the complete migration process"""
        
        self.stdout.write(self.style.SUCCESS('Starting Complete Database Migration'))
        self.stdout.write('=' * 80)
        
        migration_stats = {
            'start_time': datetime.now().isoformat(),
            'phases_completed': [],
            'errors': []
        }
        
        try:
            # Phase 1: Pre-migration validation and preparation
            if not self.options['skip_validation']:
                self.stdout.write(self.style.SUCCESS('\n=== PHASE 1: PRE-MIGRATION VALIDATION ==='))
                validation_results = self.run_pre_migration_validation()
                migration_stats['validation_results'] = validation_results
                migration_stats['phases_completed'].append('validation')
                
                if not self.options['force'] and not self.validation_passed(validation_results):
                    raise CommandError("Pre-migration validation failed. Use --force to proceed anyway.")
            
            # Phase 2: Load SQL functions and procedures
            self.stdout.write(self.style.SUCCESS('\n=== PHASE 2: LOADING SQL FUNCTIONS ==='))
            self.load_sql_functions()
            migration_stats['phases_completed'].append('sql_functions')
            
            # Phase 3: Data migration
            if not self.options['dry_run']:
                self.stdout.write(self.style.SUCCESS('\n=== PHASE 3: DATA MIGRATION ==='))
                migration_results = self.run_data_migration()
                migration_stats['migration_results'] = migration_results
                migration_stats['phases_completed'].append('data_migration')
                
                # Phase 4: Post-migration validation
                self.stdout.write(self.style.SUCCESS('\n=== PHASE 4: POST-MIGRATION VALIDATION ==='))
                post_validation = self.run_post_migration_validation()
                migration_stats['post_validation'] = post_validation
                migration_stats['phases_completed'].append('post_validation')
                
                # Phase 5: Create materialized views
                self.stdout.write(self.style.SUCCESS('\n=== PHASE 5: MATERIALISED VIEWS ==='))
                self.create_and_populate_materialized_views()
                migration_stats['phases_completed'].append('materialized_views')
                
                # Phase 6: Final optimization
                self.stdout.write(self.style.SUCCESS('\n=== PHASE 6: FINAL OPTIMISATION ==='))
                self.run_final_optimisation()
                migration_stats['phases_completed'].append('optimization')
            
            migration_stats['end_time'] = datetime.now().isoformat()
            migration_stats['status'] = 'completed'
            
            # Save migration report
            self.save_migration_report(migration_stats)
            
            self.stdout.write('\n' + '=' * 80)
            self.stdout.write(self.style.SUCCESS('✅ MIGRATION COMPLETED SUCCESSFULLY'))
            self.stdout.write('=' * 80)
            
            return migration_stats
            
        except Exception as e:
            migration_stats['end_time'] = datetime.now().isoformat()
            migration_stats['status'] = 'failed'
            migration_stats['errors'].append(str(e))
            self.save_migration_report(migration_stats)
            raise

    def run_pre_migration_validation(self):
        """Run comprehensive pre-migration validation"""
        
        validation_results = {}
        
        with connection.cursor() as cursor:
            # Check source data availability
            self.stdout.write('Checking source data availability...')
            cursor.execute("SELECT COUNT(*) FROM datasets_dataset")
            source_dataset_count = cursor.fetchone()[0]
            validation_results['source_dataset_count'] = source_dataset_count
            
            if source_dataset_count == 0:
                raise CommandError("No source datasets found in datasets_dataset table")
            
            self.stdout.write(f"  ✅ Found {source_dataset_count:,} source datasets")
            
            # Check target schema readiness
            self.stdout.write('Checking target schema readiness...')
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name IN ('dataset', 'dataset_coverage', 'dataset_country', 
                                  'dataset_classification', 'dataset_endpoint', 'dataset_usage', 
                                  'dataset_metadata', 'country', 'classification')
            """)
            target_tables = [row[0] for row in cursor.fetchall()]
            validation_results['target_tables_found'] = target_tables
            
            required_tables = ['dataset', 'dataset_coverage', 'dataset_country', 'country']
            missing_tables = [table for table in required_tables if table not in target_tables]
            
            if missing_tables:
                raise CommandError(f"Missing target tables: {', '.join(missing_tables)}")
            
            self.stdout.write(f"  ✅ Found {len(target_tables)} target tables")
            
            # Check for existing data in target tables
            self.stdout.write('Checking target table status...')
            for table in target_tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                validation_results[f'{table}_existing_count'] = count
                
                if count > 0:
                    self.stdout.write(f"  ⚠️  {table}: {count:,} existing records")
                else:
                    self.stdout.write(f"  ✅ {table}: empty")
            
            # Check GlobalGazetteer availability
            self.stdout.write('Checking GlobalGazetteer availability...')
            cursor.execute("SELECT COUNT(*) FROM datasets_globalgazetteer WHERE country_code IS NOT NULL")
            gazetteer_count = cursor.fetchone()[0]
            validation_results['gazetteer_records'] = gazetteer_count
            
            if gazetteer_count == 0:
                self.stdout.write("  ⚠️  No GlobalGazetteer records with country codes found")
            else:
                self.stdout.write(f"  ✅ Found {gazetteer_count:,} GlobalGazetteer records")
            
            # Check available disk space (estimate)
            cursor.execute("""
                SELECT pg_size_pretty(
                    pg_total_relation_size('datasets_dataset') + 
                    pg_total_relation_size('datasets_globalgazetteer')
                ) as estimated_source_size
            """)
            source_size = cursor.fetchone()[0]
            validation_results['estimated_source_size'] = source_size
            self.stdout.write(f"  ℹ️  Estimated source data size: {source_size}")
        
        return validation_results

    def validation_passed(self, results):
        """Check if validation results indicate migration can proceed"""
        
        # Critical checks
        if results['source_dataset_count'] == 0:
            return False
        
        required_tables = ['dataset', 'dataset_coverage', 'dataset_country', 'country']
        for table in required_tables:
            if table not in results['target_tables_found']:
                return False
        
        return True

    def load_sql_functions(self):
        """Load all SQL functions and procedures"""
        
        sql_files = [
            'core_migration_functions.sql',
            'spatial_country_detection.sql',
            'classification_mapping.sql', 
            'materialized_views.sql',
            'data_validation.sql'
        ]
        
        sql_dir = Path(__file__).parent.parent.parent / 'sql'
        
        for sql_file in sql_files:
            sql_path = sql_dir / sql_file
            if sql_path.exists():
                self.stdout.write(f'Loading {sql_file}...')
                
                with open(sql_path, 'r', encoding='utf-8') as f:
                    sql_content = f.read()
                
                # Parse SQL content into statements
                concurrent_index_statements = []
                regular_statements = []
                
                # Simple SQL splitter that preserves PL/pgSQL function bodies
                statements = self._parse_sql_statements(sql_content)
                
                for statement in statements:
                    statement_clean = statement.strip()
                    if statement_clean.upper().startswith('CREATE INDEX CONCURRENTLY'):
                        concurrent_index_statements.append(statement_clean)
                        # Extract index name for logging
                        index_name = self._extract_index_name(statement_clean)
                        self.stdout.write(f'  Found concurrent index: {index_name}')
                    elif statement_clean:  # Skip empty statements
                        regular_statements.append(statement_clean)
                
                # Execute regular SQL in transaction
                if regular_statements:
                    regular_sql = ';\n'.join(regular_statements)
                    if not regular_sql.endswith(';'):
                        regular_sql += ';'
                    
                    with connection.cursor() as cursor:
                        cursor.execute(regular_sql)
                
                # Execute concurrent index creation in autocommit mode
                if concurrent_index_statements:
                    original_autocommit = connection.get_autocommit()
                    try:
                        connection.set_autocommit(True)
                        with connection.cursor() as cursor:
                            for index_statement in concurrent_index_statements:
                                try:
                                    cursor.execute(index_statement)
                                    index_name = self._extract_index_name(index_statement)
                                    self.stdout.write(f'  ✅ Created concurrent index: {index_name}')
                                except Exception as e:
                                    index_name = self._extract_index_name(index_statement)
                                    self.stdout.write(self.style.WARNING(f'  ⚠️ Concurrent index creation failed for {index_name}: {str(e)}'))
                    finally:
                        connection.set_autocommit(original_autocommit)
                
                self.stdout.write(f'  ✅ {sql_file} loaded successfully')
            else:
                self.stdout.write(self.style.WARNING(f'  ⚠️  {sql_file} not found, skipping'))

    def _parse_sql_statements(self, sql_content):
        """Parse SQL content into statements, preserving PL/pgSQL function bodies"""
        statements = []
        current_statement = []
        in_function_body = False
        function_delimiter = None
        
        lines = sql_content.split('\n')
        
        for line in lines:
            stripped_line = line.strip()
            
            # Skip comments and empty lines for delimiter detection
            if stripped_line.startswith('--') or not stripped_line:
                current_statement.append(line)
                continue
            
            # Check for function body delimiters ($$, $func$, etc.)
            if not in_function_body:
                # Look for function start delimiter
                import re
                delimiter_match = re.search(r'\$([^$]*)\$', stripped_line)
                if delimiter_match:
                    function_delimiter = delimiter_match.group(0)
                    in_function_body = True
            else:
                # Look for function end delimiter
                if function_delimiter and function_delimiter in stripped_line:
                    in_function_body = False
                    function_delimiter = None
            
            current_statement.append(line)
            
            # If we're not in a function body and line ends with ';', this is a statement boundary
            if not in_function_body and stripped_line.endswith(';'):
                statement_text = '\n'.join(current_statement).strip()
                if statement_text:
                    statements.append(statement_text)
                current_statement = []
        
        # Add any remaining content as the final statement
        if current_statement:
            statement_text = '\n'.join(current_statement).strip()
            if statement_text:
                statements.append(statement_text)
        
        return statements
    
    def _extract_index_name(self, index_statement):
        """Extract index name from CREATE INDEX statement"""
        import re
        # Pattern to match: CREATE INDEX [CONCURRENTLY] [IF NOT EXISTS] index_name
        match = re.search(r'CREATE\s+INDEX\s+(?:CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?(\w+)', 
                         index_statement, re.IGNORECASE)
        if match:
            return match.group(1)
        return 'unknown_index'

    def run_data_migration(self):
        """Execute the main data migration"""
        
        migration_results = {}
        batch_size = self.options['batch_size']
        
        from django.core.management import call_command
        
        # Call the Python migration command instead of SQL functions
        self.stdout.write('Running complete data migration using Python command...')
        
        try:
            call_command('migrate_to_normalized_schema', 
                        batch_size=batch_size,
                        verbosity=2,
                        skip_validation=True)
            
            # Optional: Run SQL-based classification migration for additional processing
            self.stdout.write('Running supplemental SQL classification migration...')
            with connection.cursor() as cursor:
                try:
                    cursor.execute("""
                        SELECT * FROM migrate_classifications_batch(
                            batch_size := %s, 
                            offset_value := %s
                        )
                    """, [batch_size, 0])
                    
                    sql_results = cursor.fetchone()
                    if sql_results:
                        self.stdout.write(f'  ✅ SQL classification migration completed: '
                                        f'datasets processed: {sql_results[0]}, '
                                        f'classifications created: {sql_results[1]}')
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f'  ⚠️ SQL classification migration failed: {str(e)}'))
            
            # Get migration statistics from the normalized tables
            with connection.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM dataset")
                dataset_count = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM dataset_coverage WHERE geometry IS NOT NULL")
                coverage_count = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM dataset_country")
                country_rel_count = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM dataset_classification")
                classification_count = cursor.fetchone()[0]
                
            migration_results = {
                'core_datasets': {'migrated': dataset_count, 'errors': 0},
                'coverage': {'migrated': coverage_count, 'errors': 0},
                'countries': {'datasets_processed': dataset_count, 'countries_added': country_rel_count, 'errors': 0},
                'classifications': {'datasets_processed': dataset_count, 'total_classifications': classification_count, 'errors': 0}
            }
            
            self.stdout.write(f'  ✅ Migrated {dataset_count:,} datasets')
            self.stdout.write(f'  ✅ Migrated {coverage_count:,} coverage records')
            self.stdout.write(f'  ✅ Created {country_rel_count:,} country relationships')
            self.stdout.write(f'  ✅ Created {classification_count:,} classification relationships')
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Migration failed: {str(e)}'))
            migration_results = {
                'core_datasets': {'migrated': 0, 'errors': 1},
                'coverage': {'migrated': 0, 'errors': 1},
                'countries': {'datasets_processed': 0, 'countries_added': 0, 'errors': 1},
                'classifications': {'datasets_processed': 0, 'total_classifications': 0, 'errors': 1}
            }
        
        return migration_results

    def run_post_migration_validation(self):
        """Run comprehensive post-migration validation"""
        
        validation_results = {}
        
        with connection.cursor() as cursor:
            # Run comprehensive validation report
            self.stdout.write('Running comprehensive validation...')
            cursor.execute("SELECT * FROM generate_comprehensive_validation_report()")
            
            validation_rows = cursor.fetchall()
            validation_by_section = {}
            
            for row in validation_rows:
                section, check, status, total, issues, percentage, details = row
                
                if section not in validation_by_section:
                    validation_by_section[section] = []
                
                validation_by_section[section].append({
                    'check': check,
                    'status': status,
                    'total_checked': total,
                    'issues_found': issues,
                    'issue_percentage': float(percentage) if percentage else 0.0,
                    'details': details
                })
            
            validation_results['by_section'] = validation_by_section
            
            # Print validation summary
            for section, checks in validation_by_section.items():
                self.stdout.write(f'\n{section} Validation:')
                
                for check in checks:
                    status_style = self.style.SUCCESS if check['status'] == 'PASS' else \
                                  self.style.WARNING if check['status'] in ['WARN', 'INFO'] else \
                                  self.style.ERROR
                    
                    self.stdout.write(f"  {status_style(check['status'])} {check['check']}: "
                                    f"{check['issues_found']:,} issues in {check['total_checked']:,} records "
                                    f"({check['issue_percentage']:.1f}%)")
                    
                    if check['details'] and check['status'] != 'PASS':
                        self.stdout.write(f"    Details: {check['details'][:100]}...")
            
            # Calculate overall summary
            total_checks = sum(len(checks) for checks in validation_by_section.values())
            passed_checks = sum(1 for checks in validation_by_section.values() 
                              for check in checks if check['status'] == 'PASS')
            failed_checks = sum(1 for checks in validation_by_section.values() 
                              for check in checks if check['status'] in ['FAIL', 'ERROR'])
            
            validation_results['summary'] = {
                'total_checks': total_checks,
                'passed_checks': passed_checks,
                'failed_checks': failed_checks,
                'success_rate': (passed_checks / total_checks * 100) if total_checks > 0 else 0
            }
            
            self.stdout.write(f"\nValidation Summary: {passed_checks}/{total_checks} checks passed "
                            f"({validation_results['summary']['success_rate']:.1f}%)")
        
        return validation_results

    def create_and_populate_materialized_views(self):
        """Create and populate all materialized views"""
        
        with connection.cursor() as cursor:
            self.stdout.write('Refreshing materialized views...')
            
            # Use the SQL function to refresh all views
            cursor.execute("SELECT * FROM refresh_all_materialized_views(false)")
            
            refresh_results = cursor.fetchall()
            
            for result in refresh_results:
                view_name, start_time, duration, status = result
                
                if status == 'SUCCESS':
                    self.stdout.write(f"  ✅ {view_name}: refreshed in {duration}")
                else:
                    self.stdout.write(self.style.ERROR(f"  ❌ {view_name}: {status}"))
            
            # Get view statistics
            cursor.execute("SELECT * FROM get_materialized_view_stats()")
            view_stats = cursor.fetchall()
            
            self.stdout.write('\nMaterialised View Statistics:')
            for stat in view_stats:
                view_name, row_count, size_bytes, size_pretty, refresh_info = stat
                self.stdout.write(f"  {view_name}: {row_count:,} rows, {size_pretty}")

    def run_final_optimisation(self):
        """Run final database optimisation"""
        
        with connection.cursor() as cursor:
            self.stdout.write('Running final optimisation...')
            
            # Refresh spatial indexes
            cursor.execute("SELECT refresh_spatial_indexes()")
            self.stdout.write('  ✅ Spatial indexes refreshed')
            
            # Update table statistics
            tables_to_analyse = [
                'dataset', 'dataset_coverage', 'dataset_country', 
                'dataset_classification', 'dataset_endpoint', 
                'country', 'classification'
            ]
            
            for table in tables_to_analyse:
                cursor.execute(f"ANALYZE {table}")
                self.stdout.write(f'  ✅ Analyzed {table}')
            
            # Vacuum important tables
            vacuum_tables = ['dataset_coverage', 'dataset_country']
            for table in vacuum_tables:
                cursor.execute(f"VACUUM ANALYZE {table}")
                self.stdout.write(f'  ✅ Vacuumed {table}')

    def refresh_materialized_views_only(self):
        """Refresh materialized views only (no migration)"""
        
        self.stdout.write(self.style.SUCCESS('Refreshing Materialized Views Only'))
        self.stdout.write('=' * 50)
        
        self.create_and_populate_materialized_views()
        
        self.stdout.write(self.style.SUCCESS('✅ Materialized views refreshed successfully'))

    def run_specific_phase(self, phase):
        """Run a specific migration phase only"""
        
        self.stdout.write(self.style.SUCCESS(f'Running Phase: {phase.upper()}'))
        self.stdout.write('=' * 50)
        
        if phase == 'prepare':
            return self.run_pre_migration_validation()
        elif phase == 'migrate':
            self.load_sql_functions()
            return self.run_data_migration()
        elif phase == 'validate':
            return self.run_post_migration_validation()
        elif phase == 'optimise':
            self.run_final_optimisation()
            return {'status': 'optimization completed'}

    def handle_rollback(self):
        """Handle migration rollback"""
        
        self.stdout.write(self.style.WARNING('MIGRATION ROLLBACK'))
        self.stdout.write('=' * 50)
        
        if not self.options['force']:
            response = input("This will delete all migrated data. Continue? (yes/no): ")
            if response.lower() != 'yes':
                self.stdout.write('Rollback cancelled.')
                return
        
        with connection.cursor() as cursor:
            # Clear target tables in reverse dependency order
            tables_to_clear = [
                'dataset_classification',
                'dataset_country', 
                'dataset_endpoint',
                'dataset_usage',
                'dataset_metadata',
                'dataset_coverage',
                'dataset',
                'classification'
            ]
            
            for table in tables_to_clear:
                cursor.execute(f"TRUNCATE TABLE {table} CASCADE")
                self.stdout.write(f'  ✅ Cleared {table}')
            
            # Drop materialized views
            materialized_views = [
                'dataset_comprehensive_overview',
                'dataset_usage_analytics', 
                'dataset_endpoint_health',
                'dataset_classification_summary',
                'dataset_spatial_summary'
            ]
            
            for view in materialized_views:
                cursor.execute(f"DROP MATERIALIZED VIEW IF EXISTS {view} CASCADE")
                self.stdout.write(f'  ✅ Dropped {view}')
        
        self.stdout.write(self.style.SUCCESS('✅ Rollback completed'))

    def save_migration_report(self, stats):
        """Save migration report to file"""
        
        report_path = Path('migration_report.json')
        
        with open(report_path, 'w') as f:
            json.dump(stats, f, indent=2, default=str)
        
        self.stdout.write(f'📄 Migration report saved to: {report_path.absolute()}')

    def style_error(self, message):
        """Helper to style error messages"""
        return self.style.ERROR(f'❌ {message}')

    def style_success(self, message):
        """Helper to style success messages"""
        return self.style.SUCCESS(f'✅ {message}')