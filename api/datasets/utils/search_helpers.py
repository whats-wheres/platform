"""
Search helper utilities for normalized schema.

This module provides utility functions to support the updated search functionality
with the normalized schema, including full-text search, classification filtering,
spatial operations, and facet generation.
"""

import logging
from django.contrib.postgres.search import SearchQuery, SearchRank
from django.contrib.gis.measure import D
from django.contrib.gis.geos import Point
from django.contrib.gis.db.models.functions import Transform
from django.db.models import Count, Q, F

from ..models.normalized_schema import Dataset

logger = logging.getLogger(__name__)


def apply_metric_dwithin(queryset, field_path, geom_wgs84, meters, annotation_field=None):
    """
    Apply distance filtering using metric CRS by transforming both the database field 
    and query geometry to EPSG:3857 (Web Mercator) before comparison.
    
    This ensures accurate distance calculations by avoiding degree-based comparisons.
    
    Args:
        queryset: Django QuerySet to filter
        field_path (str): Database geometry field path (e.g., 'coverage__geometry')
        geom_wgs84: GEOSGeometry object in WGS84 (SRID 4326)
        meters (float): Distance in metres
        annotation_field (str): Custom name for annotated field (defaults to '_geom_3857')
        
    Returns:
        QuerySet: Filtered queryset with metric distance applied
    """
    try:
        # Use provided annotation field name or default
        annot_field = annotation_field or '_geom_3857'
        
        # Transform input geometry to Web Mercator (SRID 3857) for accurate distance calculation
        geom_3857 = geom_wgs84.transform(3857, clone=True)
        
        # Apply DB-side transform via annotate and use metric distance
        return queryset.annotate(
            **{annot_field: Transform(F(field_path), 3857)}
        ).filter(
            **{f"{annot_field}__dwithin": (geom_3857, D(m=meters))}
        ).distinct()
        
    except Exception as e:
        logger.error(f"Error in metric distance calculation: {e}")
        # Fallback to intersection for compatibility
        return queryset.filter(
            **{f"{field_path}__intersects": geom_wgs84}
        ).distinct()


def metric_dwithin(geometry_field, point_or_geom, distance_km):
    """
    Legacy helper function for backward compatibility.
    
    DEPRECATED: Use apply_metric_dwithin() instead for proper metric distance filtering.
    
    This function is kept for backward compatibility but does not provide accurate
    metric distance filtering due to SRID coercion issues.
    """
    logger.warning(
        "metric_dwithin() is deprecated and may provide inaccurate results. "
        "Use apply_metric_dwithin() for proper metric distance filtering."
    )
    
    try:
        # Transform input geometry to Web Mercator (SRID 3857) for accurate distance calculation
        geom_3857 = point_or_geom.transform(3857, clone=True)
        
        # Use metres for distance in metric CRS
        distance_metres = distance_km * 1000
        
        # Create filter using transformed geometry and metric distance
        return Q(**{f"{geometry_field}__dwithin": (geom_3857, distance_metres)})
        
    except Exception as e:
        logger.error(f"Error in metric distance calculation: {e}")
        # Fallback to original geometry with km (less accurate but functional)
        return Q(**{f"{geometry_field}__dwithin": (point_or_geom, D(km=distance_km))})


def perform_text_search(queryset, query_text):
    """
    Perform full-text search using pre-computed search_vector field.
    
    Args:
        queryset: Base Dataset queryset
        query_text (str): Text to search for
        
    Returns:
        QuerySet: Filtered and ranked queryset
    """
    if not query_text or not query_text.strip():
        return queryset
    
    # Use the pre-computed search_vector field for efficient full-text search
    from django.contrib.postgres.search import SearchQuery
    search_query = SearchQuery(query_text, search_type='websearch')
    
    # Apply search with ranking and distinct to prevent duplicates after joins
    return queryset.annotate(
        search_rank=SearchRank(F('search_vector'), search_query)
    ).filter(
        search_vector=search_query
    ).distinct().order_by('-search_rank')


def search_by_classifications(queryset, classification_filters):
    """
    Filter by classification scheme, code, or label with AND/OR logic.
    
    Args:
        queryset: Base Dataset queryset
        classification_filters (dict): Dict with 'scheme', 'code', 'label', 'logic'
        
    Returns:
        QuerySet: Filtered queryset
    """
    if not classification_filters:
        return queryset
    
    conditions = []
    logic = classification_filters.get('logic', 'AND').upper()
    
    if 'scheme' in classification_filters:
        schemes = classification_filters['scheme']
        if isinstance(schemes, str):
            schemes = [schemes]
        conditions.append(Q(classification_links__classification__scheme__in=schemes))
    
    if 'code' in classification_filters:
        codes = classification_filters['code']
        if isinstance(codes, str):
            codes = [codes]
        conditions.append(Q(classification_links__classification__code__in=codes))
    
    if 'label' in classification_filters:
        labels = classification_filters['label']
        if isinstance(labels, str):
            labels = [labels]
        # Use icontains for partial matching on labels
        label_conditions = Q()
        for label in labels:
            label_conditions |= Q(classification_links__classification__label__icontains=label)
        conditions.append(label_conditions)
    
    if not conditions:
        return queryset
    
    # Combine conditions based on logic
    if logic == 'AND':
        combined = conditions[0]
        for condition in conditions[1:]:
            combined &= condition
    else:  # OR
        combined = conditions[0]
        for condition in conditions[1:]:
            combined |= condition
    
    return queryset.filter(combined).distinct()


def apply_spatial_filter(queryset, geometry, buffer_km=None):
    """
    Apply spatial filtering using coverage relationship with accurate metric distance calculations.
    
    Args:
        queryset: Base Dataset queryset
        geometry: GEOSGeometry object (Point, Polygon, etc.) in WGS84
        buffer_km (float): Buffer distance in kilometres for distance-based filtering
        
    Returns:
        QuerySet: Spatially filtered queryset
    """
    if not geometry:
        return queryset
    
    try:
        # Ensure geometry is in WGS84 (SRID 4326)
        if geometry.srid != 4326:
            geometry = geometry.transform(4326, clone=True)
        
        if buffer_km and buffer_km > 0:
            # Distance-based filtering using proper metric CRS transformation
            buffer_metres = buffer_km * 1000
            return apply_metric_dwithin(
                queryset, 
                'coverage__geometry', 
                geometry, 
                buffer_metres
            )
        else:
            # Intersection filtering (no distance buffer)
            return queryset.filter(
                coverage__geometry__intersects=geometry
            ).distinct()
    except Exception as e:
        logger.error(f"Spatial filtering error: {e}")
        return queryset


def generate_facets(base_queryset, active_filters=None):
    """
    Generate dynamic facets for data types, licensing, sources, classifications, etc.
    
    Args:
        base_queryset: Base Dataset queryset
        active_filters (dict): Currently active filters to exclude from facet counts
        
    Returns:
        dict: Facets with counts for each category
    """
    if active_filters is None:
        active_filters = {}
    
    facets = {}
    
    # Data types facet
    if 'data_type' not in active_filters:
        facets['data_types'] = list(
            base_queryset.values('data_type')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
    
    # Licensing facet
    if 'licensing' not in active_filters:
        facets['licensing'] = list(
            base_queryset.values('licensing')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
    
    # Data sources facet
    if 'source' not in active_filters:
        facets['sources'] = list(
            base_queryset.values('data_source__name')
            .annotate(count=Count('id'))
            .order_by('-count')[:10]  # Top 10 sources
        )
    
    # Classification facets grouped by scheme
    if 'classification' not in active_filters:
        facets['classifications'] = {}
        
        # Get all classification schemes
        schemes = base_queryset.values_list(
            'classification_links__classification__scheme', flat=True
        ).distinct()
        
        for scheme in schemes:
            if scheme:
                facets['classifications'][scheme] = list(
                    base_queryset.filter(
                        classification_links__classification__scheme=scheme
                    ).values('classification_links__classification__label')
                    .annotate(count=Count('id', distinct=True))
                    .order_by('-count')[:20]  # Top 20 per scheme
                )
    
    # Country facets
    if 'country' not in active_filters:
        facets['countries'] = list(
            base_queryset.values('country_links__country__name')
            .annotate(count=Count('id', distinct=True))
            .filter(country_links__country__name__isnull=False)
            .order_by('-count')[:15]  # Top 15 countries
        )
    
    # Format facets from endpoints - using database-side aggregation for better performance
    if 'format' not in active_filters:
        try:
            # Use database-side aggregation with raw SQL for array field unnesting
            from django.db import connection
            
            ids = list(base_queryset.values_list('id', flat=True))
            if not ids:
                facets['formats'] = []
            else:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT unnest(formats_available) as format, COUNT(DISTINCT dataset_id) as count
                        FROM dataset_endpoint 
                        WHERE dataset_id = ANY(%s::uuid[]) 
                            AND formats_available IS NOT NULL 
                            AND formats_available != '{}' 
                            AND array_length(formats_available,1) > 0
                        GROUP BY format 
                        ORDER BY count DESC
                        LIMIT 20
                    """, [ids])
                    
                    facets['formats'] = [
                        {'format': row[0], 'count': row[1]}
                        for row in cursor.fetchall()
                    ]
        except Exception as e:
            logger.warning(f"Database-side format aggregation failed, falling back to Python: {e}")
            # Fallback to original Python implementation with caching
            from django.core.cache import cache
            cache_key = f"format_facets_{hash(str(base_queryset.query))}"
            facets['formats'] = cache.get(cache_key)
            
            if facets['formats'] is None:
                format_counts = {}
                # Limit the number of datasets we iterate over for performance
                datasets_with_formats = base_queryset.prefetch_related('endpoints')[:1000]  # Limit iteration
                
                for dataset in datasets_with_formats:
                    for endpoint in dataset.endpoints.all():
                        if endpoint.formats_available:
                            for fmt in endpoint.formats_available:
                                format_counts[fmt] = format_counts.get(fmt, 0) + 1
                
                facets['formats'] = [
                    {'format': fmt, 'count': count}
                    for fmt, count in sorted(format_counts.items(), key=lambda x: x[1], reverse=True)[:20]
                ]
                
                # Cache for 5 minutes
                cache.set(cache_key, facets['formats'], 300)
    
    # Access method facets
    if 'access_method' not in active_filters:
        facets['access_methods'] = list(
            base_queryset.values('endpoints__method')
            .annotate(count=Count('id', distinct=True))
            .filter(endpoints__method__isnull=False)
            .order_by('-count')
        )
    
    return facets


def compute_quality_score(dataset):
    """
    Compute quality score from individual quality dimensions.
    
    Args:
        dataset: Dataset instance
        
    Returns:
        float: Combined quality score (0.0-1.0) or None if no quality data
    """
    if not all([
        dataset.quality_completeness is not None,
        dataset.quality_accuracy is not None,
        dataset.quality_currentness is not None
    ]):
        return None
    
    # Default equal weights - can be made configurable
    weights = {
        'completeness': 0.4,
        'accuracy': 0.4,
        'currentness': 0.2
    }
    
    return (
        dataset.quality_completeness * weights['completeness'] +
        dataset.quality_accuracy * weights['accuracy'] +
        dataset.quality_currentness * weights['currentness']
    )


def optimize_queryset_for_serialization(queryset, serializer_type):
    """
    Apply appropriate select_related and prefetch_related based on serializer needs.
    
    Args:
        queryset: Base Dataset queryset
        serializer_type (str): Type of serializer ('minimal', 'list', 'enhanced', 'detail')
        
    Returns:
        QuerySet: Optimized queryset with proper prefetching
    """
    # Base optimization for all serializers - use select_related for OneToOne relationships
    optimized_qs = queryset.select_related('data_source')
    
    if serializer_type == 'minimal':
        # Minimal serializer - just basic usage stats (OneToOne relationship)
        optimized_qs = optimized_qs.select_related('usage')
        
    elif serializer_type == 'list':
        # List serializer - OneToOne relations with select_related, M:N with prefetch_related
        optimized_qs = optimized_qs.select_related(
            'usage'
        ).prefetch_related(
            'endpoints',
            'classification_links__classification'
        )
        
    elif serializer_type in ['enhanced', 'detail']:
        # Full optimization - OneToOne relations with select_related, M:N with prefetch_related
        optimized_qs = optimized_qs.select_related(
            'usage',
            'coverage',
            'metadata'
        ).prefetch_related(
            'endpoints',
            'classification_links__classification',
            'country_links__country'
        )
    
    return optimized_qs