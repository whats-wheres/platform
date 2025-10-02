"""
Management command for monitoring gazetteer usage patterns and analytics.

This command provides comprehensive monitoring and analytics for gazetteer usage,
helping identify popular search patterns, performance trends, and optimization opportunities.

Usage:
    python manage.py monitor_gazetteer_usage --analyze-patterns
    python manage.py monitor_gazetteer_usage --track-performance
    python manage.py monitor_gazetteer_usage --export-analytics
    python manage.py monitor_gazetteer_usage --generate-insights
"""

import csv
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Count, Avg, Max, Min, Q
from django.conf import settings
from django.utils import timezone
from django.core.cache import cache

from datasets.models import GlobalGazetteer
from datasets.models.gazetteer_extensions import (
    SearchPerformanceLog, 
    PopularSearchTerms
)

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Monitor gazetteer usage patterns and generate analytics insights'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--analyze-patterns',
            action='store_true',
            help='Analyze search patterns and popular queries'
        )
        
        parser.add_argument(
            '--track-performance',
            action='store_true',
            help='Track performance metrics and trends'
        )
        
        parser.add_argument(
            '--export-analytics',
            action='store_true',
            help='Export analytics data to files'
        )
        
        parser.add_argument(
            '--generate-insights',
            action='store_true',
            help='Generate actionable insights and recommendations'
        )
        
        parser.add_argument(
            '--update-popular-terms',
            action='store_true',
            help='Update popular search terms from performance logs'
        )
        
        parser.add_argument(
            '--days',
            type=int,
            default=30,
            help='Number of days to analyze (default: 30)'
        )
        
        parser.add_argument(
            '--output-dir',
            type=str,
            default='./gazetteer_analytics',
            help='Directory for analytics exports'
        )
        
        parser.add_argument(
            '--format',
            choices=['json', 'csv', 'both'],
            default='json',
            help='Export format for analytics data'
        )
    
    def handle(self, *args, **options):
        """Main command handler."""
        
        self.stdout.write(
            self.style.SUCCESS('Starting gazetteer usage monitoring...')
        )
        
        self.days = options['days']
        self.output_dir = options['output_dir']
        self.export_format = options['format']
        
        # Check table existence before proceeding
        if not self._check_required_tables():
            raise CommandError(
                "Required monitoring tables do not exist. "
                "Please run migrations: python manage.py migrate datasets"
            )
        
        try:
            if options['update_popular_terms']:
                self._update_popular_search_terms()
            
            if options['analyze_patterns']:
                self._analyze_search_patterns()
            
            if options['track_performance']:
                self._track_performance_metrics()
            
            if options['export_analytics']:
                self._export_analytics_data()
            
            if options['generate_insights']:
                self._generate_usage_insights()
            
            self.stdout.write(
                self.style.SUCCESS('Usage monitoring completed successfully')
            )
            
        except Exception as e:
            logger.error(f"Usage monitoring failed: {e}")
            raise CommandError(f"Usage monitoring failed: {e}")

    
    def _check_required_tables(self) -> bool:
        """Check if required monitoring tables exist."""
        required_tables = [
            'datasets_search_performance_log',
            'datasets_popular_search_terms',
            'datasets_ukgazetteer'  # Main gazetteer table
        ]
        
        missing_tables = []
        
        with connection.cursor() as cursor:
            for table in required_tables:
                try:
                    # Check if table exists by querying information_schema
                    cursor.execute("""
                        SELECT COUNT(*) 
                        FROM information_schema.tables 
                        WHERE table_schema = CURRENT_SCHEMA() 
                        AND table_name = %s
                    """, [table])
                    
                    table_exists = cursor.fetchone()[0] > 0
                    
                    if not table_exists:
                        missing_tables.append(table)
                        
                except Exception as e:
                    # Fallback: try direct table access
                    try:
                        cursor.execute(f"SELECT 1 FROM {table} LIMIT 1")
                    except Exception:
                        missing_tables.append(table)
        
        if missing_tables:
            self.stdout.write(
                self.style.ERROR(
                    f"Missing required tables: {', '.join(missing_tables)}"
                )
            )
            return False
        
        return True
    
    def _update_popular_search_terms(self):
        """Update popular search terms from performance logs."""
        self.stdout.write("Updating popular search terms...")
        
        cutoff_date = timezone.now() - timedelta(days=self.days)
        
        with connection.cursor() as cursor:
            # Aggregate search terms from performance logs
            cursor.execute("""
                SELECT 
                    LOWER(TRIM(query)) as normalized_query,
                    country_code,
                    COUNT(*) as search_count,
                    AVG(response_time_ms) as avg_response_time,
                    MAX(timestamp) as last_searched
                FROM datasets_search_performance_log 
                WHERE timestamp >= %s 
                    AND LENGTH(TRIM(query)) >= 2
                    AND query NOT LIKE '%%test%%'
                    AND query NOT LIKE '%%example%%'
                GROUP BY LOWER(TRIM(query)), country_code
                HAVING COUNT(*) >= 2
                ORDER BY search_count DESC
            """, [cutoff_date])
            
            search_data = cursor.fetchall()
            
            updated_count = 0
            created_count = 0
            
            for query_data in search_data:
                query, country, count, avg_time, last_search = query_data
                
                # Update or create popular search term
                term, created = PopularSearchTerms.objects.get_or_create(
                    query=query,
                    country_code=country or '',
                    defaults={
                        'search_count': count,
                        'avg_response_time_ms': avg_time,
                        'last_searched': last_search
                    }
                )
                
                if not created:
                    term.search_count += count
                    term.avg_response_time_ms = (
                        term.avg_response_time_ms + avg_time
                    ) / 2
                    term.last_searched = max(term.last_searched, last_search)
                    term.save()
                    updated_count += 1
                else:
                    created_count += 1
            
            self.stdout.write(
                f"  Updated {updated_count} terms, created {created_count} new terms"
            )
    
    def _analyze_search_patterns(self):
        """Analyze search patterns and identify trends."""
        self.stdout.write("Analyzing search patterns...")
        
        cutoff_date = timezone.now() - timedelta(days=self.days)
        
        # Popular search terms
        popular_terms = PopularSearchTerms.objects.filter(
            last_searched__gte=cutoff_date
        ).order_by('-search_count')[:20]
        
        self.stdout.write(f"\nTop Search Terms (Last {self.days} days):")
        for i, term in enumerate(popular_terms, 1):
            country_info = f" ({term.country_code})" if term.country_code else ""
            self.stdout.write(
                f"  {i:2d}. '{term.query}'{country_info} - "
                f"{term.search_count:,} searches, {term.avg_response_time_ms:.1f}ms avg"
            )
        
        # Search patterns by country
        country_stats = PopularSearchTerms.objects.filter(
            last_searched__gte=cutoff_date
        ).values('country_code').annotate(
            total_searches=Count('search_count'),
            unique_queries=Count('query'),
            avg_response_time=Avg('avg_response_time_ms')
        ).order_by('-total_searches')[:10]
        
        self.stdout.write(f"\nSearch Activity by Country:")
        for stats in country_stats:
            country = stats['country_code'] or 'Global'
            self.stdout.write(
                f"  {country}: {stats['total_searches']:,} searches, "
                f"{stats['unique_queries']} unique queries, "
                f"{stats['avg_response_time']:.1f}ms avg"
            )
        
        # Search tier analysis
        self._analyze_search_tier_usage(cutoff_date)
        
        # Time-based patterns
        self._analyze_temporal_patterns(cutoff_date)

    def _analyze_search_tier_usage(self, cutoff_date):
        """Analyze usage patterns by search tier."""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    search_tier,
                    COUNT(*) as query_count,
                    AVG(response_time_ms) as avg_response_time,
                    AVG(result_count) as avg_results,
                    COUNT(CASE WHEN cache_hit THEN 1 END) * 100.0 / COUNT(*) as cache_hit_rate
                FROM datasets_search_performance_log 
                WHERE timestamp >= %s
                GROUP BY search_tier
                ORDER BY search_tier
            """, [cutoff_date])
            
            tier_stats = cursor.fetchall()
            
            if tier_stats:
                self.stdout.write(f"\nSearch Tier Usage:")
                for stats in tier_stats:
                    tier, count, avg_time, avg_results, cache_rate = stats
                    self.stdout.write(
                        f"  Tier {tier}: {count:,} queries, {avg_time:.1f}ms avg, "
                        f"{avg_results:.1f} results avg, {cache_rate:.1f}% cache hit"
                    )

    def _analyze_temporal_patterns(self, cutoff_date):
        """Analyze temporal usage patterns."""
        with connection.cursor() as cursor:
            # Hourly patterns
            cursor.execute("""
                SELECT 
                    EXTRACT(hour FROM timestamp) as hour,
                    COUNT(*) as query_count,
                    AVG(response_time_ms) as avg_response_time
                FROM datasets_search_performance_log 
                WHERE timestamp >= %s
                GROUP BY EXTRACT(hour FROM timestamp)
                ORDER BY hour
            """, [cutoff_date])
            
            hourly_stats = cursor.fetchall()
            
            if hourly_stats:
                self.stdout.write(f"\nHourly Usage Patterns:")
                peak_hour = max(hourly_stats, key=lambda x: x[1])
                self.stdout.write(
                    f"  Peak hour: {int(peak_hour[0]):02d}:00 "
                    f"({peak_hour[1]:,} queries, {peak_hour[2]:.1f}ms avg)"
                )
                
                # Show top 5 busiest hours
                top_hours = sorted(hourly_stats, key=lambda x: x[1], reverse=True)[:5]
                self.stdout.write("  Busiest hours:")
                for hour_data in top_hours:
                    hour, count, avg_time = hour_data
                    self.stdout.write(
                        f"    {int(hour):02d}:00 - {count:,} queries ({avg_time:.1f}ms avg)"
                    )

    def _track_performance_metrics(self):
        """Track performance metrics and trends."""
        self.stdout.write("Tracking performance metrics...")
        
        cutoff_date = timezone.now() - timedelta(days=self.days)
        
        with connection.cursor() as cursor:
            # Overall performance trends
            cursor.execute("""
                SELECT 
                    DATE(timestamp) as date,
                    COUNT(*) as total_queries,
                    AVG(response_time_ms) as avg_response_time,
                    MAX(response_time_ms) as max_response_time,
                    COUNT(CASE WHEN response_time_ms > 1000 THEN 1 END) as slow_queries,
                    COUNT(CASE WHEN cache_hit THEN 1 END) * 100.0 / COUNT(*) as cache_hit_rate
                FROM datasets_search_performance_log 
                WHERE timestamp >= %s
                GROUP BY DATE(timestamp)
                ORDER BY date DESC
                LIMIT 7
            """, [cutoff_date])
            
            daily_stats = cursor.fetchall()
            
            if daily_stats:
                self.stdout.write(f"\nDaily Performance Trends (Last 7 days):")
                self.stdout.write(
                    "  Date       | Queries | Avg Time | Max Time | Slow | Cache Hit%"
                )
                self.stdout.write("  " + "-" * 65)
                
                for stats in daily_stats:
                    date, queries, avg_time, max_time, slow, cache_rate = stats
                    self.stdout.write(
                        f"  {date} | {queries:7,} | {avg_time:8.1f} | "
                        f"{max_time:8.1f} | {slow:4} | {cache_rate:9.1f}%"
                    )
                
                # Performance trends
                if len(daily_stats) >= 2:
                    recent_avg = daily_stats[0][2]  # Most recent day
                    older_avg = daily_stats[-1][2]   # Oldest day
                    trend = ((recent_avg - older_avg) / older_avg) * 100
                    
                    if abs(trend) > 5:  # Significant change
                        trend_word = "improved" if trend < 0 else "degraded"
                        self.stdout.write(
                            f"\n  Performance has {trend_word} by {abs(trend):.1f}% "
                            f"over the past week"
                        )

    def _export_analytics_data(self):
        """Export analytics data to files."""
        self.stdout.write(f"Exporting analytics data to {self.output_dir}...")
        
        import os
        os.makedirs(self.output_dir, exist_ok=True)
        
        cutoff_date = timezone.now() - timedelta(days=self.days)
        
        # Export popular search terms
        popular_terms_data = list(
            PopularSearchTerms.objects.filter(
                last_searched__gte=cutoff_date
            ).order_by('-search_count').values()
        )
        
        self._export_data('popular_search_terms', popular_terms_data)
        
        # Export performance metrics
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    query,
                    country_code,
                    search_tier,
                    response_time_ms,
                    result_count,
                    cache_hit,
                    timestamp
                FROM datasets_search_performance_log 
                WHERE timestamp >= %s
                ORDER BY timestamp DESC
            """, [cutoff_date])
            
            performance_data = [
                {
                    'query': row[0],
                    'country_code': row[1],
                    'search_tier': row[2],
                    'response_time_ms': row[3],
                    'result_count': row[4],
                    'cache_hit': row[5],
                    'timestamp': row[6].isoformat()
                }
                for row in cursor.fetchall()
            ]
            
            self._export_data('performance_logs', performance_data)
        
        self.stdout.write(f"  Exported analytics data to {self.output_dir}")

    def _export_data(self, filename: str, data: List[Dict]):
        """Export data in the specified format(s)."""
        if not data:
            return
        
        base_path = f"{self.output_dir}/{filename}"
        
        if self.export_format in ['json', 'both']:
            json_path = f"{base_path}.json"
            with open(json_path, 'w') as f:
                json.dump(data, f, indent=2, default=str)
        
        if self.export_format in ['csv', 'both']:
            csv_path = f"{base_path}.csv"
            with open(csv_path, 'w', newline='') as f:
                if data:
                    writer = csv.DictWriter(f, fieldnames=data[0].keys())
                    writer.writeheader()
                    writer.writerows(data)

    def _generate_usage_insights(self):
        """Generate actionable insights from usage data."""
        self.stdout.write("Generating usage insights...")
        
        cutoff_date = timezone.now() - timedelta(days=self.days)
        insights = []
        
        # Popular terms that could benefit from caching
        slow_popular_terms = PopularSearchTerms.objects.filter(
            last_searched__gte=cutoff_date,
            search_count__gte=10,
            avg_response_time_ms__gt=500
        ).order_by('-search_count')[:5]
        
        if slow_popular_terms.exists():
            insights.append(
                f"High-volume slow queries detected: "
                f"{', '.join([f'{term.query}' for term in slow_popular_terms[:3]])}. "
                "Consider pre-caching these results or optimizing their queries."
            )
        
        # Tier usage imbalance
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    search_tier,
                    COUNT(*) as query_count,
                    AVG(response_time_ms) as avg_time
                FROM datasets_search_performance_log 
                WHERE timestamp >= %s
                GROUP BY search_tier
            """, [cutoff_date])
            
            tier_usage = {row[0]: (row[1], row[2]) for row in cursor.fetchall()}
            
            if tier_usage:
                total_queries = sum(count for count, _ in tier_usage.values())
                tier3_ratio = tier_usage.get(3, (0, 0))[0] / total_queries if total_queries > 0 else 0
                
                if tier3_ratio > 0.3:  # More than 30% Tier 3 usage
                    insights.append(
                        f"High Tier 3 usage ({tier3_ratio*100:.1f}% of queries). "
                        "Consider improving Tier 1/2 coverage or query patterns."
                    )
        
        # Cache performance insights
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    AVG(CASE WHEN cache_hit THEN 1.0 ELSE 0.0 END) * 100 as cache_hit_rate,
                    AVG(CASE WHEN cache_hit THEN response_time_ms END) as cached_avg_time,
                    AVG(CASE WHEN NOT cache_hit THEN response_time_ms END) as uncached_avg_time
                FROM datasets_search_performance_log 
                WHERE timestamp >= %s
            """, [cutoff_date])
            
            cache_stats = cursor.fetchone()
            
            if cache_stats and cache_stats[0] is not None:
                cache_hit_rate, cached_time, uncached_time = cache_stats
                
                if cache_hit_rate < 60:
                    insights.append(
                        f"Low cache hit rate ({cache_hit_rate:.1f}%). "
                        "Consider increasing cache TTL or reviewing cache strategy."
                    )
                
                if cached_time and uncached_time and uncached_time > cached_time * 5:
                    insights.append(
                        f"Cache provides significant performance benefit "
                        f"({uncached_time/cached_time:.1f}x faster when cached). "
                        "Consider expanding cache coverage."
                    )
        
        # Geographic usage patterns
        country_diversity = PopularSearchTerms.objects.filter(
            last_searched__gte=cutoff_date
        ).values('country_code').distinct().count()
        
        if country_diversity > 20:
            insights.append(
                f"High geographic diversity ({country_diversity} countries). "
                "Consider implementing country-specific optimizations or CDN."
            )
        
        # Output insights
        if insights:
            self.stdout.write(f"\nActionable Insights:")
            for i, insight in enumerate(insights, 1):
                self.stdout.write(f"  {i}. {insight}")
        else:
            insights.append("Usage patterns appear healthy. Continue monitoring for trends.")
            self.stdout.write(f"\nInsights: {insights[0]}")
        
        # Cache insights for future reference
        cache_key = f"gazetteer_usage_insights_{timezone.now().date()}"
        cache.set(cache_key, insights, 86400)  # Cache for 24 hours
