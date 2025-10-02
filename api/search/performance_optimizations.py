"""
Performance optimizations for hybrid search functionality.

Key optimization areas:
1. Database query optimization with proper indexes
2. Caching for geocoding results
3. Query result pagination and limiting
4. Connection pooling and timeout management
5. Search result caching

This file contains optimization strategies that can be applied to search_views.py
"""

from django.core.cache import cache
from django.db import connection
from django.conf import settings
import hashlib
import logging
import time

logger = logging.getLogger(__name__)

class SearchPerformanceOptimizer:
    """Performance optimization utilities for hybrid search"""

    # Cache configuration
    GEOCODING_CACHE_TTL = 3600  # 1 hour
    SEARCH_CACHE_TTL = 300      # 5 minutes
    FACETS_CACHE_TTL = 600      # 10 minutes

    @staticmethod
    def get_cache_key(prefix, query, params=None):
        """Generate consistent cache keys for search results"""
        key_data = f"{prefix}:{query}"
        if params:
            sorted_params = sorted(params.items()) if isinstance(params, dict) else sorted(params)
            key_data += f":{str(sorted_params)}"

        # Use hash for consistent length keys
        return hashlib.md5(key_data.encode()).hexdigest()[:32]

    @staticmethod
    def cache_geocoding_result(query, result):
        """Cache geocoding results to avoid repeated API calls"""
        if not result:
            return

        cache_key = SearchPerformanceOptimizer.get_cache_key('geocoding', query.lower().strip())
        cache.set(cache_key, result, SearchPerformanceOptimizer.GEOCODING_CACHE_TTL)
        logger.debug(f"Cached geocoding result for: {query}")

    @staticmethod
    def get_cached_geocoding_result(query):
        """Retrieve cached geocoding results"""
        cache_key = SearchPerformanceOptimizer.get_cache_key('geocoding', query.lower().strip())
        result = cache.get(cache_key)
        if result:
            logger.debug(f"Using cached geocoding result for: {query}")
        return result

    @staticmethod
    def cache_search_results(query, params, results, search_type='hybrid'):
        """Cache search results for repeated queries"""
        cache_key = SearchPerformanceOptimizer.get_cache_key(f'search_{search_type}', query, params)

        # Only cache if we have results and they're not too large
        if results and len(str(results)) < 100000:  # 100KB limit
            cache.set(cache_key, results, SearchPerformanceOptimizer.SEARCH_CACHE_TTL)
            logger.debug(f"Cached {search_type} search results for: {query}")

    @staticmethod
    def get_cached_search_results(query, params, search_type='hybrid'):
        """Retrieve cached search results"""
        cache_key = SearchPerformanceOptimizer.get_cache_key(f'search_{search_type}', query, params)
        result = cache.get(cache_key)
        if result:
            logger.debug(f"Using cached {search_type} search results for: {query}")
        return result

    @staticmethod
    def optimize_queryset_for_count(queryset):
        """Optimize queryset for count operations"""
        # Use exists() for boolean checks instead of count() > 0
        # Use only() to limit fields for count queries
        return queryset.only('id')

    @staticmethod
    def optimize_queryset_for_preview(queryset, limit=5):
        """Optimize queryset for preview/alternative results"""
        # Limit fields for preview results
        return queryset.only(
            'id', 'title', 'description', 'coverage_area', 'data_type', 'source'
        ).select_related('data_source')[:limit]

    @staticmethod
    def log_slow_query(query_type, query, duration_ms, threshold_ms=1000):
        """Log slow queries for monitoring"""
        if duration_ms > threshold_ms:
            logger.warning(
                f"Slow {query_type} query detected: '{query}' took {duration_ms}ms "
                f"(threshold: {threshold_ms}ms)"
            )

    @staticmethod
    def get_database_performance_stats():
        """Get database performance statistics"""
        with connection.cursor() as cursor:
            # Get query count and time
            queries = connection.queries
            total_time = sum(float(query.get('time', 0)) for query in queries)

            return {
                'query_count': len(queries),
                'total_time_ms': round(total_time * 1000, 2),
                'avg_time_ms': round((total_time * 1000) / len(queries), 2) if queries else 0
            }


class HybridSearchOptimizations:
    """Specific optimizations for hybrid search methods"""

    @staticmethod
    def optimize_text_search(queryset, query):
        """Optimize text search query performance"""
        # Use full-text search indexes if available
        # PostgreSQL: Use GIN indexes on tsvector fields
        # For now, optimize by limiting search fields and using indexes

        return queryset.filter(
            # Prioritize indexed fields
            title__icontains=query
        ).union(
            queryset.filter(description__icontains=query)
        ).union(
            queryset.filter(tags__name__icontains=query)
        ).distinct()

    @staticmethod
    def optimize_location_search(queryset, lat, lon, buffer_degrees):
        """Optimize location-based search with spatial indexes"""
        from django.contrib.gis.geos import Polygon

        # Create optimized bounding box
        west = max(-180, lon - buffer_degrees)
        east = min(180, lon + buffer_degrees)
        south = max(-90, lat - buffer_degrees)
        north = min(90, lat + buffer_degrees)

        # Use spatial indexes (ensure PostGIS spatial indexes are created)
        bbox_polygon = Polygon.from_bbox((west, south, east, north))

        # Optimize with spatial index hint and limit early
        return queryset.filter(
            coverage__geometry__intersects=bbox_polygon
        ).select_related('data_source').prefetch_related('endpoints')

    @staticmethod
    def optimize_parallel_execution(query, request, timeout=3.0):
        """Optimize parallel search execution with better resource management"""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        import threading

        # Use thread-local storage for database connections
        thread_local = threading.local()

        def get_thread_connection():
            if not hasattr(thread_local, 'connection'):
                from django.db import connections
                thread_local.connection = connections['default']
            return thread_local.connection

        # Reduced timeout for better responsiveness
        return {
            'max_workers': 2,  # Limit to avoid overwhelming database
            'timeout': timeout,
            'thread_local': thread_local
        }


class SearchResultsOptimizer:
    """Optimize search results processing and serialization"""

    @staticmethod
    def optimize_serialization(queryset, serializer_class, limit=20):
        """Optimize result serialization with pagination"""
        # Apply limit early to reduce memory usage
        limited_queryset = queryset[:limit]

        # Use select_related and prefetch_related to avoid N+1 queries
        optimized_queryset = limited_queryset.select_related(
            'data_source'
        ).prefetch_related(
            'endpoints',
            'tags',
            'coverage'
        )

        return serializer_class(optimized_queryset, many=True)

    @staticmethod
    def optimize_facets_calculation(queryset):
        """Optimize facets calculation with aggregation"""
        from django.db.models import Count

        # Use database aggregation instead of Python loops
        facets = {
            'data_types': list(queryset.values('data_type').annotate(
                count=Count('data_type')
            ).order_by('-count')),
            'sources': list(queryset.values('data_source__name').annotate(
                count=Count('data_source__name')
            ).order_by('-count')),
            'formats': list(queryset.values('file_format').annotate(
                count=Count('file_format')
            ).order_by('-count'))
        }

        return facets

    @staticmethod
    def optimize_confidence_scoring(results, query_characteristics):
        """Optimize confidence scoring calculation"""
        # Pre-calculate common values to avoid repeated computation
        total_results = len(results)
        if total_results == 0:
            return 0.0

        # Use vectorized operations where possible
        base_score = 0.5

        # Location terms boost
        if query_characteristics.get('contains_location_terms'):
            base_score += 0.2

        # Technical terms boost
        tech_terms = query_characteristics.get('technical_terms_count', 0)
        base_score += min(0.2, tech_terms * 0.05)

        # Results count factor
        results_factor = min(1.0, total_results / 10.0)

        return min(1.0, base_score * results_factor)


# Database optimization suggestions for deployment
DATABASE_OPTIMIZATIONS = """
-- PostgreSQL database optimizations for hybrid search

-- 1. Create indexes for text search
CREATE INDEX CONCURRENTLY idx_dataset_title_gin ON datasets_dataset USING gin(to_tsvector('english', title));
CREATE INDEX CONCURRENTLY idx_dataset_description_gin ON datasets_dataset USING gin(to_tsvector('english', description));
CREATE INDEX CONCURRENTLY idx_dataset_tags_name ON datasets_tag USING btree(name);

-- 2. Create spatial indexes for location search
CREATE INDEX CONCURRENTLY idx_dataset_coverage_geom ON datasets_coverage USING gist(geometry);

-- 3. Create composite indexes for common filters
CREATE INDEX CONCURRENTLY idx_dataset_public_active ON datasets_dataset(is_public, is_active) WHERE is_public = true AND is_active = true;
CREATE INDEX CONCURRENTLY idx_dataset_data_type ON datasets_dataset(data_type) WHERE is_public = true AND is_active = true;

-- 4. Create indexes for foreign key relationships
CREATE INDEX CONCURRENTLY idx_dataset_data_source ON datasets_dataset(data_source_id);

-- 5. Update table statistics for better query planning
ANALYZE datasets_dataset;
ANALYZE datasets_coverage;
ANALYZE datasets_tag;
"""

# Redis caching configuration for production
REDIS_CACHE_CONFIG = """
# Redis configuration for search result caching

CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/1',
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 20,
                'retry_on_timeout': True,
            }
        },
        'KEY_PREFIX': 'hybrid_search',
        'TIMEOUT': 300,  # 5 minutes default
    }
}
"""