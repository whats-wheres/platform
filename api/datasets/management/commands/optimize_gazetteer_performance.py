"""
Management command for analyzing and optimizing gazetteer performance.

This command provides comprehensive tools for monitoring, analyzing, and optimizing
the performance of the gazetteer after full Global Gazetteer import.

Usage:
    python manage.py optimize_gazetteer_performance --analyze-queries
    python manage.py optimize_gazetteer_performance --rebuild-indexes
    python manage.py optimize_gazetteer_performance --refresh-views
    python manage.py optimize_gazetteer_performance --update-statistics
    python manage.py optimize_gazetteer_performance --full-optimization
"""

import logging
import time
from typing import Dict, List, Any
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.conf import settings
from django.utils import timezone
from django.core.cache import cache
from datasets.models import GlobalGazetteer
from datasets.models.gazetteer_extensions import SearchPerformanceLog, PopularSearchTerms

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Analyze and optimize gazetteer performance after full import'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--analyze-queries',
            action='store_true',
            help='Analyze query performance and identify bottlenecks'
        )
        
        parser.add_argument(
            '--rebuild-indexes',
            action='store_true',
            help='Rebuild and optimize database indexes'
        )
        
        parser.add_argument(
            '--refresh-views',
            action='store_true',
            help='Refresh materialized views'
        )
        
        parser.add_argument(
            '--update-statistics',
            action='store_true',
            help='Update database statistics for query optimizer'
        )
        
        parser.add_argument(
            '--full-optimization',
            action='store_true',
            help='Run complete optimization suite'
        )
        
        parser.add_argument(
            '--generate-report',
            action='store_true',
            help='Generate performance analysis report'
        )
        
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='Number of days to analyze for performance data (default: 7)'
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        
        self.stdout.write(
            self.style.SUCCESS('Starting gazetteer performance optimization...')
        )
        
        start_time = time.time()
        
        try:
            if options['full_optimization']:
                self._run_full_optimization()
            else:
                if options['analyze_queries']:
                    self._analyze_queries(options['days'])
                
                if options['rebuild_indexes']:
                    self._rebuild_indexes()
                
                if options['refresh_views']:
                    self._refresh_materialized_views()
                
                if options['update_statistics']:
                    self._update_database_statistics()
            
            if options['generate_report']:
                self._generate_performance_report(options['days'])
            
            elapsed_time = time.time() - start_time
            self.stdout.write(
                self.style.SUCCESS(
                    f'Optimization completed in {elapsed_time:.2f} seconds'
                )
            )
            
        except Exception as e:
            logger.error(f"Optimization failed: {e}")
            raise CommandError(f"Optimization failed: {e}")
    
    def _run_full_optimization(self):
        """Run complete optimization suite."""
        self.stdout.write("Running full optimization suite...")
        
        self._analyze_queries(7)
        self._rebuild_indexes()
        self._refresh_materialized_views()
        self._update_database_statistics()
        self._cleanup_old_logs()
        self._generate_performance_report(7)

    def _analyze_queries(self, days: int):
        """Analyze query performance and identify bottlenecks."""
        self.stdout.write("Analyzing query performance...")
        
        with connection.cursor() as cursor:
            # Analyze slow queries
            cursor.execute("""
                SELECT 
                    query,
                    country_code,
                    search_tier,
                    AVG(response_time_ms) as avg_response_time,
                    COUNT(*) as query_count,
                    COUNT(CASE WHEN cache_hit = true THEN 1 END) as cache_hits,
                    COUNT(CASE WHEN response_time_ms > 1000 THEN 1 END) as slow_queries
                FROM datasets_search_performance_log 
                WHERE timestamp >= NOW() - INTERVAL '%s days'
                GROUP BY query, country_code, search_tier
                HAVING AVG(response_time_ms) > 500
                ORDER BY avg_response_time DESC
                LIMIT 20
            """, [days])
            
            slow_queries = cursor.fetchall()
            
            if slow_queries:
                self.stdout.write(
                    self.style.WARNING(f"Found {len(slow_queries)} slow query patterns:")
                )
                for query_data in slow_queries:
                    query, country, tier, avg_time, count, cache_hits, slow_count = query_data
                    cache_hit_rate = (cache_hits / count * 100) if count > 0 else 0
                    self.stdout.write(
                        f"  Query: '{query}' | Country: {country or 'Any'} | "
                        f"Tier: {tier} | Avg: {avg_time:.1f}ms | "
                        f"Count: {count} | Cache Hit Rate: {cache_hit_rate:.1f}%"
                    )
            else:
                self.stdout.write(
                    self.style.SUCCESS("No slow query patterns detected")
                )
    
    def _rebuild_indexes(self):
        """Rebuild and optimize database indexes with enhanced error handling."""
        self.stdout.write("Rebuilding database indexes...")
        
        with connection.cursor() as cursor:
            try:
                # Get table statistics before optimization
                cursor.execute("""
                    SELECT 
                        schemaname,
                        tablename,
                        attname,
                        n_distinct,
                        correlation
                    FROM pg_stats 
                    WHERE tablename = 'datasets_ukgazetteer'
                    ORDER BY n_distinct DESC
                """)
                
                stats_before = cursor.fetchall()
                
                # Reindex main table with error handling
                self.stdout.write("Reindexing main gazetteer table...")
                try:
                    cursor.execute("REINDEX TABLE datasets_ukgazetteer")
                    self.stdout.write("✓ Main table reindexed successfully")
                except Exception as e:
                    self.stdout.write(
                        self.style.WARNING(f"Main table reindex failed: {e}")
                    )
                
                # Check which spatial indexes exist and prefer gazetteer_coords_clustered
                cursor.execute("""
                    SELECT indexname FROM pg_indexes 
                    WHERE tablename = 'datasets_ukgazetteer' 
                    AND indexname IN ('datasets_ukgazetteer_coordinates_id', 'gazetteer_coords_clustered')
                """)
                existing_spatial_indexes = [row[0] for row in cursor.fetchall()]
                
                # Rebuild spatial indexes with preference logic
                self.stdout.write("Rebuilding spatial indexes...")
                if 'gazetteer_coords_clustered' in existing_spatial_indexes:
                    try:
                        cursor.execute("REINDEX INDEX gazetteer_coords_clustered")
                        self.stdout.write("✓ Preferred clustered spatial index rebuilt")
                    except Exception as e:
                        self.stdout.write(
                            self.style.WARNING(f"Clustered spatial index rebuild failed: {e}")
                        )
                        # Fallback to default spatial index
                        if 'datasets_ukgazetteer_coordinates_id' in existing_spatial_indexes:
                            try:
                                cursor.execute("REINDEX INDEX datasets_ukgazetteer_coordinates_id")
                                self.stdout.write("✓ Default spatial index rebuilt as fallback")
                            except Exception as e:
                                self.stdout.write(
                                    self.style.ERROR(f"Fallback spatial index rebuild also failed: {e}")
                                )
                elif 'datasets_ukgazetteer_coordinates_id' in existing_spatial_indexes:
                    try:
                        cursor.execute("REINDEX INDEX datasets_ukgazetteer_coordinates_id")
                        self.stdout.write("✓ Default spatial index rebuilt")
                    except Exception as e:
                        self.stdout.write(
                            self.style.WARNING(f"Default spatial index rebuild failed: {e}")
                        )
                
                # Rebuild composite indexes (matching migration names)
                index_queries = [
                    "REINDEX INDEX gazetteer_tier1_geocoding",
                    "REINDEX INDEX gazetteer_tier1_coords",
                    "REINDEX INDEX gazetteer_populated_places", 
                    "REINDEX INDEX gazetteer_all_features",
                    "REINDEX INDEX gazetteer_fulltext_search",
                    "REINDEX INDEX gazetteer_name_trgm",
                    "REINDEX INDEX gazetteer_populated_tier1_2",
                    "REINDEX INDEX gazetteer_natural_features",
                    "REINDEX INDEX gazetteer_infrastructure"
                ]
                
                for query in index_queries:
                    try:
                        cursor.execute(query)
                        self.stdout.write(f"✓ Rebuilt index: {query.split()[-1]}")
                    except Exception as e:
                        self.stdout.write(
                            self.style.WARNING(f"Index rebuild skipped for {query.split()[-1]}: {e}")
                        )
                
                self.stdout.write(
                    self.style.SUCCESS("Database indexes rebuilt successfully")
                )
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"Index rebuild failed: {e}")
                )
    
    def _refresh_materialized_views(self):
        """Refresh all materialized views with existence checks and outcome logging."""
        self.stdout.write("Refreshing materialized views...")
        
        views = [
            'gazetteer_major_cities_view',
            'gazetteer_admin_boundaries_view', 
            'gazetteer_popular_destinations_view'
        ]
        
        with connection.cursor() as cursor:
            # First, check which materialized views actually exist
            cursor.execute("""
                SELECT matviewname, ispopulated, definition 
                FROM pg_matviews 
                WHERE schemaname = 'public'
                ORDER BY matviewname
            """)
            existing_views = {row[0]: {'populated': row[1], 'definition': row[2]} for row in cursor.fetchall()}
            
            self.stdout.write(f"Found {len(existing_views)} materialized views in database")
            for view_name in existing_views:
                status = "populated" if existing_views[view_name]['populated'] else "unpopulated"
                self.stdout.write(f"  - {view_name}: {status}")
            
            refresh_results = {}
            
            for view_name in views:
                if view_name not in existing_views:
                    self.stdout.write(
                        self.style.WARNING(f"Skipping {view_name}: view does not exist")
                    )
                    refresh_results[view_name] = 'not_found'
                    continue
                
                try:
                    start_time = time.time()
                    self.stdout.write(f"  Refreshing {view_name}...")
                    
                    cursor.execute(f"REFRESH MATERIALIZED VIEW CONCURRENTLY {view_name}")
                    refresh_time = time.time() - start_time
                    
                    # Verify refresh success by checking if view is populated
                    cursor.execute(
                        "SELECT ispopulated FROM pg_matviews WHERE matviewname = %s",
                        [view_name]
                    )
                    is_populated = cursor.fetchone()
                    is_populated = is_populated[0] if is_populated else False
                    
                    if is_populated:
                        self.stdout.write(
                            self.style.SUCCESS(f"✓ Refreshed {view_name} in {refresh_time:.2f}s")
                        )
                        refresh_results[view_name] = 'success'
                    else:
                        self.stdout.write(
                            self.style.WARNING(f"⚠ {view_name} refreshed but not populated")
                        )
                        refresh_results[view_name] = 'unpopulated'
                    
                except Exception as e:
                    self.stdout.write(
                        self.style.WARNING(f"Failed to refresh {view_name}: {e}")
                    )
                    refresh_results[view_name] = 'failed'
            
            # Log summary of refresh outcomes
            successful_refreshes = sum(1 for result in refresh_results.values() if result == 'success')
            total_attempted = len([v for v in views if v in existing_views])
            
            self.stdout.write(
                self.style.SUCCESS(
                    f"Materialized view refresh complete: {successful_refreshes}/{total_attempted} successful"
                )
            )
            
            # Log any issues found
            failed_views = [name for name, result in refresh_results.items() if result in ['failed', 'unpopulated']]
            if failed_views:
                self.stdout.write(
                    self.style.WARNING(f"Views with issues: {', '.join(failed_views)}")
                )
    
    def _update_database_statistics(self):
        """Update database statistics for query optimizer."""
        self.stdout.write("Updating database statistics...")
        
        with connection.cursor() as cursor:
            try:
                # Analyze main table
                cursor.execute("ANALYZE datasets_ukgazetteer")
                
                # Analyze performance log tables
                cursor.execute("ANALYZE datasets_search_performance_log")
                cursor.execute("ANALYZE datasets_popular_search_terms")
                
                # Update extended statistics if available (PostgreSQL 12+)
                try:
                    cursor.execute("""
                        SELECT pg_stat_reset_single_table_counters(
                            'datasets_ukgazetteer'::regclass
                        )
                    """)
                except Exception:
                    pass  # Not available in older PostgreSQL versions
                
                self.stdout.write(
                    self.style.SUCCESS("Database statistics updated")
                )
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"Statistics update failed: {e}")
                )

    def _cleanup_old_logs(self):
        """Clean up old performance logs."""
        self.stdout.write("Cleaning up old performance logs...")
        
        # Clean up old search performance logs
        retention_days = getattr(settings, 'PERFORMANCE_LOG_RETENTION_DAYS', 30)
        cutoff_date = timezone.now() - timezone.timedelta(days=retention_days)
        
        deleted_logs = SearchPerformanceLog.objects.filter(
            timestamp__lt=cutoff_date
        ).delete()
        
        if deleted_logs[0] > 0:
            self.stdout.write(
                f"  Deleted {deleted_logs[0]} old performance log entries"
            )
        
        # Clean up old popular search terms
        search_terms_retention = getattr(settings, 'POPULAR_SEARCH_TERMS_RETENTION_DAYS', 90)
        search_cutoff = timezone.now() - timezone.timedelta(days=search_terms_retention)
        
        deleted_terms = PopularSearchTerms.objects.filter(
            last_searched__lt=search_cutoff
        ).delete()
        
        if deleted_terms[0] > 0:
            self.stdout.write(
                f"  Deleted {deleted_terms[0]} old search term entries"
            )

    def _generate_performance_report(self, days: int):
        """Generate comprehensive performance report."""
        self.stdout.write("Generating performance report...")
        
        report_data = self._collect_performance_metrics(days)
        
        self.stdout.write("\n" + "="*60)
        self.stdout.write("GAZETTEER PERFORMANCE REPORT")
        self.stdout.write("="*60)
        
        # Database statistics
        self.stdout.write(f"\nDatabase Statistics (Last {days} days):")
        self.stdout.write(f"  Total records: {report_data['total_records']:,}")
        self.stdout.write(f"  Tier 1 records: {report_data['tier1_records']:,}")
        self.stdout.write(f"  Tier 2 records: {report_data['tier2_records']:,}")
        self.stdout.write(f"  Tier 3 records: {report_data['tier3_records']:,}")
        
        # Query performance
        self.stdout.write(f"\nQuery Performance:")
        self.stdout.write(f"  Total queries: {report_data['total_queries']:,}")
        self.stdout.write(f"  Average response time: {report_data['avg_response_time']:.1f}ms")
        self.stdout.write(f"  Cache hit rate: {report_data['cache_hit_rate']:.1f}%")
        self.stdout.write(f"  Slow queries (>1s): {report_data['slow_queries']}")
        
        # Top queries
        if report_data['top_queries']:
            self.stdout.write(f"\nTop Queries:")
            for i, (query, count) in enumerate(report_data['top_queries'][:5], 1):
                self.stdout.write(f"  {i}. '{query}' ({count:,} times)")
        
        # Recommendations
        recommendations = self._generate_recommendations(report_data)
        if recommendations:
            self.stdout.write(f"\nRecommendations:")
            for rec in recommendations:
                self.stdout.write(f"  • {rec}")
        
        self.stdout.write("\n" + "="*60)

    def _collect_performance_metrics(self, days: int) -> Dict[str, Any]:
        """Collect comprehensive performance metrics."""
        
        with connection.cursor() as cursor:
            # Database statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total,
                    COUNT(CASE WHEN search_tier = 1 THEN 1 END) as tier1,
                    COUNT(CASE WHEN search_tier = 2 THEN 1 END) as tier2,
                    COUNT(CASE WHEN search_tier = 3 THEN 1 END) as tier3
                FROM datasets_ukgazetteer
            """)
            db_stats = cursor.fetchone()
            
            # Query performance statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_queries,
                    AVG(response_time_ms) as avg_response_time,
                    COUNT(CASE WHEN cache_hit = true THEN 1 END) as cache_hits,
                    COUNT(CASE WHEN response_time_ms > 1000 THEN 1 END) as slow_queries
                FROM datasets_search_performance_log 
                WHERE timestamp >= NOW() - INTERVAL '%s days'
            """, [days])
            perf_stats = cursor.fetchone()
            
            # Top queries
            cursor.execute("""
                SELECT query, search_count
                FROM datasets_popular_search_terms
                ORDER BY search_count DESC
                LIMIT 10
            """)
            top_queries = cursor.fetchall()
            
            # Calculate cache hit rate
            cache_hit_rate = 0
            if perf_stats and perf_stats[0] > 0:
                cache_hit_rate = (perf_stats[2] / perf_stats[0]) * 100
            
            return {
                'total_records': db_stats[0] if db_stats else 0,
                'tier1_records': db_stats[1] if db_stats else 0,
                'tier2_records': db_stats[2] if db_stats else 0,
                'tier3_records': db_stats[3] if db_stats else 0,
                'total_queries': perf_stats[0] if perf_stats else 0,
                'avg_response_time': perf_stats[1] if perf_stats else 0,
                'cache_hit_rate': cache_hit_rate,
                'slow_queries': perf_stats[3] if perf_stats else 0,
                'top_queries': top_queries or []
            }

    def _generate_recommendations(self, data: Dict[str, Any]) -> List[str]:
        """Generate optimization recommendations based on metrics."""
        recommendations = []
        
        # Cache hit rate recommendations
        if data['cache_hit_rate'] < 70:
            recommendations.append(
                f"Low cache hit rate ({data['cache_hit_rate']:.1f}%). "
                "Consider increasing cache TTL or cache size."
            )
        
        # Response time recommendations
        if data['avg_response_time'] > 500:
            recommendations.append(
                f"High average response time ({data['avg_response_time']:.1f}ms). "
                "Consider optimizing slow queries or adding more indexes."
            )
        
        # Slow query recommendations
        if data['slow_queries'] > data['total_queries'] * 0.05:  # More than 5% slow
            recommendations.append(
                f"High number of slow queries ({data['slow_queries']}). "
                "Review query patterns and consider database tuning."
            )
        
        # Data distribution recommendations
        tier1_ratio = data['tier1_records'] / data['total_records'] if data['total_records'] else 0
        if tier1_ratio < 0.05:  # Less than 5% in Tier 1
            recommendations.append(
                "Low Tier 1 data ratio. Consider adjusting tier classification criteria."
            )
        
        if not recommendations:
            recommendations.append("Performance metrics look healthy. No immediate optimizations needed.")
        
        return recommendations
    
