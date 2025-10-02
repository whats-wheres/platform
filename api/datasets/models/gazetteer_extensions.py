"""
Model extensions and managers for tiered search functionality.

This module provides custom QuerySet and Manager classes for optimized
gazetteer searches with tiered performance architecture.
"""

import logging
from typing import Optional, List, Union
from django.db import models
from django.contrib.gis.db import models as gis_models
from django.contrib.gis.measure import Distance
from django.contrib.gis.geos import Point, Polygon
from django.contrib.gis.db.models.functions import Distance as GISDistance
from django.core.cache import cache
from django.conf import settings

logger = logging.getLogger(__name__)


class GazetteerQuerySet(models.QuerySet):
    """Custom QuerySet for tiered gazetteer searches."""
    
    def tier1_geocoding(self):
        """
        Fast method returning only Tier 1 features for geocoding.
        Major cities, capitals, major airports (~500k records).
        """
        return self.filter(search_tier=1).order_by('-importance', '-population')
    
    def populated_places(self, include_tier3=False):
        """
        Method returning populated places (Tier 1 + 2, optionally 3).
        
        Args:
            include_tier3: Whether to include Tier 3 populated places
        """
        if include_tier3:
            return self.filter(feature_class='P').order_by('-importance', '-population')
        else:
            return self.filter(feature_class='P', search_tier__lte=2).order_by('-importance', '-population')
    
    def by_feature_class(self, feature_classes: Union[str, List[str]]):
        """
        Filter by specific feature classes (P, A, H, T, etc.).
        
        Args:
            feature_classes: Single class or list of classes
        """
        if isinstance(feature_classes, str):
            feature_classes = [feature_classes]
        return self.filter(feature_class__in=feature_classes)
    
    def within_bounds(self, bbox: List[float], buffer_km: float = 0):
        """
        Efficient geographic bounding box queries.
        
        Args:
            bbox: [west, south, east, north] coordinates
            buffer_km: Additional buffer in kilometers
        """
        if len(bbox) != 4:
            return self.none()
        
        west, south, east, north = bbox
        
        # Create polygon from bbox
        polygon = Polygon.from_bbox((west, south, east, north))
        
        if buffer_km > 0:
            # Add buffer
            query = self.filter(coordinates__dwithin=(polygon, Distance(km=buffer_km)))
        else:
            query = self.filter(coordinates__within=polygon)
        
        return query.order_by('-importance')
    
    def search_with_fallback(self, query: str, country_code: str = None, 
                           max_results: int = 10, enable_fuzzy: bool = True):
        """
        Cascading search from Tier 1 to Tier 3 with configurable fuzzy search guards.
        
        Args:
            query: Search query
            country_code: Optional country filter
            max_results: Maximum results per tier
            enable_fuzzy: Enable fuzzy matching
        """
        from django.conf import settings
        
        query_lower = query.lower()
        results = []
        
        # Check fuzzy search guards
        fuzzy_enabled = (
            enable_fuzzy and 
            getattr(settings, 'GAZETTEER_FUZZY_SEARCH_ENABLED', True) and
            len(query) >= getattr(settings, 'GAZETTEER_FUZZY_SEARCH_MIN_QUERY_LENGTH', 3)
        )
        
        # Limit max_results based on fuzzy search limits
        if fuzzy_enabled:
            max_results = min(max_results, getattr(settings, 'GAZETTEER_FUZZY_SEARCH_MAX_RESULTS', 50))
        
        # Build base query
        base_query = self.all()
        if country_code:
            base_query = base_query.filter(country_code=country_code.upper())
        
        # Tier 1: Exact match on major cities
        tier1_results = list(
            base_query.filter(search_tier=1, name_lower=query_lower)
            .order_by('-importance')[:max_results]
        )
        results.extend(tier1_results)
        
        if len(results) >= max_results:
            return results[:max_results]
        
        # Tier 2: Starts with match on populated places
        remaining = max_results - len(results)
        tier2_results = list(
            base_query.filter(search_tier__lte=2, name_lower__startswith=query_lower)
            .exclude(id__in=[r.id for r in results])
            .order_by('-importance')[:remaining]
        )
        results.extend(tier2_results)
        
        if len(results) >= max_results or not fuzzy_enabled:
            return results[:max_results]
        
        # Tier 3: Fuzzy match on all features with timeout protection
        remaining = max_results - len(results)
        if fuzzy_enabled:
            import time
            start_time = time.time()
            timeout_ms = getattr(settings, 'GAZETTEER_FUZZY_SEARCH_TIMEOUT_MS', 2000)
            
            tier3_results = list(
                base_query.filter(name_lower__icontains=query_lower)
                .exclude(id__in=[r.id for r in results])
                .order_by('-search_tier', '-importance')[:remaining]
            )
            
            # Log if fuzzy search took too long
            search_time_ms = (time.time() - start_time) * 1000
            if search_time_ms > timeout_ms:
                logger.warning(f"Fuzzy search for '{query}' took {search_time_ms:.1f}ms (timeout: {timeout_ms}ms)")
            
            results.extend(tier3_results)
        
        return results[:max_results]
    
    def natural_features(self, feature_types: List[str] = None):
        """Filter natural features (mountains, lakes, rivers, etc.)."""
        base_query = self.filter(feature_class__in=['H', 'T', 'V'])  # Hydrographic, Topographic, Vegetation
        
        if feature_types:
            base_query = base_query.filter(place_type__in=feature_types)
        
        return base_query.order_by('-importance', '-elevation')
    
    def infrastructure(self, infrastructure_types: List[str] = None):
        """Filter infrastructure features (airports, stations, schools, etc.)."""
        base_query = self.filter(feature_class__in=['S', 'R'])  # Spot features, Roads/Railways
        
        if infrastructure_types:
            base_query = base_query.filter(place_type__in=infrastructure_types)
        
        return base_query.order_by('-importance')
    
    def administrative(self, admin_levels: List[str] = None):
        """Filter administrative boundaries and divisions."""
        base_query = self.filter(feature_class='A')
        
        if admin_levels:
            # Map admin levels to feature codes
            feature_codes = []
            for level in admin_levels:
                if level == '1':
                    feature_codes.append('ADM1')
                elif level == '2':
                    feature_codes.append('ADM2')
                elif level == '3':
                    feature_codes.append('ADM3')
                elif level == 'country':
                    feature_codes.extend(['PCL', 'PCLI'])
            
            if feature_codes:
                base_query = base_query.filter(feature_code__in=feature_codes)
        
        return base_query.order_by('country_code', 'feature_code', '-importance')
    
    def high_confidence(self, min_confidence: float = 0.8):
        """Filter by confidence score."""
        return self.filter(confidence_score__gte=min_confidence)
    
    def major_cities(self, min_population: int = 50000):
        """Filter major cities by population."""
        return self.filter(
            feature_class='P',
            population__gte=min_population
        ).order_by('-population')
    
    def near_point(self, point: Point, radius_km: float = 10):
        """Find features near a specific point."""
        return self.filter(
            coordinates__dwithin=(point, Distance(km=radius_km))
        ).annotate(
            distance=GISDistance('coordinates', point)
        ).order_by('distance')


class GazetteerManager(models.Manager):
    """Custom Manager for performance-optimized gazetteer operations."""
    
    def get_queryset(self):
        """Override to use custom QuerySet."""
        return GazetteerQuerySet(self.model, using=self._db)

    def __init__(self):
        super().__init__()
        self.cache_manager = UnifiedCacheManager()
    
    def fast_geocode(self, query: str, country_code: str = None, max_results: int = 5):
        """
        Optimized method for common geocoding queries.
        Uses Tier 1 only for maximum performance.
        """
        def _execute_fast_geocode():
            # Query Tier 1 only
            base_query = self.get_queryset().tier1_geocoding()
            
            if country_code:
                base_query = base_query.filter(country_code=country_code.upper())
            
            query_lower = query.lower()
            
            # Try exact match first
            results = list(base_query.filter(name_lower=query_lower)[:max_results])
            
            # If no exact match, try starts with
            if not results:
                results = list(base_query.filter(name_lower__startswith=query_lower)[:max_results])
            
            return results
        
        return self.cache_manager.execute_with_cache_and_logging(
            _execute_fast_geocode,
            'fast_geocode',
            tier=1,
            query=query,
            country_code=country_code,
            max_results=max_results
        )
    
    def comprehensive_search(self, query: str, country_code: str = None, 
                           feature_classes: List[str] = None, max_results: int = 20):
        """
        Method for full-feature searches across all tiers.
        
        Args:
            query: Search query
            country_code: Optional country filter
            feature_classes: Optional feature class filter
            max_results: Maximum number of results
        """
        def _execute_comprehensive_search(*args, **kwargs):
            base_query = self.get_queryset()

            if country_code:
                base_query = base_query.filter(country_code=country_code.upper())

            if feature_classes:
                base_query = base_query.by_feature_class(feature_classes)

            # Use cascading search - fix parameter passing
            return base_query.search_with_fallback(
                query, country_code, max_results, enable_fuzzy=True
            )
        
        return self.cache_manager.execute_with_cache_and_logging(
            _execute_comprehensive_search,
            'comprehensive_search',
            tier=3,
            query=query,
            country_code=country_code,
            feature_classes=feature_classes,
            max_results=max_results
        )
    
    def popular_places(self, limit: int = 100):
        """
        Pre-filtered popular destinations.
        Uses materialized view if available.
        """
        try:
            # Try to use materialized view
            from django.db import connection
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id FROM gazetteer_popular_destinations_view 
                    ORDER BY importance DESC, population DESC 
                    LIMIT %s
                """, [limit])
                ids = [row[0] for row in cursor.fetchall()]
                
                if ids:
                    # Preserve order
                    preserved_order = models.Case(
                        *[models.When(pk=pk, then=models.Value(pos)) for pos, pk in enumerate(ids)]
                    )
                    return self.filter(id__in=ids).order_by(preserved_order)
        except Exception as e:
            logger.warning(f"Could not use materialized view: {e}")
        
        # Fallback to regular query
        queryset = self.get_queryset().filter(
            search_tier__lte=2,
        ).filter(
            models.Q(population__gte=100000) |
            models.Q(feature_code__in=['PPLC', 'PPLA', 'AIRP']) |
            models.Q(place_type__in=['airport', 'university', 'hospital'])
        ).order_by('-importance', '-population')
        
        return queryset[:limit]
    
    def by_search_tier(self, tier: int):
        """Filter by specific search tier."""
        return self.get_queryset().filter(search_tier=tier)
    
    def tier1_only(self):
        """Alias for Tier 1 geocoding."""
        return self.get_queryset().tier1_geocoding()
    
    def populated_only(self, include_tier3: bool = False):
        """Alias for populated places."""
        return self.get_queryset().populated_places(include_tier3)


class UnifiedCacheManager:
    """Unified cache manager for consistent caching and performance logging across all search methods."""
    
    def __init__(self, cache_prefix='gazetteer'):
        self.cache_prefix = cache_prefix
    
    def get_cache_key(self, method: str, *args, **kwargs) -> str:
        """Generate consistent cache key for method and arguments."""
        import hashlib
        key_data = f"{method}:{args}:{sorted(kwargs.items())}"
        hash_obj = hashlib.md5(key_data.encode())
        return f"{self.cache_prefix}:{hash_obj.hexdigest()}"
    
    def get_cache_ttl(self, tier: int) -> int:
        """Get cache TTL based on search tier with settings fallbacks."""
        tier_ttl_map = {
            1: getattr(settings, 'GAZETTEER_TIER1_CACHE_TTL', 3600),  # 1 hour
            2: getattr(settings, 'GAZETTEER_TIER2_CACHE_TTL', 1800),  # 30 minutes  
            3: getattr(settings, 'GAZETTEER_TIER3_CACHE_TTL', 900)    # 15 minutes
        }
        return tier_ttl_map.get(tier, 900)
    
    def execute_with_cache_and_logging(self, method_callable, method_name: str, 
                                     tier: int, query: str = None, 
                                     country_code: str = None, 
                                     feature_classes: List[str] = None,
                                     *args, **kwargs):
        """
        Execute method with unified caching and performance logging.
        
        Args:
            method_callable: The actual method to execute
            method_name: Name of the method for cache key generation
            tier: Search tier for cache TTL determination
            query: Search query for logging
            country_code: Country filter for logging
            feature_classes: Feature classes for logging
            *args, **kwargs: Additional arguments for the method
        
        Returns:
            Method execution results with caching and logging
        """
        import time
        
        cache_key = self.get_cache_key(method_name, *args, **kwargs)
        ttl = self.get_cache_ttl(tier)
        
        # Track timing
        start_time = time.time()
        cache_hit = False
        
        # Try cache first
        cached_result = cache.get(cache_key)
        if cached_result is not None:
            cache_hit = True
            result = cached_result
        else:
            # Execute method
            result = method_callable(*args, **kwargs)
            
            # Cache result if caching is enabled
            if getattr(settings, 'GAZETTEER_CACHE_ENABLED', True):
                cache.set(cache_key, result, ttl)
        
        # Calculate response time
        response_time_ms = (time.time() - start_time) * 1000
        
        # Log performance metrics
        try:
            SearchPerformanceLog.objects.create(
                query=query or str(args[0] if args else ''),
                country_code=country_code or '',
                feature_classes=','.join(feature_classes) if feature_classes else '',
                search_tier=tier,
                result_count=len(result) if hasattr(result, '__len__') else 1,
                response_time_ms=response_time_ms,
                cache_hit=cache_hit
            )
        except Exception as e:
            logger.warning(f"Failed to log performance metrics: {e}")
        
        return result

class CachedGazetteerManager(GazetteerManager):
    """Manager with enhanced Redis caching integration using unified cache manager."""
    
    def __init__(self, cache_prefix='gazetteer'):
        super().__init__()
        self.cache_manager = UnifiedCacheManager(cache_prefix)
    
    def cached_fast_geocode(self, query: str, country_code: str = None, max_results: int = 5):
        """Fast geocoding with explicit caching - delegates to unified manager."""
        return super().fast_geocode(query, country_code, max_results)
    
    def cached_comprehensive_search(self, query: str, country_code: str = None, 
                                  feature_classes: List[str] = None, max_results: int = 20):
        """Comprehensive search with explicit caching - delegates to unified manager."""
        return super().comprehensive_search(query, country_code, feature_classes, max_results)


# Materialized view models (for direct access if needed)

class MajorCitiesView(models.Model):
    """Model for materialized view of major cities."""
    
    name = models.CharField(max_length=500)
    name_lower = models.CharField(max_length=500)
    coordinates = gis_models.PointField(srid=4326)
    country_code = models.CharField(max_length=3)
    country_name = models.CharField(max_length=100)
    place_type = models.CharField(max_length=50)
    population = models.IntegerField()
    importance = models.FloatField()
    confidence_score = models.FloatField()
    feature_class = models.CharField(max_length=1)
    feature_code = models.CharField(max_length=10)
    search_tier = models.IntegerField()
    
    class Meta:
        managed = False  # Django won't manage this table
        db_table = 'gazetteer_major_cities_view'


class AdminBoundariesView(models.Model):
    """Model for administrative boundaries materialized view."""
    
    name = models.CharField(max_length=500)
    name_lower = models.CharField(max_length=500)
    coordinates = gis_models.PointField(srid=4326)
    country_code = models.CharField(max_length=3)
    country_name = models.CharField(max_length=100)
    place_type = models.CharField(max_length=50)
    feature_class = models.CharField(max_length=1)
    feature_code = models.CharField(max_length=10)
    admin_level_1 = models.CharField(max_length=100)
    admin_level_2 = models.CharField(max_length=100)
    importance = models.FloatField()
    confidence_score = models.FloatField()
    
    class Meta:
        managed = False
        db_table = 'gazetteer_admin_boundaries_view'


class PopularDestinationsView(models.Model):
    """Model for popular destinations materialized view."""
    
    name = models.CharField(max_length=500)
    name_lower = models.CharField(max_length=500)
    coordinates = gis_models.PointField(srid=4326)
    country_code = models.CharField(max_length=3)
    country_name = models.CharField(max_length=100)
    place_type = models.CharField(max_length=50)
    population = models.IntegerField()
    importance = models.FloatField()
    confidence_score = models.FloatField()
    feature_class = models.CharField(max_length=1)
    feature_code = models.CharField(max_length=10)
    search_tier = models.IntegerField()
    
    class Meta:
        managed = False
        db_table = 'gazetteer_popular_destinations_view'


# Performance monitoring models

class SearchPerformanceLog(models.Model):
    """Model to track query performance."""
    
    query = models.CharField(max_length=500)
    country_code = models.CharField(max_length=3, blank=True)
    feature_classes = models.CharField(max_length=50, blank=True)
    search_tier = models.IntegerField()
    result_count = models.IntegerField()
    response_time_ms = models.FloatField()
    cache_hit = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'datasets_search_performance_log'
        indexes = [
            models.Index(fields=['timestamp', 'search_tier']),
            models.Index(fields=['query', 'country_code']),
        ]


class PopularSearchTerms(models.Model):
    """Model to track frequently searched terms."""
    
    query = models.CharField(max_length=500, unique=True)
    country_code = models.CharField(max_length=3, blank=True)
    search_count = models.IntegerField(default=0)
    last_searched = models.DateTimeField(auto_now=True)
    avg_response_time_ms = models.FloatField(default=0)
    
    class Meta:
        db_table = 'datasets_popular_search_terms'
        indexes = [
            models.Index(fields=['search_count', 'last_searched']),
            models.Index(fields=['query', 'country_code']),
        ]