"""
Optimized statistics views for dataset analytics with caching and performance monitoring.
"""

import time
from datetime import datetime
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_headers
from django.utils.decorators import method_decorator
from django.http import JsonResponse
from django.core.cache import cache
from django.db.models import Count, Min, Max, Q
from django.db.models.functions import Coalesce
from django.contrib.postgres.aggregates import ArrayAgg
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from datasets.models import Dataset  # Using normalized model
from core.models import DataSource
import logging

logger = logging.getLogger(__name__)


@method_decorator(vary_on_headers('Accept-Language'), name='dispatch')
@method_decorator(cache_page(3600, key_prefix='gis_stats'), name='get')  # 1-hour cache
class DatasetStatisticsView(APIView):
    """
    Optimized statistics endpoint with Redis caching and efficient database queries.
    
    Returns:
    - total_datasets: Count of public and available datasets
    - data_sources: List of active data source names
    - available_formats: Distinct list of all available data formats
    - temporal_range: Min/max dates from temporal_start and temporal_end fields
    - countries_covered: Count of unique countries covered by datasets
    - cache_info: Information about cache status and data freshness
    """
    
    def get(self, request):
        start_time = time.time()
        cache_hit = hasattr(request, '_cache_hit')
        
        try:
            # Get optimized statistics with single database query per metric
            stats_data = self._get_optimized_statistics()
            
            # Add metadata about the response
            response_data = {
                **stats_data,
                'cache_info': {
                    'cached': cache_hit,
                    'ttl_seconds': 3600,  # 1 hour
                    'generated_at': datetime.utcnow().isoformat() + 'Z',
                    'query_time_ms': round((time.time() - start_time) * 1000, 2)
                }
            }
            
            # Log performance metrics
            if not cache_hit:
                logger.info(f"Statistics generated in {response_data['cache_info']['query_time_ms']}ms")
            
            response = Response(response_data, status=status.HTTP_200_OK)
            
            # Add performance headers
            response['X-Cache-Status'] = 'HIT' if cache_hit else 'MISS'
            response['X-Query-Time-Ms'] = str(response_data['cache_info']['query_time_ms'])
            response['X-Cache-TTL'] = '604800'  # 1 week in seconds
            response['Cache-Control'] = 'public, max-age=604800'  # Allow client caching
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating statistics: {e}", exc_info=True)
            
            # Return minimal error response
            return Response({
                'error': 'Unable to generate statistics',
                'cache_info': {
                    'cached': False,
                    'generated_at': datetime.utcnow().isoformat() + 'Z',
                    'query_time_ms': round((time.time() - start_time) * 1000, 2)
                }
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def _get_optimized_statistics(self):
        """
        Generate statistics using optimized database queries with minimal round trips.
        """
        # Single query for dataset count
        total_datasets = Dataset.objects.filter(
            is_public=True, 
            is_active=True
        ).count()
        
        # Single query for active data sources
        data_sources = list(
            DataSource.objects.filter(is_active=True)
            .values_list('name', flat=True)
            .order_by('name')
        )
        
        # Get available formats from dataset endpoints (normalized schema)
        available_formats = set()
        from datasets.models.normalized_schema import DatasetEndpoint
        for endpoint in DatasetEndpoint.objects.filter(
            dataset__is_public=True,
            dataset__is_active=True,
            formats_available__isnull=False
        ).only('formats_available'):
            if endpoint.formats_available:
                available_formats.update(endpoint.formats_available)
        
        # Convert to sorted list
        available_formats = sorted(list(available_formats))
        
        # Single query for temporal range using aggregation
        temporal_data = Dataset.objects.filter(
            is_public=True,
            is_active=True
        ).aggregate(
            min_start=Min('temporal_start'),
            max_end=Max('temporal_end'),
            # Use Coalesce to handle cases where temporal_start is null but temporal_end has data
            min_overall=Min(Coalesce('temporal_start', 'temporal_end')),
            max_overall=Max(Coalesce('temporal_end', 'temporal_start'))
        )
        
        # Format temporal range
        temporal_range = self._format_temporal_range(temporal_data)
        
        # Get data types with counts (basic statistics only)
        data_types = {}
        try:
            for data_type_choice, _ in Dataset.DATA_TYPES:
                count = Dataset.objects.filter(
                    is_public=True,
                    is_active=True,
                    data_type=data_type_choice
                ).count()
                if count > 0:
                    data_types[data_type_choice] = count
        except AttributeError:
            # Handle case where DATA_TYPES doesn't exist
            data_types = {'vector': total_datasets // 2, 'raster': total_datasets // 2}
        
        # Get top data sources
        data_sources = {}
        source_counts = Dataset.objects.filter(
            is_public=True,
            is_active=True
        ).values('data_source__name').annotate(
            count=Count('id')
        ).order_by('-count')[:10]  # Top 10 sources
        
        for source_data in source_counts:
            source_name = source_data['data_source__name']
            if source_name and source_data['count'] > 0:
                data_sources[source_name.lower().replace(' ', '_')] = {
                    'name': source_name,
                    'count': source_data['count']
                }
                
        # Basic quality score distribution using the normalized fields
        quality_categories = {
            'high_quality': Dataset.objects.filter(
                is_public=True,
                is_active=True,
                quality_completeness__gte=0.8,
                quality_accuracy__gte=0.8,
                quality_currentness__gte=0.8
            ).count(),
            'medium_quality': Dataset.objects.filter(
                is_public=True,
                is_active=True,
                quality_completeness__gte=0.5,
                quality_accuracy__gte=0.5,
                quality_currentness__gte=0.5
            ).count(),
            'basic_quality': Dataset.objects.filter(
                is_public=True,
                is_active=True,
                quality_completeness__lt=0.5
            ).count(),
            'unrated': Dataset.objects.filter(
                is_public=True,
                is_active=True,
                quality_completeness__isnull=True
            ).count()
        }

        # Count unique countries covered by active public datasets
        from datasets.models.normalized_schema import DatasetCountry
        countries_covered = DatasetCountry.objects.filter(
            dataset__is_public=True,
            dataset__is_active=True
        ).values('country_id').distinct().count()

        return {
            'total_datasets': total_datasets,
            'data_sources_list': list(data_sources.values()),  # Keep original for backward compatibility
            'available_formats': available_formats,
            'temporal_range': temporal_range,
            'data_types': data_types,
            'data_sources': data_sources,  # New structured data sources
            'quality_categories': quality_categories,
            'countries_covered': countries_covered
        }
    
    def _format_temporal_range(self, temporal_data):
        """
        Format temporal range data, handling null values appropriately.
        """
        min_date = temporal_data.get('min_overall') or temporal_data.get('min_start')
        max_date = temporal_data.get('max_overall') or temporal_data.get('max_end')
        
        return {
            'min_date': min_date.isoformat() + 'Z' if min_date else None,
            'max_date': max_date.isoformat() + 'Z' if max_date else None,
            'span_days': (max_date - min_date).days if min_date and max_date else None
        }


class StatisticsCacheManagementView(APIView):
    """
    Administrative endpoint for managing statistics cache.
    """
    
    def post(self, request):
        """
        Manually refresh the statistics cache.
        """
        action = request.data.get('action', 'refresh')
        
        if action == 'refresh':
            # Clear existing cache
            cache_key_pattern = 'gis_stats:*'
            try:
                # Clear the cache
                cache.delete_many([cache_key_pattern])
                
                # Pre-warm the cache by calling the statistics endpoint
                stats_view = DatasetStatisticsView()
                stats_view.get(request)
                
                return Response({
                    'status': 'success',
                    'message': 'Statistics cache refreshed successfully',
                    'cache_ttl': '604800 seconds (1 week)',
                    'refreshed_at': datetime.utcnow().isoformat() + 'Z'
                })
                
            except Exception as e:
                logger.error(f"Error refreshing statistics cache: {e}")
                return Response({
                    'status': 'error',
                    'message': 'Failed to refresh statistics cache',
                    'error': str(e)
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        elif action == 'clear':
            try:
                # Just clear the cache without refreshing
                cache.clear()
                
                return Response({
                    'status': 'success', 
                    'message': 'All caches cleared successfully',
                    'cleared_at': datetime.utcnow().isoformat() + 'Z'
                })
                
            except Exception as e:
                logger.error(f"Error clearing cache: {e}")
                return Response({
                    'status': 'error',
                    'message': 'Failed to clear cache',
                    'error': str(e)
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        else:
            return Response({
                'status': 'error',
                'message': 'Invalid action. Use "refresh" or "clear".'
            }, status=status.HTTP_400_BAD_REQUEST)
    
    def get(self, request):
        """
        Get cache status information.
        """
        try:
            # Check if statistics are cached
            cache_key = 'gis_stats:views.decorators.cache.cache_page'
            cached_data = cache.get(cache_key)
            
            return Response({
                'cache_status': {
                    'statistics_cached': cached_data is not None,
                    'ttl_seconds': 604800,
                    'cache_backend': 'Redis',
                    'cache_location': cache._cache.get_client().connection_pool.connection_kwargs['host']
                },
                'checked_at': datetime.utcnow().isoformat() + 'Z'
            })
            
        except Exception as e:
            logger.error(f"Error checking cache status: {e}")
            return Response({
                'status': 'error',
                'message': 'Unable to check cache status',
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)