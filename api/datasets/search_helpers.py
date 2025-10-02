"""
Search helper utilities for normalized schema.

This module provides utility functions for search operations with the new
8-table normalized schema, including facet generation, query optimization,
and result processing.
"""

import logging
from typing import Dict, List, Any, Optional, Set
from django.db.models import Count, Q, Sum, Avg
from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank
from .models.normalized_schema import Dataset, Classification, Country

logger = logging.getLogger(__name__)


class SearchQueryBuilder:
    """Helper class for building complex search queries with normalized schema."""
    
    @staticmethod
    def build_text_search_query(queryset, text_query: str):
        """Build full-text search query using pre-computed search_vector."""
        if not text_query or not text_query.strip():
            return queryset
        
        search_query = SearchQuery(text_query)
        
        return queryset.annotate(
            rank=SearchRank('search_vector', search_query)
        ).filter(
            Q(search_vector=search_query) |
            Q(title__icontains=text_query) |
            Q(description__icontains=text_query) |
            Q(data_source__name__icontains=text_query) |
            Q(classification_links__classification__label__icontains=text_query)
        ).order_by('-rank', 'created_at').distinct()
    
    @staticmethod
    def build_spatial_query(queryset, geometry, buffer_km: float = 10):
        """Build spatial query using coverage relationship with metric CRS."""
        from .utils.search_helpers import metric_dwithin
        
        distance_filter = metric_dwithin('coverage__geometry', geometry, buffer_km)
        return queryset.filter(distance_filter).distinct()
    
    @staticmethod
    def build_quality_filter(queryset, min_quality: float = 0.0, max_quality: float = 1.0):
        """Build quality filter using quality dimensions."""
        return queryset.filter(
            Q(quality_completeness__gte=min_quality, quality_completeness__lte=max_quality) &
            Q(quality_accuracy__gte=min_quality, quality_accuracy__lte=max_quality) &
            Q(quality_currentness__gte=min_quality, quality_currentness__lte=max_quality)
        )
    
    @staticmethod
    def build_format_filter(queryset, formats: List[str]):
        """Build format filter using endpoints relationship."""
        return queryset.filter(
            endpoints__formats_available__overlap=formats
        ).distinct()
    
    @staticmethod
    def build_classification_filter(queryset, classification_labels: List[str]):
        """Build classification filter using classification_links."""
        return queryset.filter(
            classification_links__classification__label__in=classification_labels
        ).distinct()
    
    @staticmethod
    def build_country_filter(queryset, country_codes: List[str]):
        """Build country filter using country_links."""
        return queryset.filter(
            country_links__country__iso_code__in=country_codes
        ).distinct()


class FacetGenerator:
    """Helper class for generating search facets with normalized schema."""
    
    @staticmethod
    def generate_data_type_facets(queryset) -> List[Dict[str, Any]]:
        """Generate data type facets."""
        return list(
            queryset.values('data_type')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
    
    @staticmethod
    def generate_licensing_facets(queryset) -> List[Dict[str, Any]]:
        """Generate licensing facets."""
        return list(
            queryset.values('licensing')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
    
    @staticmethod
    def generate_source_facets(queryset, limit: int = 10) -> List[Dict[str, Any]]:
        """Generate data source facets."""
        return list(
            queryset.values('data_source__name')
            .annotate(count=Count('id'))
            .order_by('-count')[:limit]
        )
    
    @staticmethod
    def generate_format_facets(queryset) -> List[Dict[str, Any]]:
        """Generate format facets from endpoints."""
        format_counts = {}
        
        # Get all formats from endpoints
        endpoints_with_formats = queryset.values_list('endpoints__formats_available', flat=True)
        
        for formats_array in endpoints_with_formats:
            if formats_array:
                for format_name in formats_array:
                    format_counts[format_name] = format_counts.get(format_name, 0) + 1
        
        return [
            {'format': format_name, 'count': count}
            for format_name, count in sorted(format_counts.items(), key=lambda x: x[1], reverse=True)
        ]
    
    @staticmethod
    def generate_classification_facets(queryset, limit: int = 20) -> List[Dict[str, Any]]:
        """Generate classification facets."""
        return list(
            queryset.values('classification_links__classification__label')
            .annotate(count=Count('id'))
            .filter(classification_links__classification__label__isnull=False)
            .order_by('-count')[:limit]
        )
    
    @staticmethod
    def generate_country_facets(queryset, limit: int = 10) -> List[Dict[str, Any]]:
        """Generate country facets."""
        return list(
            queryset.values('country_links__country__name')
            .annotate(count=Count('id'))
            .filter(country_links__country__name__isnull=False)
            .order_by('-count')[:limit]
        )
    
    @staticmethod
    def generate_all_facets(queryset, limits: Optional[Dict[str, int]] = None) -> Dict[str, List]:
        """Generate all facets for a queryset."""
        if limits is None:
            limits = {
                'sources': 10,
                'classifications': 20,
                'countries': 10
            }
        
        return {
            'data_types': FacetGenerator.generate_data_type_facets(queryset),
            'licensing': FacetGenerator.generate_licensing_facets(queryset),
            'sources': FacetGenerator.generate_source_facets(queryset, limits.get('sources', 10)),
            'formats': FacetGenerator.generate_format_facets(queryset),
            'classifications': FacetGenerator.generate_classification_facets(queryset, limits.get('classifications', 20)),
            'countries': FacetGenerator.generate_country_facets(queryset, limits.get('countries', 10)),
        }


class ResultProcessor:
    """Helper class for processing search results."""
    
    @staticmethod
    def calculate_quality_score(dataset) -> Optional[float]:
        """Calculate quality score as average of dimensions."""
        if dataset.quality_completeness and dataset.quality_accuracy and dataset.quality_currentness:
            return (dataset.quality_completeness + dataset.quality_accuracy + dataset.quality_currentness) / 3.0
        return None
    
    @staticmethod
    def get_usage_counts(dataset) -> Dict[str, int]:
        """Get usage counts from OneToOneField relationship."""
        usage_counts = {'total': 0}
        
        try:
            if hasattr(dataset, 'usage') and dataset.usage:
                # DatasetUsage has individual count fields, not usage_type/count
                usage_counts['views'] = dataset.usage.view_count
                usage_counts['downloads'] = dataset.usage.download_count
                usage_counts['api_calls'] = dataset.usage.api_call_count
                usage_counts['total'] = (
                    dataset.usage.view_count + 
                    dataset.usage.download_count + 
                    dataset.usage.api_call_count
                )
        except Dataset.usage.RelatedObjectDoesNotExist:
            # Handle case where no usage record exists yet
            usage_counts = {'total': 0, 'views': 0, 'downloads': 0, 'api_calls': 0}
        
        return usage_counts
    
    @staticmethod
    def get_available_formats(dataset) -> List[str]:
        """Get unique formats from all endpoints."""
        formats_set = set()
        for endpoint in dataset.endpoints.all():
            if endpoint.formats_available:
                formats_set.update(endpoint.formats_available)
        return list(formats_set)
    
    @staticmethod
    def get_access_methods(dataset) -> List[str]:
        """Get unique access methods from endpoints."""
        return list(set(dataset.endpoints.values_list('endpoint_type', flat=True)))
    
    @staticmethod
    def get_coverage_info(dataset) -> Dict[str, Any]:
        """Get coverage information from OneToOneField relationship."""
        coverage_info = {
            'geometries': [],
            'total_area_sqkm': 0,
            'coverage_types': []
        }
        
        try:
            if hasattr(dataset, 'coverage') and dataset.coverage:
                coverage = dataset.coverage
                if coverage.geometry:
                    coverage_info['geometries'].append({
                        'area_sqkm': coverage.area_sqkm,
                        'geometry': coverage.geometry.geojson if coverage.geometry else None
                    })
                    if coverage.area_sqkm:
                        coverage_info['total_area_sqkm'] = coverage.area_sqkm
        except Dataset.coverage.RelatedObjectDoesNotExist:
            # Handle case where no coverage record exists yet
            pass
        
        return coverage_info
    
    @staticmethod
    def get_classifications(dataset) -> Dict[str, List[str]]:
        """Get classifications grouped by type."""
        classifications = {}
        
        for link in dataset.classification_links.select_related('classification'):
            cls_type = link.classification.classification_type
            if cls_type not in classifications:
                classifications[cls_type] = []
            classifications[cls_type].append(link.classification.label)
        
        return classifications
    
    @staticmethod
    def get_countries(dataset) -> List[Dict[str, str]]:
        """Get countries information."""
        return [
            {
                'name': link.country.name,
                'iso_code': link.country.iso_code,
                'continent': link.country.continent
            }
            for link in dataset.country_links.select_related('country')
        ]


class QueryOptimizer:
    """Helper class for query optimization with normalized schema."""
    
    @staticmethod
    def get_optimized_queryset():
        """Get optimized base queryset with proper prefetching."""
        return Dataset.objects.public().select_related(
            'data_source'
        ).prefetch_related(
            'endpoints',
            'usage',
            'coverage',
            'classification_links__classification',
            'country_links__country'
        )
    
    @staticmethod
    def get_minimal_queryset():
        """Get minimal queryset for high-performance scenarios."""
        return Dataset.objects.public().select_related('data_source')
    
    @staticmethod
    def get_detailed_queryset():
        """Get detailed queryset for full dataset information."""
        return Dataset.objects.public().select_related(
            'data_source'
        ).prefetch_related(
            'endpoints',
            'usage',
            'coverage',
            'classification_links__classification',
            'country_links__country',
            'metadata'
        )
    
    @staticmethod
    def optimize_for_facets(queryset):
        """Optimize queryset for facet generation."""
        return queryset.prefetch_related(
            'endpoints',
            'classification_links__classification',
            'country_links__country'
        )


class SearchMetrics:
    """Helper class for search performance metrics."""
    
    @staticmethod
    def get_search_statistics(queryset) -> Dict[str, Any]:
        """Get comprehensive search statistics."""
        base_stats = queryset.aggregate(
            total_datasets=Count('id'),
            avg_quality_completeness=Avg('quality_completeness'),
            avg_quality_accuracy=Avg('quality_accuracy'),
            avg_quality_currentness=Avg('quality_currentness'),
            total_view_count=Sum('usage__view_count'),
            total_download_count=Sum('usage__download_count'),
            total_api_call_count=Sum('usage__api_call_count')
        )
        
        # Calculate additional metrics
        base_stats['total_usage'] = (
            (base_stats['total_view_count'] or 0) + 
            (base_stats['total_download_count'] or 0) + 
            (base_stats['total_api_call_count'] or 0)
        )
        
        base_stats['avg_quality_score'] = None
        if all(base_stats[k] is not None for k in ['avg_quality_completeness', 'avg_quality_accuracy', 'avg_quality_currentness']):
            base_stats['avg_quality_score'] = (
                base_stats['avg_quality_completeness'] + 
                base_stats['avg_quality_accuracy'] + 
                base_stats['avg_quality_currentness']
            ) / 3.0
        
        return base_stats
    
    @staticmethod
    def get_quality_distribution(queryset) -> Dict[str, int]:
        """Get quality score distribution."""
        quality_ranges = {
            'excellent': queryset.filter(
                quality_completeness__gte=0.9,
                quality_accuracy__gte=0.9,
                quality_currentness__gte=0.9
            ).count(),
            'good': queryset.filter(
                Q(quality_completeness__gte=0.7) & Q(quality_completeness__lt=0.9) |
                Q(quality_accuracy__gte=0.7) & Q(quality_accuracy__lt=0.9) |
                Q(quality_currentness__gte=0.7) & Q(quality_currentness__lt=0.9)
            ).count(),
            'fair': queryset.filter(
                Q(quality_completeness__gte=0.5) & Q(quality_completeness__lt=0.7) |
                Q(quality_accuracy__gte=0.5) & Q(quality_accuracy__lt=0.7) |
                Q(quality_currentness__gte=0.5) & Q(quality_currentness__lt=0.7)
            ).count(),
            'poor': queryset.filter(
                quality_completeness__lt=0.5,
                quality_accuracy__lt=0.5,
                quality_currentness__lt=0.5
            ).count()
        }
        
        return quality_ranges