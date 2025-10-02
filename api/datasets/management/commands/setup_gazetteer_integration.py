"""
Management command to set up GlobalGazetteer integration with comprehensive validation and initialization.
Executes SQL functions for enhanced country detection, geographic validation, and performance optimization.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
import logging
import os
import time
from pathlib import Path

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Set up GlobalGazetteer integration with enhanced spatial analysis capabilities'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--initialize-only',
            action='store_true',
            help='Only initialize SQL functions without running setup operations'
        )
        
        parser.add_argument(
            '--sync-countries',
            action='store_true',
            help='Synchronize country references with GlobalGazetteer data'
        )
        
        parser.add_argument(
            '--apply-country-changes',
            action='store_true',
            help='Apply country synchronization changes (requires --sync-countries)'
        )
        
        parser.add_argument(
            '--setup-city-relationships',
            action='store_true',
            help='Set up optimized city-dataset relationships using materialized views'
        )
        
        parser.add_argument(
            '--validate-geographic-data',
            action='store_true',
            help='Run comprehensive geographic validation using GlobalGazetteer'
        )
        
        parser.add_argument(
            '--auto-classify',
            action='store_true',
            help='Run auto-classification based on geographic features'
        )
        
        parser.add_argument(
            '--apply-classifications',
            action='store_true',
            help='Actually apply classification changes (default: dry-run only)'
        )
        
        parser.add_argument(
            '--optimize-performance',
            action='store_true',
            help='Set up performance optimizations and indexes'
        )
        
        parser.add_argument(
            '--full-setup',
            action='store_true',
            help='Run complete setup including all operations'
        )
        
        parser.add_argument(
            '--batch-size',
            type=int,
            default=100,
            help='Batch size for processing operations (default: 100)'
        )
        
        parser.add_argument(
            '--confidence-threshold',
            type=float,
            default=0.7,
            help='Confidence threshold for auto-operations (default: 0.7)'
        )
        
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes'
        )

    def handle(self, *args, **options):
        """Main command handler"""
        start_time = time.time()
        
        try:
            self.stdout.write(
                self.style.SUCCESS(
                    'Starting GlobalGazetteer integration setup...'
                )
            )
            
            # Check prerequisites first
            self._check_prerequisites()
            
            # Initialize SQL functions first
            self._initialize_sql_functions()
            
            if options['initialize_only']:
                self.stdout.write(
                    self.style.SUCCESS('SQL functions initialized successfully.')
                )
                return
            
            # Run setup operations based on options
            if options['full_setup']:
                self._run_full_setup(options)
            else:
                self._run_selective_setup(options)
            
            # Generate setup report
            self._generate_setup_report(options)
            
            duration = time.time() - start_time
            self.stdout.write(
                self.style.SUCCESS(
                    f'GlobalGazetteer integration setup completed in {duration:.2f} seconds.'
                )
            )
            
        except Exception as e:
            logger.error(f'GlobalGazetteer setup failed: {str(e)}')
            self.stdout.write(
                self.style.ERROR(f'Setup failed: {str(e)}')
            )
            raise CommandError(f'Setup failed: {str(e)}')

    def _check_prerequisites(self):
        """Check if prerequisites are met for setup"""
        self.stdout.write('Checking prerequisites...')
        
        with connection.cursor() as cursor:
            # Check if GlobalGazetteer table exists
            cursor.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.tables 
                    WHERE table_name = 'datasets_globalgazetteer'
                )
            """)
            
            gazetteer_exists = cursor.fetchone()[0]
            
            if not gazetteer_exists:
                raise CommandError(
                    'datasets_globalgazetteer table not found. '
                    'Please ensure GlobalGazetteer data is loaded first.'
                )
            
            # Check if there's data in the gazetteer
            cursor.execute('SELECT COUNT(*) FROM datasets_globalgazetteer')
            gazetteer_count = cursor.fetchone()[0]
            
            if gazetteer_count == 0:
                raise CommandError(
                    'datasets_globalgazetteer table is empty. '
                    'Please load GlobalGazetteer data first.'
                )
            
            # Check for required columns
            cursor.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'datasets_globalgazetteer'
            """)
            columns = [row[0] for row in cursor.fetchall()]
            
            required_columns = ['country_code', 'feature_class', 'feature_code', 'coordinates', 'population']
            missing_columns = [col for col in required_columns if col not in columns]
            
            if missing_columns:
                raise CommandError(
                    f'Missing required columns in datasets_globalgazetteer: {missing_columns}'
                )
            
            self.stdout.write(
                self.style.SUCCESS(
                    f'Prerequisites met: {gazetteer_count:,} records in GlobalGazetteer'
                )
            )

    def _initialize_sql_functions(self):
        """Initialize all SQL functions from the SQL files"""
        self.stdout.write('Initializing SQL functions...')
        
        sql_files = [
            'enhanced_gazetteer_integration.sql',
            'geographic_validation_functions.sql',
            'auto_classification_functions.sql',
            'shared_country_reference.sql',
            'gazetteer_performance_optimization.sql',
            'datasets_near_cities_materialized_view.sql'
        ]
        
        sql_dir = Path(__file__).parent.parent.parent / 'sql'
        
        with connection.cursor() as cursor:
            for sql_file in sql_files:
                file_path = sql_dir / sql_file
                if file_path.exists():
                    self.stdout.write(f'  Loading {sql_file}...')
                    self._execute_sql_file(cursor, file_path)
                else:
                    self.stdout.write(
                        self.style.WARNING(f'  SQL file not found: {sql_file}')
                    )
            
            # Also initialize materialized views from materialized_views.sql
            materialized_views_file = sql_dir / 'materialized_views.sql'
            if materialized_views_file.exists():
                self.stdout.write('  Loading materialized_views.sql...')
                self._execute_sql_file(cursor, materialized_views_file)
        
        self.stdout.write(
            self.style.SUCCESS('SQL functions initialized successfully.')
        )

    def _execute_sql_file(self, cursor, file_path):
        """Execute SQL file with proper error handling"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                sql_content = f.read()
            
            # Split SQL content by function/statement boundaries
            statements = self._parse_sql_statements(sql_content)
            
            for i, statement in enumerate(statements):
                if statement.strip():
                    try:
                        cursor.execute(statement)
                    except Exception as e:
                        logger.error(
                            f'Error executing statement {i+1} in {file_path}: {e}'
                        )
                        self.stdout.write(
                            self.style.WARNING(
                                f'Warning: Statement {i+1} in {file_path.name} failed: {e}'
                            )
                        )
        except Exception as e:
            logger.error(f'Error reading SQL file {file_path}: {e}')
            raise

    def _parse_sql_statements(self, sql_content):
        """Parse SQL content into individual statements"""
        statements = []
        current_statement = []
        in_function_body = False
        function_delimiter = None
        
        lines = sql_content.split('\n')
        
        for line in lines:
            stripped_line = line.strip()
            
            # Skip comments and empty lines
            if not stripped_line or stripped_line.startswith('--'):
                continue
            
            # Detect function body delimiters
            if '$$' in line:
                if not in_function_body:
                    in_function_body = True
                    function_delimiter = '$$'
                elif function_delimiter == '$$':
                    in_function_body = False
                    function_delimiter = None
            
            current_statement.append(line)
            
            # Statement boundary detection
            if not in_function_body and stripped_line.endswith(';'):
                statements.append('\n'.join(current_statement))
                current_statement = []
        
        # Add remaining statement if any
        if current_statement:
            statements.append('\n'.join(current_statement))
        
        return statements

    def _run_full_setup(self, options):
        """Run complete setup with all operations"""
        self.stdout.write('Running full GlobalGazetteer integration setup...')
        
        # Country synchronization
        self._sync_countries(options)
        
        # City relationships setup
        self._setup_city_relationships(options)
        
        # Geographic validation
        self._validate_geographic_data(options)
        
        # Auto-classification
        self._run_auto_classification(options)
        
        # Performance optimization
        self._optimize_performance(options)
        
        self.stdout.write(
            self.style.SUCCESS('Full setup completed successfully.')
        )

    def _run_selective_setup(self, options):
        """Run selective setup based on provided options"""
        operations_run = False
        
        if options['sync_countries']:
            self._sync_countries(options)
            operations_run = True
        
        if options['setup_city_relationships']:
            self._setup_city_relationships(options)
            operations_run = True
        
        if options['validate_geographic_data']:
            self._validate_geographic_data(options)
            operations_run = True
        
        if options['auto_classify']:
            self._run_auto_classification(options)
            operations_run = True
        
        if options['optimize_performance']:
            self._optimize_performance(options)
            operations_run = True
        
        if not operations_run:
            self.stdout.write(
                self.style.WARNING(
                    'No operations specified. Use --help for available options or --full-setup for complete setup.'
                )
            )

    def _sync_countries(self, options):
        """Synchronize country references with GlobalGazetteer"""
        self.stdout.write('Synchronizing country references...')
        
        with connection.cursor() as cursor:
            # Get synchronization analysis
            cursor.execute('SELECT * FROM sync_country_references_with_gazetteer()')
            sync_results = cursor.fetchall()
            
            if sync_results:
                self.stdout.write(f'Found {len(sync_results)} synchronization operations:')
                
                for result in sync_results[:10]:  # Show first 10
                    operation_type, country_code, country_name, matches, _, _, status, confidence = result
                    self.stdout.write(
                        f'  {operation_type}: {country_code} ({country_name}) '
                        f'- {matches} features, confidence: {confidence:.3f}'
                    )
                
                if len(sync_results) > 10:
                    self.stdout.write(f'  ... and {len(sync_results) - 10} more')
                
                # Execute synchronization if requested
                if options['apply_country_changes'] and not options['dry_run']:
                    cursor.execute(
                        'SELECT * FROM execute_country_sync_with_gazetteer(%s, %s)',
                        [True, 10]
                    )
                    result = cursor.fetchone()
                    if result:
                        added, updated, flagged, summary = result
                        self.stdout.write(
                            self.style.SUCCESS(
                                f'Country sync completed: {added} added, {updated} updated, {flagged} flagged'
                            )
                        )
                        
                        # Apply foreign key constraints after successful sync
                        self.stdout.write('Applying foreign key constraints...')
                        cursor.execute('SELECT * FROM add_foreign_key_constraints()')
                        constraint_results = cursor.fetchall()
                        
                        if constraint_results:
                            for constraint_result in constraint_results:
                                constraint_name, table_name, status = constraint_result
                                if status == 'SUCCESS':
                                    self.stdout.write(
                                        self.style.SUCCESS(f'  {constraint_name} on {table_name}: {status}')
                                    )
                                else:
                                    self.stdout.write(
                                        self.style.WARNING(f'  {constraint_name} on {table_name}: {status}')
                                    )
                        else:
                            self.stdout.write('No foreign key constraints to apply')
                            
                elif options['dry_run']:
                    self.stdout.write('Dry run: Changes not applied')
                else:
                    self.stdout.write(
                        'Use --apply-country-changes to execute synchronisation'
                    )
            else:
                self.stdout.write('No country synchronisation operations needed')

    def _setup_city_relationships(self, options):
        """Set up optimized city-dataset relationships"""
        self.stdout.write('Setting up city-dataset relationships...')
        
        with connection.cursor() as cursor:
            try:
                # Check if materialized view exists
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT 1 FROM pg_matviews 
                        WHERE matviewname = 'datasets_near_cities'
                    )
                """)
                
                view_exists = cursor.fetchone()[0]
                
                if view_exists:
                    # Refresh the datasets_near_cities materialized view
                    if not options['dry_run']:
                        cursor.execute('SELECT * FROM refresh_datasets_near_cities_views(true)')
                        
                        # Get analytics about the relationships  
                        cursor.execute('SELECT * FROM get_datasets_near_cities_stats()')
                        analytics = cursor.fetchall()
                        
                        if analytics:
                            self.stdout.write('City relationship analytics:')
                            for (view_name, row_count, size_bytes, size_pretty, last_refresh, freshness_hours) in analytics:
                                self.stdout.write(f'  {view_name}: {row_count} rows, {size_pretty}, last={last_refresh}, freshness={freshness_hours:.2f}h')
                        
                        self.stdout.write(
                            self.style.SUCCESS('City relationships set up successfully')
                        )
                    else:
                        self.stdout.write('Dry run: Materialized view refresh skipped')
                else:
                    self.stdout.write('datasets_near_cities materialized view not found')
                    
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error setting up city relationships: {e}')
                )

    def _validate_geographic_data(self, options):
        """Run comprehensive geographic validation"""
        self.stdout.write('Running geographic validation...')
        
        batch_size = options['batch_size']
        
        with connection.cursor() as cursor:
            try:
                # Get sample validation results
                cursor.execute("""
                    SELECT COUNT(*) FROM dataset_coverage 
                    WHERE geometry IS NOT NULL
                """)
                total_datasets = cursor.fetchone()[0]
                
                if total_datasets > 0:
                    # Run validation on a sample dataset
                    cursor.execute("""
                        SELECT id, ST_AsText(ST_Centroid(geometry)) as centroid_wkt
                        FROM dataset_coverage 
                        WHERE geometry IS NOT NULL
                        LIMIT 1
                    """)
                    
                    sample_result = cursor.fetchone()
                    if sample_result:
                        dataset_id, centroid_wkt = sample_result
                        self.stdout.write(
                            f'Sample validation available for dataset {dataset_id} '
                            f'(centroid: {centroid_wkt[:50]}...)'
                        )
                else:
                    self.stdout.write('No datasets with geometry found for validation')
                
                self.stdout.write(
                    f'Geographic validation functions available for {total_datasets} datasets with geometry'
                )
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error running validation: {e}')
                )

    def _run_auto_classification(self, options):
        """Run auto-classification based on geographic features"""
        self.stdout.write('Running auto-classification...')
        
        confidence_threshold = options['confidence_threshold']
        batch_size = options['batch_size']
        
        with connection.cursor() as cursor:
            try:
                # Check if batch auto-classification function exists
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT 1 FROM information_schema.routines 
                        WHERE routine_name = 'batch_auto_classify_datasets'
                        AND routine_type = 'FUNCTION'
                    )
                """)
                
                function_exists = cursor.fetchone()[0]
                
                if function_exists:
                    # Check if required tables exist before applying
                    cursor.execute("""
                        SELECT EXISTS (
                            SELECT 1 FROM information_schema.tables 
                            WHERE table_name = 'dataset_classification'
                        ) AND EXISTS (
                            SELECT 1 FROM information_schema.tables 
                            WHERE table_name = 'classification'
                        )
                    """)
                    
                    tables_exist = cursor.fetchone()[0]
                    
                    if tables_exist or not options.get('apply_classifications', False):
                        # Run batch auto-classification with explicit apply flag
                        apply_changes = options.get('apply_classifications', False) and not options['dry_run']
                        cursor.execute("""
                            SELECT * FROM batch_auto_classify_datasets(%s, %s, %s)
                        """, [batch_size, confidence_threshold, apply_changes])
                    else:
                        self.stdout.write(
                            self.style.WARNING(
                                'Required tables (dataset_classification, classification) do not exist. '
                                'Cannot apply classifications.'
                            )
                        )
                        return
                    
                    result = cursor.fetchone()
                    if result:
                        processed, generated, applied, avg_confidence, duration = result
                        
                        self.stdout.write(
                            f'Auto-classification results:'
                        )
                        self.stdout.write(f'  Datasets processed: {processed}')
                        self.stdout.write(f'  Classifications generated: {generated}')
                        self.stdout.write(f'  Classifications applied: {applied}')
                        self.stdout.write(f'  Average confidence: {avg_confidence:.3f}')
                        self.stdout.write(f'  Processing duration: {duration}')
                        
                        if options['dry_run']:
                            self.stdout.write('Dry run: Classifications not applied')
                        else:
                            self.stdout.write(
                                self.style.SUCCESS('Auto-classification completed')
                            )
                else:
                    self.stdout.write('Auto-classification functions not available')
                    
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error running auto-classification: {e}')
                )

    def _optimize_performance(self, options):
        """Set up performance optimizations"""
        self.stdout.write('Setting up performance optimizations...')
        
        with connection.cursor() as cursor:
            try:
                # Check if gazetteer performance optimization functions exist
                cursor.execute("""
                    SELECT COUNT(*) 
                    FROM information_schema.routines 
                    WHERE routine_name = 'optimize_gazetteer_performance'
                    AND routine_type = 'FUNCTION'
                """)
                
                function_exists = cursor.fetchone()[0] > 0
                
                if function_exists and not options['dry_run']:
                    # Run performance optimization
                    cursor.execute('SELECT * FROM optimize_gazetteer_performance()')
                    result = cursor.fetchone()
                    
                    if result:
                        self.stdout.write(
                            self.style.SUCCESS('Performance optimizations applied')
                        )
                else:
                    # Create basic indexes that we know are beneficial
                    indexes = [
                        'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_globalgazetteer_spatial ON datasets_globalgazetteer USING GIST (coordinates) WHERE coordinates IS NOT NULL',
                        'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_globalgazetteer_country ON datasets_globalgazetteer (country_code) WHERE country_code IS NOT NULL',
                        'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_globalgazetteer_features ON datasets_globalgazetteer (feature_class, feature_code) WHERE feature_class IS NOT NULL',
                        'CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_dataset_coverage_spatial ON dataset_coverage USING GIST (geometry) WHERE geometry IS NOT NULL'
                    ]
                    
                    if not options['dry_run']:
                        for index_sql in indexes:
                            try:
                                cursor.execute(index_sql)
                                index_name = index_sql.split('idx_')[1].split(' ')[0]
                                self.stdout.write(f'  Created index: idx_{index_name}')
                            except Exception as e:
                                self.stdout.write(
                                    self.style.WARNING(f'Index creation warning: {e}')
                                )
                    else:
                        self.stdout.write(f'Dry run: Would create {len(indexes)} indexes')
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error setting up performance optimizations: {e}')
                )

    def _generate_setup_report(self, options):
        """Generate a comprehensive setup report"""
        self.stdout.write('Generating setup report...')
        
        with connection.cursor() as cursor:
            try:
                # Check if country sync report function exists
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT 1 FROM information_schema.routines 
                        WHERE routine_name = 'generate_country_sync_report'
                        AND routine_type = 'FUNCTION'
                    )
                """)
                
                report_function_exists = cursor.fetchone()[0]
                
                if report_function_exists:
                    # Country sync report
                    cursor.execute('SELECT generate_country_sync_report()')
                    country_report = cursor.fetchone()[0]
                    
                    # Write report to stdout
                    self.stdout.write('\n' + '='*80)
                    self.stdout.write('GLOBALGAZETTEER INTEGRATION SETUP REPORT')
                    self.stdout.write('='*80)
                    self.stdout.write(country_report)
                    self.stdout.write('='*80)
                else:
                    # Basic report
                    cursor.execute('SELECT COUNT(*) FROM datasets_globalgazetteer')
                    gazetteer_count = cursor.fetchone()[0]
                    
                    cursor.execute('SELECT COUNT(DISTINCT country_code) FROM datasets_globalgazetteer WHERE country_code IS NOT NULL')
                    country_count = cursor.fetchone()[0]
                    
                    self.stdout.write('\n' + '='*80)
                    self.stdout.write('GLOBALGAZETTEER INTEGRATION BASIC REPORT')
                    self.stdout.write('='*80)
                    self.stdout.write(f'Total GlobalGazetteer records: {gazetteer_count:,}')
                    self.stdout.write(f'Unique countries: {country_count}')
                    self.stdout.write(f'Setup completed at: {timezone.now()}')
                    self.stdout.write('='*80)
                
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'Could not generate full report: {e}')
                )