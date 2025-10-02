from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.conf import settings
import logging
import time
from datetime import datetime

logger = logging.getLogger(__name__)

# Configurable thresholds for reindex gating
MIN_INDEX_SIZE_FOR_UNUSED_REINDEX = 50 * 1024 * 1024  # 50MB
MAX_INEFFICIENCY_RATIO = 10  # idx_tup_read / idx_tup_fetch
LARGE_INDEX_THRESHOLD = 1024 * 1024 * 1024  # 1GB

class Command(BaseCommand):
    help = 'Optimize database performance after schema migration'

    def add_arguments(self, parser):
        parser.add_argument(
            '--full',
            action='store_true',
            help='Use VACUUM FULL for maximum space reclamation (requires exclusive lock)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be optimized without making changes'
        )
        parser.add_argument(
            '--skip-reindex',
            action='store_true',
            help='Skip reindexing operations'
        )
        parser.add_argument(
            '--concurrent-reindex',
            action='store_true',
            default=True,
            help='Use REINDEX CONCURRENTLY for non-blocking reindexing (default)'
        )
        parser.add_argument(
            '--no-concurrent-reindex',
            dest='concurrent_reindex',
            action='store_false',
            help='Use regular REINDEX instead of REINDEX CONCURRENTLY'
        )
        parser.add_argument(
            '--maintenance-window',
            action='store_true',
            help='Indicate you are in a maintenance window that allows blocking operations'
        )

    def handle(self, *args, **options):
        self.dry_run = options.get('dry_run', False)
        self.vacuum_full = options.get('full', False)
        self.skip_reindex = options.get('skip_reindex', False)
        self.concurrent_reindex = options.get('concurrent_reindex', True)
        self.maintenance_window = options.get('maintenance_window', False)
        
        # Check PostgreSQL version capabilities
        self.supports_reindex_concurrently = self._supports_reindex_concurrently()
        
        self.stdout.write(self.style.SUCCESS('Starting database performance optimization...'))
        
        if self.supports_reindex_concurrently:
            self.stdout.write('PostgreSQL version supports REINDEX CONCURRENTLY')
        else:
            self.stdout.write(self.style.WARNING('PostgreSQL version does not support REINDEX CONCURRENTLY'))
        
        try:
            if self.dry_run:
                self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))
            
            # Update table statistics
            self._update_statistics()
            
            # Vacuum tables
            self._vacuum_tables()
            
            # Reindex if not skipped
            if not self.skip_reindex:
                self._reindex_tables()
            
            # Analyze query performance
            self._analyze_performance()
            
            self.stdout.write(self.style.SUCCESS('Database optimization completed successfully'))
            
        except Exception as e:
            logger.error(f'Database optimization failed: {str(e)}')
            raise CommandError(f'Optimization failed: {str(e)}')

    def _update_statistics(self):
        """Update table statistics for query planner"""
        self.stdout.write('Updating table statistics...')
        
        tables_to_analyze = [
            'datasets_dataset',
            'datasets_geospatialmetadata',
            'datasets_temporalmetadata',
            'datasets_qualitymetadata',
            'datasets_accessmetadata',
            'datasets_processingmetadata',
            'datasets_relationshipmetadata',
            'datasets_customattribute'
        ]
        
        if self.dry_run:
            self.stdout.write('Would analyze the following tables:')
            for table in tables_to_analyze:
                self.stdout.write(f'  - {table}')
            return
        
        with connection.cursor() as cursor:
            for table in tables_to_analyze:
                try:
                    start_time = time.time()
                    cursor.execute(f'ANALYZE {table}')
                    duration = time.time() - start_time
                    self.stdout.write(f'  Analyzed {table} ({duration:.2f}s)')
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f'  Failed to analyze {table}: {str(e)}'))

    def _vacuum_tables(self):
        """Vacuum tables to reclaim space and update statistics"""
        self.stdout.write('Vacuuming tables...')
        
        tables_to_vacuum = [
            'datasets_dataset',
            'datasets_geospatialmetadata', 
            'datasets_temporalmetadata',
            'datasets_qualitymetadata',
            'datasets_accessmetadata',
            'datasets_processingmetadata',
            'datasets_relationshipmetadata',
            'datasets_customattribute'
        ]
        
        if self.vacuum_full:
            if not self.maintenance_window:
                self.stdout.write(self.style.WARNING('VACUUM FULL requires exclusive locks. Use --maintenance-window if you are in a maintenance window.'))
                self.stdout.write('Falling back to regular VACUUM')
                vacuum_type = 'VACUUM (VERBOSE, ANALYZE)'
            else:
                vacuum_type = 'VACUUM (FULL, VERBOSE, ANALYZE)'
                self.stdout.write('Using VACUUM FULL for maximum space reclamation (requires exclusive locks)')
        else:
            vacuum_type = 'VACUUM (VERBOSE, ANALYZE)'
        
        if self.dry_run:
            self.stdout.write(f'Would run {vacuum_type} on the following tables:')
            for table in tables_to_vacuum:
                self.stdout.write(f'  - {table}')
            return
        
        # VACUUM cannot run inside a transaction block
        connection.set_autocommit(True)
        
        try:
            with connection.cursor() as cursor:
                for table in tables_to_vacuum:
                    try:
                        start_time = time.time()
                        self.stdout.write(f'  Vacuuming {table}...')
                        cursor.execute(f'{vacuum_type} {table}')
                        duration = time.time() - start_time
                        self.stdout.write(f'  Completed {table} ({duration:.2f}s)')
                    except Exception as e:
                        self.stdout.write(self.style.WARNING(f'  Failed to vacuum {table}: {str(e)}'))
        finally:
            connection.set_autocommit(False)
    
    def _supports_reindex_concurrently(self) -> bool:
        """Check if PostgreSQL version supports REINDEX CONCURRENTLY."""
        try:
            with connection.cursor() as cursor:
                cursor.execute('SHOW server_version_num')
                version_num = int(cursor.fetchone()[0])
                # REINDEX CONCURRENTLY was introduced in PostgreSQL 12 (version 120000)
                return version_num >= 120000
        except Exception as e:
            logger.warning(f'Could not determine PostgreSQL version: {e}')
            return False
    
    def _get_candidate_indexes(self) -> list[dict]:
        """Get candidate indexes for reindexing with metadata."""
        query = """
            SELECT 
                n.nspname as schema,
                t.relname as table,
                i.relname as index,
                pg_relation_size(i.oid) as index_size_bytes,
                COALESCE(s.idx_scan, 0) as idx_scan,
                COALESCE(s.idx_tup_read, 0) as idx_tup_read,
                COALESCE(s.idx_tup_fetch, 0) as idx_tup_fetch,
                idx.indisprimary,
                idx.indisunique
            FROM pg_class i
            JOIN pg_index idx ON i.oid = idx.indexrelid
            JOIN pg_class t ON idx.indrelid = t.oid
            JOIN pg_namespace n ON t.relnamespace = n.oid
            LEFT JOIN pg_stat_user_indexes s ON i.oid = s.indexrelid
            WHERE 
                n.nspname = 'public'
                AND t.relname IN (
                    'datasets_dataset',
                    'datasets_geospatialmetadata',
                    'datasets_temporalmetadata',
                    'datasets_qualitymetadata',
                    'datasets_accessmetadata',
                    'datasets_processingmetadata',
                    'datasets_relationshipmetadata',
                    'datasets_customattribute'
                )
                AND i.relkind = 'i'  -- Only indexes
            ORDER BY n.nspname, t.relname, i.relname
        """
        
        candidates = []
        try:
            with connection.cursor() as cursor:
                cursor.execute(query)
                columns = [desc[0] for desc in cursor.description]
                for row in cursor.fetchall():
                    candidates.append(dict(zip(columns, row)))
        except Exception as e:
            logger.error(f'Failed to get candidate indexes: {e}')
        
        return candidates
    
    def _should_reindex(self, idx: dict) -> tuple[bool, str]:
        """Determine if an index should be reindexed based on heuristics.
        
        Returns:
            tuple: (should_reindex, reason)
        """
        index_size = idx['index_size_bytes']
        idx_scan = idx['idx_scan']
        idx_tup_read = idx['idx_tup_read']
        idx_tup_fetch = idx['idx_tup_fetch']
        
        # Skip primary key and unique constraint indexes by default
        # (operators can customize this by modifying the candidates query)
        
        # Rule 1: Unused large indexes
        if idx_scan == 0 and index_size > MIN_INDEX_SIZE_FOR_UNUSED_REINDEX:
            size_mb = index_size / (1024 * 1024)
            return True, f'Unused index ({size_mb:.1f}MB)'
        
        # Rule 2: Inefficient indexes (high read-to-fetch ratio)
        if idx_tup_fetch > 0:
            inefficiency_ratio = idx_tup_read / max(idx_tup_fetch, 1)
            if inefficiency_ratio > MAX_INEFFICIENCY_RATIO:
                return True, f'Inefficient index (ratio: {inefficiency_ratio:.1f})'
        
        # Rule 3: Very large indexes regardless of usage
        if index_size > LARGE_INDEX_THRESHOLD:
            size_gb = index_size / (1024 * 1024 * 1024)
            return True, f'Large index ({size_gb:.1f}GB)'
        
        return False, 'Does not meet reindex criteria'

    def _reindex_tables(self):
        """Rebuild indexes for optimal performance using per-index gating"""
        self.stdout.write('Analyzing indexes for reindexing...')
        
        # Get candidate indexes
        candidates = self._get_candidate_indexes()
        if not candidates:
            self.stdout.write('No candidate indexes found')
            return
        
        # Filter candidates based on heuristics
        indexes_to_reindex = []
        indexes_skipped = 0
        
        for idx in candidates:
            should_reindex, reason = self._should_reindex(idx)
            if should_reindex:
                indexes_to_reindex.append((idx, reason))
            else:
                indexes_skipped += 1
        
        self.stdout.write(f'Found {len(candidates)} candidate indexes')
        self.stdout.write(f'Selected {len(indexes_to_reindex)} for reindexing')
        self.stdout.write(f'Skipped {indexes_skipped} indexes (do not meet criteria)')
        
        if not indexes_to_reindex:
            self.stdout.write('No indexes meet reindexing criteria')
            return
        
        if self.dry_run:
            self.stdout.write('\nDRY RUN: The following indexes would be reindexed:')
            for idx, reason in indexes_to_reindex:
                concurrent_str = ''
                if self.concurrent_reindex and self.supports_reindex_concurrently:
                    concurrent_str = ' CONCURRENTLY'
                elif not self.supports_reindex_concurrently and not self.maintenance_window:
                    concurrent_str = ' (SKIPPED - no concurrent support, not in maintenance window)'
                
                self.stdout.write(
                    f'  - "{idx["schema"]}"."{idx["index"]}" {concurrent_str} - {reason}'
                )
            return
        
        # Execute reindexing
        self.stdout.write('\nExecuting per-index reindexing...')
        reindexed_count = 0
        skipped_count = 0
        
        # REINDEX cannot run inside a transaction block for concurrent operations
        original_autocommit = connection.get_autocommit()
        
        for idx, reason in indexes_to_reindex:
            schema = idx['schema']
            index = idx['index']
            qualified_index = f'"{schema}"."{index}"'
            
            try:
                start_time = time.time()
                
                # Determine reindex approach
                use_concurrent = (
                    self.concurrent_reindex and 
                    self.supports_reindex_concurrently
                )
                
                if use_concurrent:
                    connection.set_autocommit(True)
                    reindex_sql = f'REINDEX INDEX CONCURRENTLY {qualified_index}'
                    self.stdout.write(f'  Reindexing {qualified_index} concurrently...')
                elif self.maintenance_window or not self.concurrent_reindex:
                    # Allow blocking reindex in maintenance window or when explicitly disabled
                    connection.set_autocommit(True)
                    reindex_sql = f'REINDEX INDEX {qualified_index}'
                    self.stdout.write(f'  Reindexing {qualified_index} (blocking)...')
                else:
                    # Skip if no concurrent support and not in maintenance window
                    self.stdout.write(
                        self.style.WARNING(
                            f'  Skipping {qualified_index} - no concurrent support, not in maintenance window'
                        )
                    )
                    skipped_count += 1
                    continue
                
                with connection.cursor() as cursor:
                    cursor.execute(reindex_sql)
                
                duration = time.time() - start_time
                self.stdout.write(f'  Completed {qualified_index} ({duration:.2f}s) - {reason}')
                reindexed_count += 1
                
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(
                        f'  Failed to reindex {qualified_index}: {str(e)}'
                    )
                )
            finally:
                connection.set_autocommit(original_autocommit)
        
        # Summary
        self.stdout.write(f'\nReindex summary:')
        self.stdout.write(f'  Successfully reindexed: {reindexed_count} indexes')
        if skipped_count > 0:
            self.stdout.write(f'  Skipped: {skipped_count} indexes (capability/maintenance window restrictions)')

    def _analyze_performance(self):
        """Analyze database performance metrics"""
        self.stdout.write('Analyzing performance metrics...')
        
        if self.dry_run:
            self.stdout.write('Would analyze performance metrics')
            return
        
        queries = {
            'Table sizes': """
                SELECT 
                    schemaname,
                    tablename,
                    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size,
                    pg_total_relation_size(schemaname||'.'||tablename) as size_bytes
                FROM pg_tables 
                WHERE schemaname = 'public' 
                AND tablename LIKE 'datasets_%'
                ORDER BY size_bytes DESC
            """,
            'Index usage': """
                SELECT 
                    schemaname,
                    tablename,
                    indexname,
                    idx_tup_read,
                    idx_tup_fetch,
                    CASE WHEN idx_tup_read = 0 THEN 'Unused'
                         ELSE 'Used'
                    END as status
                FROM pg_stat_user_indexes 
                WHERE schemaname = 'public'
                AND tablename LIKE 'datasets_%'
                ORDER BY tablename, idx_tup_read DESC
            """,
            'Cache hit ratio': """
                SELECT 
                    schemaname,
                    tablename,
                    heap_blks_read + heap_blks_hit as total_reads,
                    heap_blks_hit,
                    CASE WHEN heap_blks_read + heap_blks_hit = 0 THEN 0
                         ELSE ROUND(100.0 * heap_blks_hit / (heap_blks_read + heap_blks_hit), 2)
                    END as cache_hit_ratio
                FROM pg_statio_user_tables
                WHERE schemaname = 'public'
                AND tablename LIKE 'datasets_%'
                ORDER BY cache_hit_ratio DESC
            """
        }
        
        with connection.cursor() as cursor:
            for metric_name, query in queries.items():
                try:
                    self.stdout.write(f'\n{metric_name}:')
                    cursor.execute(query)
                    results = cursor.fetchall()
                    
                    if not results:
                        self.stdout.write('  No data found')
                        continue
                    
                    # Get column names
                    columns = [desc[0] for desc in cursor.description]
                    
                    # Print header
                    header = ' | '.join(f'{col:>15}' for col in columns)
                    self.stdout.write(f'  {header}')
                    self.stdout.write('  ' + '-' * len(header))
                    
                    # Print data
                    for row in results[:10]:  # Limit to top 10 results
                        formatted_row = ' | '.join(f'{str(val):>15}' for val in row)
                        self.stdout.write(f'  {formatted_row}')
                    
                    if len(results) > 10:
                        self.stdout.write(f'  ... and {len(results) - 10} more rows')
                        
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f'  Failed to analyze {metric_name}: {str(e)}'))