"""
Performance monitoring utilities for hybrid search functionality.

This module provides tools to monitor and log search performance metrics.
"""

import time
import logging
from django.conf import settings
from django.core.cache import cache
from functools import wraps
from collections import defaultdict
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class SearchPerformanceMonitor:
    """Monitor and track search performance metrics"""

    def __init__(self):
        self.metrics = defaultdict(list)
        self.slow_query_threshold = getattr(settings, 'SEARCH_SLOW_QUERY_THRESHOLD_MS', 1000)

    def record_search_timing(self, search_type, query, duration_ms, result_count=0):
        """Record timing metrics for search operations"""
        metric_key = f"{search_type}_search_timing"

        # Store metric in cache for dashboard access
        cache_key = f"search_metrics:{search_type}:{int(time.time())}"
        cache.set(cache_key, {
            'query': query[:100],  # Truncate long queries
            'duration_ms': duration_ms,
            'result_count': result_count,
            'timestamp': datetime.now().isoformat()
        }, timeout=3600)  # Keep for 1 hour

        # Log slow queries
        if duration_ms > self.slow_query_threshold:
            logger.warning(
                f"Slow {search_type} search detected",
                extra={
                    'query': query,
                    'duration_ms': duration_ms,
                    'result_count': result_count,
                    'search_type': search_type
                }
            )

        # Store in memory for immediate analysis
        self.metrics[metric_key].append({
            'duration_ms': duration_ms,
            'result_count': result_count,
            'timestamp': time.time()
        })

        # Keep only last 100 metrics per type to prevent memory growth
        if len(self.metrics[metric_key]) > 100:
            self.metrics[metric_key] = self.metrics[metric_key][-100:]

    def get_performance_summary(self, search_type=None, hours=1):
        """Get performance summary for the specified time period"""
        cutoff_time = time.time() - (hours * 3600)
        summary = {}

        metric_types = [search_type] if search_type else ['hybrid', 'text', 'location']

        for metric_type in metric_types:
            metric_key = f"{metric_type}_search_timing"
            recent_metrics = [
                m for m in self.metrics[metric_key]
                if m['timestamp'] > cutoff_time
            ]

            if recent_metrics:
                durations = [m['duration_ms'] for m in recent_metrics]
                result_counts = [m['result_count'] for m in recent_metrics]

                summary[metric_type] = {
                    'total_searches': len(recent_metrics),
                    'avg_duration_ms': round(sum(durations) / len(durations), 2),
                    'max_duration_ms': max(durations),
                    'min_duration_ms': min(durations),
                    'avg_results': round(sum(result_counts) / len(result_counts), 2),
                    'slow_query_count': len([d for d in durations if d > self.slow_query_threshold])
                }
            else:
                summary[metric_type] = {
                    'total_searches': 0,
                    'avg_duration_ms': 0,
                    'max_duration_ms': 0,
                    'min_duration_ms': 0,
                    'avg_results': 0,
                    'slow_query_count': 0
                }

        return summary

    def get_cached_metrics(self, hours=1):
        """Retrieve cached metrics from Redis/cache backend"""
        cutoff_time = int(time.time()) - (hours * 3600)
        all_metrics = []

        # This is a simplified approach - in production, use proper cache key patterns
        for search_type in ['hybrid', 'text', 'location']:
            pattern = f"search_metrics:{search_type}:*"
            # Note: This would need proper cache key scanning in production
            # For now, we'll use the in-memory metrics

        return self.get_performance_summary(hours=hours)


def monitor_search_performance(search_type):
    """Decorator to monitor search method performance"""
    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            start_time = time.time()

            try:
                result = func(self, *args, **kwargs)
                duration_ms = round((time.time() - start_time) * 1000, 2)

                # Extract result count from the result
                result_count = 0
                if isinstance(result, dict):
                    if 'total_count' in result:
                        result_count = result['total_count']
                    elif 'count' in result:
                        result_count = result['count']
                    elif 'results' in result:
                        result_count = len(result['results'])

                # Get query from args (assuming first arg after self is query)
                query = args[0] if args else 'unknown'

                # Record timing
                if not hasattr(self, '_performance_monitor'):
                    self._performance_monitor = SearchPerformanceMonitor()

                self._performance_monitor.record_search_timing(
                    search_type, query, duration_ms, result_count
                )

                return result

            except Exception as e:
                duration_ms = round((time.time() - start_time) * 1000, 2)
                logger.error(
                    f"{search_type} search failed after {duration_ms}ms",
                    extra={
                        'query': args[0] if args else 'unknown',
                        'error': str(e),
                        'search_type': search_type
                    }
                )
                raise

        return wrapper
    return decorator


class DatabaseQueryOptimizer:
    """Utilities for database query optimization"""

    @staticmethod
    def log_database_queries(func_name):
        """Log database queries for analysis"""
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                if settings.DEBUG:
                    from django.db import connection
                    initial_query_count = len(connection.queries)

                result = func(*args, **kwargs)

                if settings.DEBUG:
                    query_count = len(connection.queries) - initial_query_count
                    if query_count > 10:  # Log if too many queries
                        logger.warning(
                            f"{func_name} executed {query_count} database queries",
                            extra={'function': func_name, 'query_count': query_count}
                        )

                return result
            return wrapper
        return decorator

    @staticmethod
    def get_query_analysis():
        """Get analysis of recent database queries"""
        if not settings.DEBUG:
            return {'error': 'Query analysis only available in DEBUG mode'}

        from django.db import connection
        queries = connection.queries[-20:]  # Last 20 queries

        analysis = {
            'total_queries': len(queries),
            'total_time': sum(float(q.get('time', 0)) for q in queries),
            'slow_queries': [q for q in queries if float(q.get('time', 0)) > 0.1],
            'common_patterns': {}
        }

        # Analyze query patterns
        for query in queries:
            sql = query.get('sql', '').lower()
            if 'select' in sql:
                if 'join' in sql:
                    analysis['common_patterns']['joins'] = analysis['common_patterns'].get('joins', 0) + 1
                if 'where' in sql:
                    analysis['common_patterns']['filters'] = analysis['common_patterns'].get('filters', 0) + 1
                if 'order by' in sql:
                    analysis['common_patterns']['ordering'] = analysis['common_patterns'].get('ordering', 0) + 1

        return analysis


# Global performance monitor instance
performance_monitor = SearchPerformanceMonitor()

# Utility functions for easy access
def record_search_performance(search_type, query, duration_ms, result_count=0):
    """Record search performance metrics"""
    performance_monitor.record_search_timing(search_type, query, duration_ms, result_count)

def get_search_performance_summary(hours=1):
    """Get search performance summary"""
    return performance_monitor.get_performance_summary(hours=hours)

def log_slow_search(search_type, query, duration_ms):
    """Log slow search queries"""
    logger.warning(f"Slow {search_type} search: '{query}' took {duration_ms}ms")