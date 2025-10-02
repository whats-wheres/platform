from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Q, Count
from django.contrib.gis.geos import GEOSGeometry
from django.core.paginator import Paginator
<<<<<<< HEAD
from datasets.models import Dataset
from datasets.serializers import DatasetListSerializer
from core.models import DataSource
import re
=======
from django.conf import settings
from datasets.models import Dataset  # Using normalized model
from datasets.datasets_serializers import (
    DatasetMinimalSerializer, 
    DatasetListSerializer, 
    DatasetEnhancedListSerializer
)
from core.models import DataSource
from .utils.countries import normalize_country_code
from .geocoding import normalize_confidence_score
from .utils.validation import validate_bbox, validate_coordinates
from datasets.utils.api_compatibility import build_enhanced_geocoding_response, get_api_version_from_request
from .search_utils import is_duplicate_suggestion, normalize_admin_string
import re
import logging
import threading
import time

logger = logging.getLogger(__name__)
>>>>>>> origin/main

class SearchView(APIView):
    """
    Advanced search endpoint combining text search, spatial search, and faceted search
    """
    
    def get(self, request):
<<<<<<< HEAD
        query = request.query_params.get('q', '')
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        
        # Start with all public datasets
        queryset = Dataset.objects.filter(is_public=True, is_available=True).select_related('data_source')
        
        # Apply text search if query provided
        if query:
            queryset = self._apply_text_search(queryset, query)
        
        # Apply spatial filters
        queryset = self._apply_spatial_filters(queryset, request)
        
        # Apply other filters
        queryset = self._apply_filters(queryset, request)
        
        # Get facets before pagination
        facets = self._get_facets(queryset)
        
        # Paginate results
        paginator = Paginator(queryset, page_size)
        datasets_page = paginator.get_page(page)
        
        # Serialize results
        serializer = DatasetListSerializer(datasets_page, many=True)
=======
        try:
            query = request.query_params.get('q', '').strip()
            page = int(request.query_params.get('page', 1))
            page_size = int(request.query_params.get('page_size', 20))
            
            # If no query, return standard filtered results
            if not query:
                return self._standard_search(request, page, page_size)
            
            # Determine search strategy based on query characteristics
            search_strategy = self._determine_search_strategy(query)
            
            # Execute hybrid search with parallel text and location searches
            search_results = self._execute_hybrid_search(query, request, search_strategy)
            
            # Apply additional filters to the primary results
            queryset = search_results['primary_queryset']
            queryset = self._apply_filters(queryset, request)
            queryset = self._apply_ordering(queryset, request)
            
            # Get facets and pagination
            facets = self._get_facets(queryset, request)
            paginator = Paginator(queryset, page_size)
            datasets_page = paginator.get_page(page)
            
            # Choose appropriate serializer
            serializer_class = self._choose_serializer(request, queryset, datasets_page)
            serializer = serializer_class(datasets_page, many=True)
            
            # Build enhanced response with hybrid search metadata
            return Response({
                'results': serializer.data,
                'pagination': {
                    'current_page': page,
                    'total_pages': paginator.num_pages,
                    'total_results': paginator.count,
                    'page_size': page_size,
                    'has_next': datasets_page.has_next(),
                    'has_previous': datasets_page.has_previous()
                },
                'facets': facets,
                'query': search_results['query_info'],
                
                # New hybrid search metadata
                'search_interpretation': {
                    'original_query': query,
                    'strategy_used': search_strategy,
                    'primary_type': search_results['primary_type'],
                    'search_time_ms': search_results['search_time_ms'],
                    'text_results_count': search_results['text_count'],
                    'location_results_count': search_results['location_count'],
                    'has_alternatives': search_results['has_alternatives'],
                    'confidence_score': search_results['confidence_score']
                },
                
                # Alternative results for frontend toggle
                'alternative_results': search_results.get('alternative_results')
            })
            
        except Exception as e:
            print(f"Hybrid search error: {e}")
            import traceback
            traceback.print_exc()
            return Response({'error': str(e)}, status=500)

    def _standard_search(self, request, page, page_size):
        """Handle standard search when no query provided"""
        queryset = Dataset.objects.filter(is_public=True, is_active=True).select_related('data_source').prefetch_related('endpoints', 'coverage')
        
        # Apply spatial and other filters
        queryset = self._apply_spatial_filters(queryset, request)
        queryset = self._apply_filters(queryset, request)
        queryset = self._apply_ordering(queryset, request)
        
        # Get facets and pagination
        facets = self._get_facets(queryset, request)
        paginator = Paginator(queryset, page_size)
        datasets_page = paginator.get_page(page)
        
        serializer_class = self._choose_serializer(request, queryset, datasets_page)
        serializer = serializer_class(datasets_page, many=True)
>>>>>>> origin/main
        
        return Response({
            'results': serializer.data,
            'pagination': {
                'current_page': page,
                'total_pages': paginator.num_pages,
                'total_results': paginator.count,
                'page_size': page_size,
                'has_next': datasets_page.has_next(),
                'has_previous': datasets_page.has_previous()
            },
            'facets': facets,
<<<<<<< HEAD
            'query': query
        })
    
    def _apply_text_search(self, queryset, query):
        """Apply text search across title, description, and keywords"""
        search_terms = [term.strip() for term in query.split()]
        
        for term in search_terms:
            queryset = queryset.filter(
                Q(title__icontains=term) |
                Q(description__icontains=term) |
                Q(keywords__icontains=term)
            )
        
        return queryset
=======
            'query': {'text': '', 'location': ''}
        })

    def _determine_search_strategy(self, query):
        """Determine optimal search strategy based on query characteristics"""
        # Always try both for single-word queries that could be locations
        if len(query.split()) == 1 and len(query) > 2:
            if self._has_location_indicators(query):
                return 'location_priority'
            return 'dual_search'
        
        # Try location first for obvious location patterns  
        if self._has_location_indicators(query):
            return 'location_priority'
        
        # Default to dual search for comprehensive results
        return 'dual_search'

    def _has_location_indicators(self, query):
        """Quick check for obvious location indicators"""
        location_indicators = [
            ',', 'near ', 'in ', ' uk', ' usa', ' france', ' germany',
            'postcode', 'zip', 'city', 'town', 'village', 'county',
            'district', 'region', 'area', 'borough', 'parish'
        ]
        
        query_lower = query.lower()
        return any(indicator in query_lower for indicator in location_indicators)

    def _execute_hybrid_search(self, query, request, strategy):
        """Execute parallel text and location searches"""
        from concurrent.futures import ThreadPoolExecutor, TimeoutError
        import time
        import logging
        
        logger = logging.getLogger(__name__)
        start_time = time.time()
        
        # Prepare results storage
        results = {
            'text': self._empty_search_result(),
            'location': self._empty_search_result()
        }
        
        try:
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = {}
                
                # Always submit text search
                futures['text'] = executor.submit(self._search_by_text, query, request)
                
                # Submit location search for dual or location priority strategies
                if strategy in ['dual_search', 'location_priority']:
                    futures['location'] = executor.submit(self._search_by_location, query, request)
                
                # Collect results with optimized timeout
                for search_type, future in futures.items():
                    try:
                        # Reduced timeout for better responsiveness
                        results[search_type] = future.result(timeout=3.0)
                    except TimeoutError:
                        logger.warning(f"{search_type} search timed out for query: {query}")
                        results[search_type] = self._empty_search_result()
                    except Exception as e:
                        logger.error(f"{search_type} search failed for '{query}': {e}")
                        results[search_type] = self._empty_search_result()
                        
        except Exception as e:
            logger.error(f"Parallel search executor failed for '{query}': {e}")
            # Fallback to sequential execution
            results['text'] = self._search_by_text_safe(query, request)
            if strategy in ['dual_search', 'location_priority']:
                results['location'] = self._search_by_location_safe(query, request)
        
        # Build hybrid response
        search_time_ms = round((time.time() - start_time) * 1000, 2)
        return self._build_hybrid_response(query, results, strategy, search_time_ms)

    def _search_by_text(self, query, request):
        """Execute text-based dataset search with optimizations"""
        # Use optimized queryset with proper select_related and prefetch_related
        queryset = Dataset.objects.filter(
            is_public=True,
            is_active=True
        ).select_related('data_source').prefetch_related('endpoints', 'coverage', 'tags')

        # Apply text search
        queryset = self._apply_text_search(queryset, query)

        # Apply spatial filters if provided
        queryset = self._apply_spatial_filters(queryset, request)

        # Optimize count query by using only ID field
        total_count = queryset.only('id').count()

        return {
            'queryset': queryset,
            'total_count': total_count,
            'query_info': {
                'text': query,
                'location': None,
                'geocoded_location': None
            }
        }

    def _search_by_location(self, query, request):
        """Execute location-based dataset search"""
        # Use existing geocoding logic
        geocoded_location = self._geocode_location(query)
        
        if not geocoded_location:
            return self._empty_search_result()
        
        # Start with optimized queryset
        queryset = Dataset.objects.filter(
            is_public=True,
            is_active=True
        ).select_related('data_source').prefetch_related('endpoints', 'coverage')
        
        # Apply spatial filtering based on geocoded location
        if geocoded_location.get('lat') and geocoded_location.get('lon'):
            try:
                lat = float(geocoded_location['lat'])
                lon = float(geocoded_location['lon'])
                buffer_km = float(geocoded_location.get('buffer_km', 50))
                
                # Validate coordinates
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    print(f"Invalid coordinates: lat={lat}, lon={lon}")
                    return self._empty_search_result()
                
                # Use simple bounding box approach instead of DWithin to avoid geometry issues
                # Convert buffer from km to degrees (rough approximation)
                buffer_degrees = buffer_km / 111.0
                
                # Create bounding box around the point
                west = lon - buffer_degrees
                east = lon + buffer_degrees
                south = lat - buffer_degrees  
                north = lat + buffer_degrees
                
                # Ensure bounding box stays within valid coordinate ranges
                west = max(-180, west)
                east = min(180, east)
                south = max(-90, south)
                north = min(90, north)
                
                # Apply bounding box filter using geometry intersects
                from django.contrib.gis.geos import Polygon
                bbox_polygon = Polygon.from_bbox((west, south, east, north))
                queryset = queryset.filter(coverage__geometry__intersects=bbox_polygon)
                
            except Exception as e:
                print(f"Spatial filtering error for location '{query}': {e}")
                # Fallback: return all datasets if spatial filtering fails
                # This ensures location search doesn't completely fail
                pass
        
        return {
            'queryset': queryset,
            'total_count': queryset.count(),
            'query_info': {
                'text': None,
                'location': query,
                'geocoded_location': geocoded_location
            }
        }

    def _search_by_text_safe(self, query, request):
        """Safe text search with error handling"""
        try:
            return self._search_by_text(query, request)
        except Exception as e:
            print(f"Text search failed: {e}")
            return self._empty_search_result()

    def _search_by_location_safe(self, query, request):
        """Safe location search with error handling"""
        try:
            return self._search_by_location(query, request)
        except Exception as e:
            print(f"Location search failed: {e}")
            return self._empty_search_result()

    def _empty_search_result(self):
        """Return empty search result structure"""
        empty_queryset = Dataset.objects.none()
        return {
            'queryset': empty_queryset,
            'total_count': 0,
            'query_info': {
                'text': None,
                'location': None,
                'geocoded_location': None
            }
        }

    def _build_hybrid_response(self, query, results, strategy, search_time_ms):
        """Build final response with primary/secondary result classification"""
        text_results = results.get('text', self._empty_search_result())
        location_results = results.get('location', self._empty_search_result())
        
        text_count = text_results['total_count']
        location_count = location_results['total_count']
        
        # Determine primary results based on strategy and result quality
        primary_type, primary_results, secondary_results = self._classify_results(
            text_results, location_results, strategy, query
        )
        
        # Calculate confidence score
        confidence_score = self._calculate_confidence_score(
            primary_results['total_count'], 
            secondary_results['total_count']
        )
        
        # Build alternative results preview if secondary has results
        alternative_results = None
        has_alternatives = secondary_results['total_count'] > 0
        
        if has_alternatives:
            # Get preview of alternative results (first 5)
            alt_queryset = secondary_results['queryset'][:5]
            from datasets.serializers import DatasetMinimalSerializer
            alt_serializer = DatasetMinimalSerializer(alt_queryset, many=True)
            
            alternative_results = {
                'type': 'location' if primary_type == 'text' else 'text',
                'results': alt_serializer.data,
                'total_count': secondary_results['total_count'],
                'query_info': secondary_results['query_info']
            }
        
        return {
            'primary_queryset': primary_results['queryset'],
            'primary_type': primary_type,
            'text_count': text_count,
            'location_count': location_count,
            'search_time_ms': search_time_ms,
            'confidence_score': confidence_score,
            'has_alternatives': has_alternatives,
            'alternative_results': alternative_results,
            'query_info': primary_results['query_info']
        }

    def _classify_results(self, text_results, location_results, strategy, query):
        """Classify which results should be primary vs secondary"""
        text_count = text_results['total_count']
        location_count = location_results['total_count']
        
        # Location priority strategy
        if strategy == 'location_priority' and location_count > 0:
            return 'location', location_results, text_results
        
        # No location results available
        if location_count == 0 and text_count > 0:
            return 'text', text_results, location_results
            
        # No text results available
        if text_count == 0 and location_count > 0:
            return 'location', location_results, text_results
        
        # Both have results - apply heuristics
        if location_count > 0 and text_count > 0:
            # For single-word queries, prefer location if substantial results
            if len(query.split()) == 1 and location_count >= 5:
                return 'location', location_results, text_results
            
            # If location results significantly outnumber text results
            if location_count > text_count * 2:
                return 'location', location_results, text_results
                
            # Default to text results for multi-word queries
            return 'text', text_results, location_results
        
        # Fallback - prefer text results 
        return 'text', text_results, location_results

    def _calculate_confidence_score(self, primary_count, secondary_count):
        """Calculate confidence in primary result selection"""
        if primary_count == 0:
            return 0.0
        
        if secondary_count == 0:
            return 1.0
        
        # Confidence based on result count ratio
        total = primary_count + secondary_count
        return round(primary_count / total, 2)
    
    def _apply_text_search(self, queryset, query):
        """Apply comprehensive text search using normalized schema fields"""
        search_terms = [term.strip() for term in query.split()]
        
        for term in search_terms:
            # Create search Q object using only fields that exist in normalized schema
            search_q = (
                Q(title__icontains=term) |
                Q(description__icontains=term) |
                Q(data_source__name__icontains=term) |
                Q(classification_links__classification__label__icontains=term)
            )
            
            queryset = queryset.filter(search_q)
        
        return queryset.distinct()
>>>>>>> origin/main
    
    def _apply_spatial_filters(self, queryset, request):
        """Apply spatial filtering based on request parameters"""
        bbox = request.query_params.get('bbox')
        geometry = request.query_params.get('geometry')
<<<<<<< HEAD
        
        if bbox:
            try:
                west, south, east, north = map(float, bbox.split(','))
                queryset = queryset.filter(
                    bbox_west__lte=east,
                    bbox_east__gte=west,
                    bbox_south__lte=north,
                    bbox_north__gte=south
                )
            except (ValueError, TypeError):
                pass
        
        elif geometry:
            try:
                geom = GEOSGeometry(geometry)
                queryset = queryset.filter(geometry__intersects=geom)
=======
        lat = request.query_params.get('lat')
        lon = request.query_params.get('lon')
        radius_km = request.query_params.get('radius_km', '50')  # Default 50km radius
        
        # Priority order: bbox > lat/lon > geometry
        if bbox:
            try:
                west, south, east, north = map(float, bbox.split(','))
                # Use coverage geometry for spatial filtering in normalized schema
                from django.contrib.gis.geos import Polygon
                bbox_polygon = Polygon.from_bbox((west, south, east, north))
                queryset = queryset.filter(coverage__geometry__intersects=bbox_polygon)
            except (ValueError, TypeError):
                pass
        
        elif lat and lon:
            # Proximity-based filtering using lat/lon point
            try:
                lat_val = float(lat)
                lon_val = float(lon)
                radius_val = float(radius_km)
                
                # Create a buffer around the point for proximity search
                from django.contrib.gis.geos import Point
                from django.contrib.gis.measure import Distance
                
                point = Point(lon_val, lat_val, srid=4326)  # WGS84
                buffer_distance = Distance(km=radius_val)
                
                # Use geometry intersection with the buffer
                buffer_geom = point.buffer(buffer_distance.m / 111000)  # Approximate degrees conversion
                queryset = queryset.filter(coverage__geometry__intersects=buffer_geom)
                
            except (ValueError, TypeError) as e:
                logger.warning(f"Invalid lat/lon parameters for spatial filtering: lat={lat}, lon={lon}, radius={radius_km} - {e}")
        
        elif geometry:
            try:
                geom = GEOSGeometry(geometry)
                queryset = queryset.filter(coverage__geometry__intersects=geom)
>>>>>>> origin/main
            except Exception:
                pass
        
        return queryset
    
    def _apply_filters(self, queryset, request):
<<<<<<< HEAD
        """Apply additional filters"""
        # Format filter
        format_filter = request.query_params.get('format')
        if format_filter:
            queryset = queryset.filter(format__iexact=format_filter)
        
        # Data source filter
        source_filter = request.query_params.get('source')
        if source_filter:
            queryset = queryset.filter(data_source__name__icontains=source_filter)
=======
        """Apply additional filters with support for multiple values"""
        # Format filter - check formats_available array from endpoints (supports multiple values)
        format_filter = request.query_params.get('file_format')
        if format_filter:
            format_values = [f.strip() for f in format_filter.split(',') if f.strip()]
            if format_values:
                format_q = Q()
                for format_val in format_values:
                    format_q |= Q(endpoints__formats_available__contains=[format_val])
                queryset = queryset.filter(format_q).distinct()

        # Access method filter - check method from endpoints (supports multiple values)
        access_method_filter = request.query_params.get('access_method')
        if access_method_filter:
            method_values = [m.strip() for m in access_method_filter.split(',') if m.strip()]
            if method_values:
                method_q = Q()
                for method_val in method_values:
                    method_q |= Q(endpoints__method=method_val)
                queryset = queryset.filter(method_q).distinct()

        # Data type filter (single value)
        data_type_filter = request.query_params.get('data_type')
        if data_type_filter:
            queryset = queryset.filter(data_type__iexact=data_type_filter)
        
        # Data source filter (supports multiple values)
        source_filter = request.query_params.get('source')
        if source_filter:
            source_values = [s.strip() for s in source_filter.split(',') if s.strip()]
            if source_values:
                source_q = Q()
                for source_val in source_values:
                    source_q |= Q(data_source__name__icontains=source_val)
                queryset = queryset.filter(source_q)
        
        # Licensing filter (supports multiple values)
        licensing_filter = request.query_params.get('licensing')
        if licensing_filter:
            licensing_values = [l.strip() for l in licensing_filter.split(',') if l.strip()]
            if licensing_values:
                licensing_q = Q()
                for licensing_val in licensing_values:
                    licensing_q |= Q(licensing__iexact=licensing_val)
                queryset = queryset.filter(licensing_q)
>>>>>>> origin/main
        
        # Date range filters
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        
        if date_from:
            queryset = queryset.filter(
                Q(temporal_end__gte=date_from) | Q(temporal_end__isnull=True)
            )
        
        if date_to:
            queryset = queryset.filter(
                Q(temporal_start__lte=date_to) | Q(temporal_start__isnull=True)
            )
        
        return queryset
    
<<<<<<< HEAD
    def _get_facets(self, queryset):
        """Generate faceted search results"""
        return {
            'formats': list(
                queryset.exclude(format='')
                .values('format')
                .annotate(count=Count('format'))
                .order_by('-count')[:10]
            ),
            'data_sources': list(
                queryset.values('data_source__name')
                .annotate(count=Count('data_source'))
                .order_by('-count')[:10]
            ),
            'years': list(
                queryset.exclude(temporal_start__isnull=True)
                .extra(select={'year': 'EXTRACT(year FROM temporal_start)'})
                .values('year')
                .annotate(count=Count('year'))
                .order_by('-year')[:10]
            )
        }
=======
    def _apply_ordering(self, queryset, request):
        """Apply ordering to the queryset"""
        ordering_param = request.query_params.get('ordering')
        if not ordering_param:
            # Default ordering using quality fields that exist in normalized schema
            return queryset.order_by('-quality_completeness', '-updated_at')
        
        # Handle descending order (starts with -)
        is_descending = ordering_param.startswith('-')
        field_name = ordering_param.lstrip('-')
        
        # Map frontend field names to database field names
        field_mapping = {
            'source': 'data_source__name',
            'last_updated': 'updated_at',
        }
        mapped_field = field_mapping.get(field_name, field_name)
        
        # Validate allowed ordering fields for normalized schema
        allowed_fields = [
            'created_at', 'updated_at', 'title', 'temporal_start', 
            'quality_completeness', 'quality_accuracy', 'quality_currentness',
            'data_type', 'licensing', 'data_source__name'
        ]
        
        if mapped_field in allowed_fields:
            final_ordering = f"-{mapped_field}" if is_descending else mapped_field
            return queryset.order_by(final_ordering)
        else:
            # Fall back to default ordering for invalid fields
            return queryset.order_by('-quality_completeness', '-updated_at')
    
    def _get_facets(self, queryset, request=None):
        """Generate comprehensive faceted search results with availability information"""
        # Get the base queryset without filters for complete facet lists
        base_queryset = self._get_base_queryset(request) if request else Dataset.objects.filter(is_active=True)
        
        # Get both filtered and unfiltered facets
        facets = {
            'data_sources': self._get_merged_facets(
                base_queryset.values('data_source__name').annotate(total=Count('data_source')).order_by('-total')[:15],
                queryset.values('data_source__name').annotate(count=Count('data_source')).order_by('-count'),
                'data_source__name'
            ),
            'data_types': self._get_merged_facets(
                base_queryset.exclude(data_type='').values('data_type').annotate(total=Count('data_type')).order_by('-total'),
                queryset.exclude(data_type='').values('data_type').annotate(count=Count('data_type')).order_by('-count'),
                'data_type'
            ),
            'formats': self._get_format_facets(queryset),
            'access_methods': self._get_access_method_facets(queryset),
            'licensing': self._get_merged_facets(
                base_queryset.exclude(licensing='').values('licensing').annotate(total=Count('licensing')).order_by('-total'),
                queryset.exclude(licensing='').values('licensing').annotate(count=Count('licensing')).order_by('-count'),
                'licensing'
            ),
            'classifications': self._get_classification_facets(queryset),
        }
        
        return facets
    
    def _get_base_queryset(self, request):
        """Get base queryset with only spatial filters applied"""
        queryset = Dataset.objects.filter(is_active=True)
        
        # Only apply spatial filters to base queryset
        bbox = request.query_params.get('bbox') if request else None
        if bbox:
            try:
                west, south, east, north = map(float, bbox.split(','))
                from django.contrib.gis.geos import Polygon
                bbox_polygon = Polygon.from_bbox((west, south, east, north))
                # Use coverage geometry for spatial filtering in normalized schema
                queryset = queryset.filter(coverage__geometry__intersects=bbox_polygon)
            except (ValueError, TypeError):
                pass
        
        return queryset
    
    def _get_merged_facets(self, base_facets, filtered_facets, key_field):
        """Merge base and filtered facets to show availability"""
        # Create lookup for filtered counts
        filtered_lookup = {item[key_field]: item['count'] for item in filtered_facets}
        
        # Build merged list with availability info
        merged = []
        for item in base_facets:
            key = item[key_field]
            merged.append({
                key_field: key,
                'count': filtered_lookup.get(key, 0),
                'total': item['total'],
                'available': key in filtered_lookup
            })
        
        return merged
    
    def _get_merged_array_facets(self, base_queryset, filtered_queryset, field_name):
        """Get merged facets for array fields"""
        base_facets = self._get_array_field_facets(base_queryset, field_name, limit=getattr(settings, 'GAZETTEER_FACET_DEFAULT_LIMIT', 20))
        filtered_facets = self._get_array_field_facets(filtered_queryset, field_name, limit=getattr(settings, 'GAZETTEER_FACET_DEFAULT_LIMIT', 20))
        
        # Create lookup for filtered counts
        filtered_lookup = {item['item']: item['count'] for item in filtered_facets}
        
        # Build merged list
        merged = []
        seen = set()
        
        # Add all base items with current counts
        for item in base_facets:
            merged.append({
                'item': item['item'],
                'count': filtered_lookup.get(item['item'], 0),
                'total': item['count'],
                'available': item['item'] in filtered_lookup
            })
            seen.add(item['item'])
        
        # Add any filtered items not in base (shouldn't happen but safety check)
        for item in filtered_facets:
            if item['item'] not in seen:
                merged.append({
                    'item': item['item'],
                    'count': item['count'],
                    'total': item['count'],
                    'available': True
                })
        
        return merged
    
    def _get_array_field_facets(self, queryset, field_name, is_array=True, limit=None):
        """Extract facets from ArrayField or regular field"""
        from django.db import connection
        
        if limit is None:
            limit = getattr(settings, 'GAZETTEER_FACET_DEFAULT_LIMIT', 15)
        
        with connection.cursor() as cursor:
            queryset_ids = list(queryset.values_list('id', flat=True))
            
            if not queryset_ids:
                return []
            
            if is_array:
                # For ArrayField - unnest the array and count occurrences
                cursor.execute(f"""
                    SELECT unnest({field_name}) as item, COUNT(*) as count
                    FROM dataset
                    WHERE id IN %s AND {field_name} IS NOT NULL AND {field_name} != '{{}}'
                    GROUP BY item
                    ORDER BY count DESC
                    LIMIT %s
                """, [tuple(queryset_ids), limit])
            else:
                # For regular field
                cursor.execute(f"""
                    SELECT {field_name} as item, COUNT(*) as count
                    FROM dataset
                    WHERE id IN %s AND {field_name} IS NOT NULL AND {field_name} != ''
                    GROUP BY {field_name}
                    ORDER BY count DESC
                    LIMIT %s
                """, [tuple(queryset_ids), limit])
            
            return [{'item': row[0], 'count': row[1]} for row in cursor.fetchall()]
    
    def _get_classification_facets(self, queryset):
        """Get classification facets from normalized schema"""
        return list(
            queryset.values('classification_links__classification__label')
            .annotate(count=Count('id'))
            .filter(classification_links__classification__label__isnull=False)
            .order_by('-count')[:20]
        )
    
    def _get_format_facets(self, queryset):
        """Get format facets from endpoints relationship"""
        formats = []
        format_counts = {}
        
        # Get all formats from endpoints
        endpoints_with_formats = queryset.values_list('endpoints__formats_available', flat=True)
        
        for formats_array in endpoints_with_formats:
            if formats_array:
                for format_name in formats_array:
                    format_counts[format_name] = format_counts.get(format_name, 0) + 1
        
        return [
            {'formats_available': format_name, 'count': count}
            for format_name, count in sorted(format_counts.items(), key=lambda x: x[1], reverse=True)
        ]

    def _get_access_method_facets(self, queryset):
        """Get access method facets from endpoints relationship"""
        method_counts = {}

        # Get all methods from endpoints
        endpoints_with_methods = queryset.values_list('endpoints__method', flat=True)

        for method in endpoints_with_methods:
            if method:
                method_counts[method] = method_counts.get(method, 0) + 1

        return [
            {'method': method_name, 'count': count}
            for method_name, count in sorted(method_counts.items(), key=lambda x: x[1], reverse=True)
        ]
    
    def _geocode_location(self, location_query):
        """Geocode location using tiered approach with enhanced global field support and backward compatibility"""
        from .geocoding import get_geocoding_service
        from datasets.datasets_models import GlobalGazetteer
        from datasets.utils.api_compatibility import build_enhanced_geocoding_response, get_api_version_from_request
        
        logger.error(f"SearchView._geocode_location: Starting for location: {location_query}")
        
        try:
            # Get API version for response compatibility
            api_version = get_api_version_from_request(getattr(self, 'request', None))
            
            # Extract and normalize country code from request if available
            country_code = None
            bbox_list = None
            try:
                request_obj = getattr(self, 'request', None)
                if request_obj and hasattr(request_obj, 'query_params'):
                    raw_country_code = request_obj.query_params.get('country_code') or request_obj.query_params.get('country')
                    if raw_country_code:
                        country_code = normalize_country_code(raw_country_code)
                        if not country_code:
                            logger.warning(f"Invalid country code in geocoding: {raw_country_code}")
                    
                    # Check for bbox parameter
                    bbox_param = request_obj.query_params.get('bbox')
                    if bbox_param:
                        try:
                            bbox_coords = [float(coord.strip()) for coord in bbox_param.split(',')]
                            if len(bbox_coords) == 4:
                                bbox_list = bbox_coords
                        except (ValueError, TypeError):
                            pass
                            
            except Exception as e:
                logger.error(f"Error extracting parameters for geocoding: {e}")
            
            # Initialize gazetteer_manager to None to avoid undefined variable risk
            gazetteer_manager = None
            
            # Tier 1: Try fast gazetteer search first
            try:
                gazetteer_manager = GlobalGazetteer.cached_objects
                logger.error(f"SearchView._geocode_location: gazetteer_manager: {gazetteer_manager}")
                
                # Use fast_geocode for common queries
                if len(location_query.strip()) <= getattr(settings, 'GAZETTEER_TIER1_MAX_QUERY_LENGTH', 3):
                    logger.error(f"SearchView._geocode_location: Trying fast_geocode for short query: {location_query}")
                    gazetteer_results = gazetteer_manager.fast_geocode(
                        location_query, country_code=country_code, max_results=5
                    )
                    
                    if gazetteer_results:
                        result = self._apply_disambiguation_logic(gazetteer_results, location_query, country_code)
                        logger.error(f"Fast gazetteer geocoding success for: {location_query}")

                        # Build enhanced response with disambiguation metadata
                        response_data = {
                            'lat': result.lat,
                            'lon': result.lon,
                            'display_name': result.display_name,
                            'buffer_km': getattr(result, 'buffer_km', 5.0),
                            'place_type': result.place_type,
                            'feature_class': getattr(result, 'feature_class', 'P'),
                            'importance': getattr(result, 'importance', 0.5),
                            'country_code': getattr(result, 'country_code', None),
                            'country_name': getattr(result, 'country_name', None),
                            'admin_hierarchy': result.get_admin_hierarchy() if hasattr(result, 'get_admin_hierarchy') else {},
                            'confidence_score': normalize_confidence_score(getattr(result, 'confidence_score', 0.8), 'local_gazetteer'),
                            'search_tier': getattr(result, 'search_tier', 1),
                            # Enhanced global fields
                            'alternate_names': getattr(result, 'alternate_names', []),
                            'language_codes': getattr(result, 'language_codes', []),
                            'feature_code': getattr(result, 'feature_code', None),
                            'elevation': getattr(result, 'elevation', None),
                            'timezone': getattr(result, 'timezone', None),
                            'modification_date': getattr(result, 'modification_date', None),
                            'external_id': getattr(result, 'external_id', None),
                            # Disambiguation metadata
                            'total_candidates': len(gazetteer_results),
                            'disambiguation_needed': len(gazetteer_results) > 1,
                            'alternatives': self._format_alternatives(gazetteer_results[1:4]) if len(gazetteer_results) > 1 else []
                        }

                        return build_enhanced_geocoding_response(
                            type('GeocodingResult', (), response_data)(),
                            source='gazetteer_tier1',
                            provider='local_gazetteer',
                            api_version=api_version
                        )
                else:
                    logger.error(f"SearchView._geocode_location: Skipping fast_geocode, query too long: {len(location_query.strip())} chars")
            except Exception as e:
                logger.error(f"Fast gazetteer geocoding failed for '{location_query}': {e}")
            
            # Tier 2: Try comprehensive gazetteer search
            if gazetteer_manager is not None:
                try:
                    logger.error(f"SearchView._geocode_location: Trying comprehensive_search for: {location_query}")
                    comprehensive_results = gazetteer_manager.comprehensive_search(
                        location_query, country_code=country_code, max_results=5
                    )
                    logger.error(f"SearchView._geocode_location: comprehensive_search returned {len(comprehensive_results) if comprehensive_results else 0} results")
                    
                    if comprehensive_results:
                        result = self._apply_disambiguation_logic(comprehensive_results, location_query, country_code)
                        logger.error(f"Comprehensive gazetteer geocoding success for: {location_query} -> {result.name}")

                        # Build enhanced response with disambiguation metadata
                        response_data = {
                            'lat': result.lat,
                            'lon': result.lon,
                            'display_name': result.display_name,
                            'buffer_km': getattr(result, 'buffer_km', 10.0),
                            'place_type': getattr(result, 'place_type', 'place'),
                            'place_class': getattr(result, 'place_class', None),  # Use safe access
                            'feature_class': getattr(result, 'feature_class', 'P'),
                            'importance': getattr(result, 'importance', 0.5),
                            'country_code': getattr(result, 'country_code', None),
                            'country_name': getattr(result, 'country_name', None),
                            'admin_hierarchy': result.get_admin_hierarchy() if hasattr(result, 'get_admin_hierarchy') else {},
                            'confidence_score': normalize_confidence_score(getattr(result, 'confidence_score', 0.7), 'local_gazetteer'),
                            'search_tier': getattr(result, 'search_tier', 2),
                            # Enhanced global fields
                            'alternate_names': getattr(result, 'alternate_names', []),
                            'language_codes': getattr(result, 'language_codes', []),
                            'feature_code': getattr(result, 'feature_code', None),
                            'elevation': getattr(result, 'elevation', None),
                            'timezone': getattr(result, 'timezone', None),
                            'modification_date': getattr(result, 'modification_date', None),
                            'external_id': getattr(result, 'external_id', None),
                            # Disambiguation metadata
                            'total_candidates': len(comprehensive_results),
                            'disambiguation_needed': len(comprehensive_results) > 1,
                            'alternatives': self._format_alternatives(comprehensive_results[1:4]) if len(comprehensive_results) > 1 else []
                        }

                        return build_enhanced_geocoding_response(
                            type('GeocodingResult', (), response_data)(),
                            source='gazetteer_comprehensive',
                            provider='local_gazetteer',
                            api_version=api_version
                        )
                    else:
                        logger.error(f"SearchView._geocode_location: comprehensive_search returned empty results")
                except Exception as e:
                    logger.error(f"Comprehensive gazetteer geocoding failed for '{location_query}': {e}")
            else:
                logger.error(f"Gazetteer manager not available, skipping comprehensive search for '{location_query}'")
            
            # Tier 3: Fallback to external geocoding service
            logger.error(f"SearchView._geocode_location: Trying external geocoding service")
            geocoding_service = get_geocoding_service()
            result = geocoding_service.geocode(location_query, country_code=country_code, bbox=bbox_list)
            
            if result:
                logger.error(f"External geocoding service success for: {location_query}")
                # Convert GeocodeResult to enhanced dictionary format with backward compatibility
                response_data = {
                    'lat': result.lat,
                    'lon': result.lon,
                    'display_name': result.display_name,
                    'buffer_km': result.buffer_km,
                    'place_type': result.place_type,
                    'place_class': result.place_class,
                    'feature_class': getattr(result, 'feature_class', result.place_class),
                    'importance': result.importance,
                    'country_code': result.country_code,
                    'country_name': result.country_name,
                    'admin_hierarchy': result.admin_hierarchy,
                    'confidence_score': normalize_confidence_score(result.confidence_score, result.provider_name),
                    'search_tier': 3,
                    # Additional fields from external service if available
                    'alternate_names': getattr(result, 'alternate_names', []),
                    'language_codes': getattr(result, 'language_codes', []),
                    'feature_code': getattr(result, 'feature_code', None),
                    'elevation': getattr(result, 'elevation', None),
                    'timezone': getattr(result, 'timezone', None),
                    'modification_date': getattr(result, 'modification_date', None),
                    'external_id': getattr(result, 'external_id', None)
                }
                
                return build_enhanced_geocoding_response(
                    type('GeocodingResult', (), response_data)(),
                    source='external_geocoding',
                    provider=result.provider_name,
                    api_version=api_version
                )
            else:
                logger.error(f"All geocoding tiers failed for location: {location_query}")
                return None
                
        except Exception as e:
            logger.error(f"Tiered geocoding service error for '{location_query}': {e}")
            return None

    def _apply_disambiguation_logic(self, candidates, location_query, country_code=None):
        """Apply intelligent disambiguation logic to select best candidate from multiple results"""

        if len(candidates) <= 1:
            return candidates[0] if candidates else None

        # Filter out clearly irrelevant results using strict matching
        query_lower = location_query.lower().strip()
        relevant_candidates = []
        
        def is_relevant_match(candidate_text, query):
            """Check if candidate is a relevant match using strict criteria"""
            if not candidate_text or not query:
                return False
                
            candidate_lower = candidate_text.lower()
            
            # 1. Exact match (highest relevance)
            if query == candidate_lower:
                return True
                
            # 2. Exact word boundary match (e.g., "monaco" matches "Monaco, France" but not "Mongolia")
            import re
            # Use word boundary to ensure we match complete words
            word_pattern = r'\b' + re.escape(query) + r'\b'
            if re.search(word_pattern, candidate_lower):
                return True
                
            # 3. Starts with match for longer queries (e.g., "monaco" matches "Monaco-Ville")
            if len(query) >= 4 and candidate_lower.startswith(query):
                return True
                
            return False
        
        for candidate in candidates:
            display_name = getattr(candidate, 'display_name', '')
            name = getattr(candidate, 'name', '')
            
            # Check primary name fields with strict matching
            if is_relevant_match(display_name, query_lower) or is_relevant_match(name, query_lower):
                relevant_candidates.append(candidate)
                continue
            
            # Check alternate names if available
            alternate_names = getattr(candidate, 'alternate_names', [])
            if any(is_relevant_match(alt_name, query_lower) for alt_name in alternate_names):
                relevant_candidates.append(candidate)
                continue
        
        # If we filtered out all results, return None to force external geocoding fallback
        if not relevant_candidates:
            logger.error(f"All gazetteer candidates irrelevant for '{location_query}', forcing external geocoding")
            return None
        else:
            logger.error(f"Filtered candidates from {len(candidates)} to {len(relevant_candidates)} relevant ones")
        
        candidates = relevant_candidates

        # Apply disambiguation strategies in order of priority

        # Strategy 1: Exact country code match (if user provided one)
        if country_code:
            country_matches = [c for c in candidates if getattr(c, 'country_code', '').upper() == country_code.upper()]
            if country_matches:
                return self._rank_by_importance(country_matches)[0]

        # Strategy 2: Prioritize countries over other place types for country-like queries
        # Check if query looks like a country name
        country_like_query = len(location_query.strip()) > 2 and location_query.strip().title() == location_query.strip()
        if country_like_query:
            # Look for country-level features (administrative divisions, independent political entities)
            country_candidates = [c for c in candidates if getattr(c, 'feature_class', '') == 'A' and 
                                getattr(c, 'feature_code', '').upper() in ['PCLI', 'PCL']]  # Independent political entity, political entity
            if country_candidates:
                logger.error(f"Disambiguation: Using country priority for '{location_query}'")
                return self._rank_by_importance(country_candidates)[0]

        # Strategy 3: Geographic context bias (UK first for this platform)
        platform_country_bias = ['GBR', 'GB']  # UK bias for WhatsWhere platform
        for bias_country in platform_country_bias:
            biased_matches = [c for c in candidates if getattr(c, 'country_code', '').upper() == bias_country.upper()]
            if biased_matches:
                logger.info(f"Disambiguation: Using {bias_country} bias for '{location_query}'")
                return self._rank_by_importance(biased_matches)[0]

        # Strategy 4: Prefer populated places over administrative regions
        populated_places = [c for c in candidates if getattr(c, 'feature_class', '') == 'P']
        if populated_places:
            return self._rank_by_importance(populated_places)[0]

        # Strategy 5: Prefer higher importance/population
        return self._rank_by_importance(candidates)[0]

    def _rank_by_importance(self, candidates):
        """Rank candidates by importance, population, and confidence"""
        def get_ranking_score(candidate):
            importance = getattr(candidate, 'importance', 0.0)
            population = getattr(candidate, 'population', 0)
            confidence = getattr(candidate, 'confidence_score', 0.0)

            # Normalize population (log scale to prevent domination by mega-cities)
            pop_score = min(1.0, (population / 1000000) ** 0.3) if population > 0 else 0.0

            return (importance * 0.4) + (pop_score * 0.35) + (confidence * 0.25)

        return sorted(candidates, key=get_ranking_score, reverse=True)

    def _format_alternatives(self, alternatives):
        """Format alternative location candidates for frontend display"""
        formatted = []
        for alt in alternatives[:3]:  # Limit to 3 alternatives
            formatted.append({
                'lat': getattr(alt, 'lat', 0),
                'lon': getattr(alt, 'lon', 0),
                'display_name': getattr(alt, 'display_name', ''),
                'country_code': getattr(alt, 'country_code', ''),
                'country_name': getattr(alt, 'country_name', ''),
                'place_type': getattr(alt, 'place_type', ''),
                'importance': getattr(alt, 'importance', 0.0),
                'population': getattr(alt, 'population', 0),
                'confidence_score': getattr(alt, 'confidence_score', 0.0)
            })
        return formatted
    
    def _choose_serializer(self, request, queryset, datasets_page):
        """
        Choose appropriate serializer based on search context and result density
        """
        query = request.query_params.get('q', '').strip()
        bbox = request.query_params.get('bbox')
        result_count = len(datasets_page)
        total_results = queryset.count()
        
        # Detect search context patterns
        import re
        
        # High precision contexts - use minimal serializer for performance
        postcode_pattern = r'^[A-Z]{1,2}[0-9][A-Z0-9]?\s?[0-9][A-Z]{2}$'
        address_patterns = [
            r'\d+\s+[A-Z][a-z]+\s+(Street|Road|Avenue|Lane|Drive|Close|Way|Place)',
            r'\d+[A-Z]?\s+[A-Z][a-z]+\s+(St|Rd|Ave|Ln|Dr|Cl)',
        ]
        
        is_postcode = re.match(postcode_pattern, query.upper().replace(' ', '')) if query else False
        is_address = any(re.search(pattern, query, re.IGNORECASE) for pattern in address_patterns) if query else False
        
        # Calculate search area size if bbox provided
        search_area_size = None
        if bbox:
            try:
                west, south, east, north = map(float, bbox.split(','))
                # Rough area calculation in square degrees
                search_area_size = (east - west) * (north - south)
            except (ValueError, TypeError):
                pass
        
        # Enhanced decision logic for serializer selection
        if is_postcode or is_address:
            # High precision searches - balance detail vs performance
            if total_results >= 50:
                return DatasetMinimalSerializer
            elif total_results >= 20:
                return DatasetListSerializer
            else:
                return DatasetEnhancedListSerializer
        elif search_area_size and search_area_size < 0.01:
            # Small area searches - prioritize detail over performance for local searches
            if total_results >= 30:
                return DatasetListSerializer
            else:
                return DatasetEnhancedListSerializer
        elif search_area_size and search_area_size > 1.0:
            # Large area searches - enhanced detail with geometry for regional context
            return DatasetEnhancedListSerializer
        elif total_results <= 15:
            # Few results - show enhanced detail
            return DatasetEnhancedListSerializer
        elif total_results >= 100:
            # Many results - use minimal for performance
            return DatasetMinimalSerializer
        else:
            # Default to standard list serializer (16-99 results, medium areas)
            return DatasetListSerializer
>>>>>>> origin/main

class AutocompleteView(APIView):
    """
    Autocomplete suggestions for search queries
    """
    
<<<<<<< HEAD
    def get(self, request):
        query = request.query_params.get('q', '').strip()
        limit = int(request.query_params.get('limit', 10))
=======
    # Class-level cache for debouncing rapid autocomplete requests
    _autocomplete_cache = {}
    _cache_ttl = 5  # 5 seconds TTL for very short-term caching
    _cache_lock = threading.Lock()
    
    def get(self, request):
        query = request.query_params.get('q', '').strip()
        limit = min(int(request.query_params.get('limit', getattr(settings, 'GAZETTEER_API_DEFAULT_LIMIT', 15))), getattr(settings, 'GAZETTEER_API_MAX_LIMIT', 100))
        suggestion_type = request.query_params.get('type', 'all')  # 'all', 'themes', 'locations', 'titles'
>>>>>>> origin/main
        
        if len(query) < 2:
            return Response({'suggestions': []})
        
<<<<<<< HEAD
        # Search in titles and keywords
        datasets = Dataset.objects.filter(
            is_public=True,
            is_available=True
        )
        
        # Title suggestions
        title_matches = datasets.filter(
            title__icontains=query
        ).values_list('title', flat=True)[:limit//2]
        
        # Keyword suggestions
        keyword_matches = []
        for dataset in datasets.exclude(keywords=[])[:100]:  # Limit to avoid performance issues
            for keyword in dataset.keywords:
                if query.lower() in keyword.lower() and keyword not in keyword_matches:
                    keyword_matches.append(keyword)
                if len(keyword_matches) >= limit//2:
                    break
            if len(keyword_matches) >= limit//2:
                break
        
        all_suggestions = list(title_matches) + keyword_matches
        
        return Response({
            'suggestions': all_suggestions[:limit],
            'query': query
        })
=======
        # Create cache key from request parameters for debouncing
        country_code = request.query_params.get('country_code', '')
        cache_key = f"{query}|{limit}|{suggestion_type}|{country_code}".lower()
        
        # Check short-term cache for rapid successive requests (debouncing)
        with self._cache_lock:
            current_time = time.time()
            
            # Clean expired entries
            expired_keys = [k for k, v in self._autocomplete_cache.items() 
                           if current_time - v['timestamp'] > self._cache_ttl]
            for k in expired_keys:
                del self._autocomplete_cache[k]
            
            # Check for cached result
            if cache_key in self._autocomplete_cache:
                cached_entry = self._autocomplete_cache[cache_key]
                if current_time - cached_entry['timestamp'] <= self._cache_ttl:
                    logger.debug(f"Autocomplete cache hit for: {query}")
                    return Response(cached_entry['response'])
        
        suggestions = []
        
        # Calculate per-type limits to avoid zero allocation for small limits
        if suggestion_type != 'all':
            # If single type requested, allocate full limit to that type
            type_limit = limit
        else:
            # If 'all' types, ensure at least 1 suggestion per type and total doesn't exceed limit
            min_per_type = 1
            num_types = 3  # titles, themes, locations
            if limit < num_types:
                # For very small limits, allocate evenly with some types getting 0
                type_limit = max(1, limit // num_types)
            else:
                # Allocate at least min_per_type, distribute remainder
                type_limit = max(min_per_type, limit // num_types)
        
        if suggestion_type in ['all', 'titles']:
            suggestions.extend(self._get_title_suggestions(query, type_limit))
        
        if suggestion_type in ['all', 'themes']:
            suggestions.extend(self._get_thematic_suggestions(query, type_limit))
        
        if suggestion_type in ['all', 'locations']:
            suggestions.extend(self._get_location_suggestions(query, type_limit))
        
        # Remove duplicates while preserving order
        seen = set()
        unique_suggestions = []
        for suggestion in suggestions:
            suggestion_key = suggestion['text'].lower() if isinstance(suggestion, dict) else suggestion.lower()
            if suggestion_key not in seen:
                seen.add(suggestion_key)
                unique_suggestions.append(suggestion)
        
        # Sort suggestions by confidence, frequency, then alphabetically
        unique_suggestions.sort(key=lambda s: (
            float(s.get('confidence_score') or 0),
            int(s.get('frequency') or 0),
            s['text'].lower()
        ), reverse=True)
        
        # Ensure total suggestions don't exceed the overall limit
        unique_suggestions = unique_suggestions[:limit]
        
        response_data = {
            'suggestions': unique_suggestions,
            'query': query,
            'suggestion_types': {
                'titles': len([s for s in unique_suggestions if s.get('type') == 'title']),
                'themes': len([s for s in unique_suggestions if s.get('type') == 'theme']),
                'locations': len([s for s in unique_suggestions if s.get('type') == 'location']),
            }
        }
        
        # Cache the response for debouncing rapid successive requests
        with self._cache_lock:
            self._autocomplete_cache[cache_key] = {
                'response': response_data,
                'timestamp': time.time()
            }
        
        return Response(response_data)

    def _get_title_suggestions(self, query, limit):
        """Get title-based suggestions"""
        datasets = Dataset.objects.filter(
            is_public=True,
            is_active=True,
            title__icontains=query
        ).values_list('title', flat=True)[:limit]
        
        return [{'text': title, 'type': 'title'} for title in datasets]
    
    def _get_thematic_suggestions(self, query, limit):
        """Get thematic suggestions from normalized schema classification fields"""
        suggestions = []
        
        # Get suggestions from classifications using correct relationship
        from datasets.models import Classification, Dataset
        from django.db.models import Count
        
        # Fixed: Use correct reverse relationship from Classification to DatasetClassification
        classifications = Classification.objects.filter(
            label__icontains=query
        ).annotate(
            usage_count=Count('datasetclassification')
        ).order_by('-usage_count')[:limit]
        
        for classification in classifications:
            suggestions.append({
                'text': classification.label,
                'type': 'classification',
                'frequency': classification.usage_count
            })
        
        # Get data type suggestions using ORM instead of raw SQL
        from django.db.models import Q
        data_types = Dataset.objects.filter(
            is_public=True,
            is_active=True,
            data_type__icontains=query
        ).exclude(
            data_type__isnull=True
        ).exclude(
            data_type=''
        ).values('data_type').annotate(
            freq=Count('data_type')
        ).order_by('-freq')[:limit]
            
        for data_type in data_types:
            suggestions.append({
                'text': data_type['data_type'],
                'type': 'data_type',
                'frequency': data_type['freq']
            })
        
        # Sort by frequency and return top suggestions
        suggestions.sort(key=lambda x: int(x.get('frequency', 0)), reverse=True)
        return suggestions[:limit]
    
    def _get_location_suggestions(self, query, limit):
        """Get location-based suggestions from gazetteer with tiered search"""
        from datasets.datasets_models import GlobalGazetteer
        from .geocoding import get_geocoding_service
        
        suggestions = []
        
        # Improve country_code extraction with error handling
        qp = {}
        bbox_list = None
        language = None
        try:
            request_obj = getattr(self, 'request', None)
            qp = getattr(request_obj, 'query_params', {}) if request_obj else {}
            
            # Extract language parameter
            language = qp.get('language')
            
            # Support multiple country code formats and normalize to 2-letter ISO format
            country_code = qp.get('country_code') or qp.get('country')
            if country_code:
                # Enhanced server-side logging for country_code normalization
                original_country_code = country_code
                logger.debug(f"Received country_code hint: {original_country_code}")
                
                # Normalize country code using the utility function
                country_code = normalize_country_code(country_code)
                if not country_code:
                    logger.warning(f"Invalid or unsupported country code: {original_country_code}")
                else:
                    logger.debug(f"Successfully normalized country code: {original_country_code} -> {country_code}")
                    logger.debug(f"Normalized country code: {country_code}")
            
            # Read bbox parameter if present
            bbox_param = qp.get('bbox')
            if bbox_param:
                try:
                    # Parse to list of floats [west, south, east, north] 
                    if isinstance(bbox_param, str):
                        bbox_coords = [float(coord.strip()) for coord in bbox_param.split(',')]
                    elif isinstance(bbox_param, list):
                        bbox_coords = [float(coord) for coord in bbox_param]
                    else:
                        raise ValueError(f"Invalid bbox format: {type(bbox_param)}")
                    
                    if len(bbox_coords) == 4:
                        # Validate via _validate_bbox_format
                        from .geocoding import _validate_bbox_format
                        if _validate_bbox_format(bbox_coords):
                            bbox_list = bbox_coords
                            logger.debug(f"Valid bbox parameter: {bbox_list}")
                        else:
                            logger.warning(f"Invalid bbox coordinates: {bbox_coords}")
                    else:
                        logger.warning(f"Bbox must have 4 coordinates, got {len(bbox_coords)}: {bbox_coords}")
                        
                except (ValueError, TypeError) as e:
                    logger.warning(f"Failed to parse bbox parameter '{bbox_param}': {e}")
                
        except Exception as e:
            logger.error(f"Error extracting parameters: {e}")
            country_code = None
            bbox_list = None
        
        # Enhanced GlobalGazetteer search using optimized tiered approach
        try:
            # Use tiered search for autocomplete performance
            search_tier = qp.get('tier', 'auto')
            
            # Optimized tier strategy: Use fast startswith for ≤5 chars, then skip to comprehensive search
            # This avoids the slow icontains queries that take 40+ seconds
            if search_tier == '1' or (search_tier == 'auto' and len(query) <= 5):
                # Fast Tier 1 search using startswith - works well up to 5 characters
                if hasattr(GlobalGazetteer, 'cached_objects') and GlobalGazetteer.cached_objects:
                    places = GlobalGazetteer.cached_objects.fast_geocode(
                        query, country_code=country_code, max_results=limit
                    )
                else:
                    # Fallback to standard manager with startswith (fast)
                    queryset = GlobalGazetteer.objects.filter(search_tier__lte=2)  # Include tier 2 data but use fast query
                    if country_code:
                        queryset = queryset.filter(country_code=country_code.upper())
                    places = list(queryset.filter(name_lower__startswith=query.lower()).order_by('-importance', '-population')[:limit])
                
            else:
                # Skip problematic Tier 2 entirely and go straight to comprehensive search
                # Comprehensive search with Nominatim is much faster than local icontains (35ms vs 40+ seconds)
                
                if hasattr(GlobalGazetteer, 'gazetteer_objects') and GlobalGazetteer.gazetteer_objects:
                    feature_classes = None
                    if bbox_list:
                        # Use bounding box search with all feature types
                        queryset = GlobalGazetteer.gazetteer_objects.get_queryset().within_bounds(bbox_list)
                        places = list(queryset.filter(name_lower__icontains=query.lower()).order_by('-search_tier', '-importance')[:limit])
                    else:
                        # Use comprehensive search with cascading fallback
                        try:
                            places = GlobalGazetteer.gazetteer_objects.comprehensive_search(
                                query, country_code=country_code, 
                                feature_classes=feature_classes, max_results=limit
                            )
                        except Exception as comp_search_error:
                            logger.error(f"Comprehensive search failed: {comp_search_error}")
                            # Fallback to standard search with startswith first, then limited icontains
                            queryset = GlobalGazetteer.objects.all()
                            if country_code:
                                queryset = queryset.filter(country_code=country_code.upper())
                            
                            # Try startswith first (fast)
                            places = list(queryset.filter(name_lower__startswith=query.lower()).order_by('-importance')[:limit])
                            
                            # If not enough results, supplement with limited icontains
                            if len(places) < limit:
                                remaining = limit - len(places)
                                extra_places = list(queryset.filter(
                                    name_lower__icontains=query.lower()
                                ).exclude(
                                    name_lower__startswith=query.lower()
                                ).order_by('-importance')[:remaining])
                                places.extend(extra_places)
                else:
                    # Fallback to optimized standard search
                    queryset = GlobalGazetteer.objects.all()
                    if bbox_list:
                        # Simple bounding box filter
                        from django.contrib.gis.geos import Polygon
                        polygon = Polygon.from_bbox(bbox_list)
                        queryset = queryset.filter(coordinates__within=polygon)
                    elif country_code:
                        queryset = queryset.filter(country_code=country_code.upper())
                    
                    # Use hybrid approach: startswith first, then limited icontains
                    places = list(queryset.filter(name_lower__startswith=query.lower()).order_by('-importance')[:limit])
                    if len(places) < limit:
                        remaining = limit - len(places)
                        extra_places = list(queryset.filter(
                            name_lower__icontains=query.lower()
                        ).exclude(
                            name_lower__startswith=query.lower()
                        ).order_by('-importance')[:remaining])
                        places.extend(extra_places)
            
            # Apply relevance filtering to autocomplete results
            def is_relevant_autocomplete_match(candidate_name, query):
                """Check if candidate is relevant for autocomplete using strict criteria"""
                if not candidate_name or not query:
                    return False
                    
                candidate_lower = candidate_name.lower()
                query_lower = query.lower()
                
                # 1. Exact match (highest relevance)
                if query_lower == candidate_lower:
                    return True
                    
                # 2. Exact word boundary match (e.g., "monaco" matches "Monaco, France" but not "Mongolia")
                import re
                word_pattern = r'\b' + re.escape(query_lower) + r'\b'
                if re.search(word_pattern, candidate_lower):
                    return True
                    
                # 3. Starts with match for autocomplete (e.g., "monaco" matches "Monaco-Ville")
                if candidate_lower.startswith(query_lower):
                    return True
                    
                return False
            
            # Filter places for relevance
            if places and len(query) >= 4:  # Only apply strict filtering for longer queries
                original_count = len(places)
                relevant_places = []
                
                for place in places:
                    name = getattr(place, 'name', '')
                    display_name = getattr(place, 'display_name', '')
                    
                    # Check if any name field is relevant
                    if (is_relevant_autocomplete_match(name, query) or 
                        is_relevant_autocomplete_match(display_name, query)):
                        relevant_places.append(place)
                
                # Only use filtered results if we found relevant matches
                if relevant_places:
                    places = relevant_places
                    logger.debug(f"Filtered autocomplete results from {original_count} to {len(places)} relevant matches for '{query}'")
                else:
                    logger.warning(f"No relevant matches found for '{query}', keeping all {original_count} results")
            
            for place in places:
                # Enhanced suggestion formatting with country context
                display_text = place.display_name
                
                # Add country context for global disambiguation
                if hasattr(place, 'country_code') and place.country_code:
                    # Always show country context for global platform clarity
                    if hasattr(place, 'country_name') and place.country_name:
                        display_text = f"{place.display_name}, {place.country_name}"
                    else:
                        display_text = f"{place.display_name}, {place.country_code.upper()}"
                
                # Include administrative hierarchy in suggestion text for disambiguation
                admin_hierarchy = place.get_admin_hierarchy() if hasattr(place, 'get_admin_hierarchy') else {}
                if admin_hierarchy:
                    admin_parts = []
                    for level in ['level_1', 'level_2', 'level_3']:
                        if level in admin_hierarchy and admin_hierarchy[level]:
                            admin_parts.append(admin_hierarchy[level])
                    if admin_parts:
                        display_text = f"{place.display_name}, {', '.join(admin_parts[:2])}"
                
                suggestions.append({
                    'text': display_text,
                    'display_name': display_text,
                    'type': 'location',
                    'place_type': place.place_type,
                    # Coordinates in GeoJSON format [longitude, latitude] as per RFC 7946
                    'coordinates': [place.lon, place.lat] if (hasattr(place, 'lat') and hasattr(place, 'lon') and 
                                                              place.lat is not None and place.lon is not None and
                                                              isinstance(place.lat, (int, float)) and isinstance(place.lon, (int, float))) else None,
                    # Normalize lat/lon to None if not numeric when building suggestions
                    'lat': place.lat if (hasattr(place, 'lat') and isinstance(place.lat, (int, float))) else None,
                    'lon': place.lon if (hasattr(place, 'lon') and isinstance(place.lon, (int, float))) else None,
                    'country_code': getattr(place, 'country_code', None),
                    'country_name': getattr(place, 'country_name', None),
                    'admin_hierarchy': admin_hierarchy,
                    'confidence_score': getattr(place, 'confidence_score', None),
                    'search_tier': getattr(place, 'search_tier', None),
                    'provider': 'local_gazetteer',
                    # New Global Gazetteer fields - added for enhanced location context
                    # These fields maintain API backward compatibility by being optional
                    'feature_class': getattr(place, 'feature_class', None),
                    'feature_code': getattr(place, 'feature_code', None),
                    'population': getattr(place, 'population', None),
                    'elevation': getattr(place, 'elevation', None),
                    'timezone': getattr(place, 'timezone', None),
                    'importance': getattr(place, 'importance', None),
                })
                
        except Exception as e:
            logger.error(f"GlobalGazetteer tiered search error: {e}")
        
        # Enhanced geocoding fallback logic with progressive fallback
        use_geocoding_fallback = False
        
        # Check for use_cache parameter (explicit cache usage)
        use_cache = qp.get('use_cache', '').lower() in ('true', '1', 'yes')
        
        # Reduce minimum query length for international locations (non-ASCII characters)
        has_non_ascii = any(ord(c) > 127 for c in query)
        min_query_length = 2 if has_non_ascii else 3
        meets_min_length = len(query.strip()) >= min_query_length
        
        # Detect international query patterns using configuration-driven approach
        DEFAULT_GEOCODING_INTERNATIONAL_HINTS = [
            ', japan', ', france', ', germany', ', italy', ', spain', ', china', ', india', ', brazil',
            ', tokyo', ', paris', ', berlin', ', rome', ', madrid', ', beijing', ', moscow', ', london',
            ', new york', ', los angeles', ', sydney', ', toronto', ', mumbai', ', delhi', ', sao paulo'
        ]
        international_patterns = getattr(settings, 'GEOCODING_INTERNATIONAL_HINTS', DEFAULT_GEOCODING_INTERNATIONAL_HINTS)
        
        # Enhanced pattern matching with fallback logic based on country_code, bbox, delimiters, and non-ASCII
        has_international_pattern = (
            any(pattern in query.lower() for pattern in international_patterns) or
            country_code is not None or
            bbox_list is not None or
            ',' in query or
            has_non_ascii
        )
        
        # Check if this is NOT a rapid autocomplete request
        request_obj = getattr(self, 'request', None)
        
        # Use DRF request.headers which is case-insensitive
        is_autocomplete_request = False
        if request_obj and hasattr(request_obj, 'headers'):
            x_requested_with = request_obj.headers.get('x-requested-with', '').lower()
            is_autocomplete_request = x_requested_with == 'autocomplete'
        
        # Tighten geocoding fallback conditions for 2-character queries with additional restrictions
        # Require minimum length >= 3 unless specific conditions are met for 2-character queries
        has_delimiter = ',' in query or ' ' in query.strip()
        query_length = len(query.strip())
        
        # Enhanced conditions for 2-character queries - require stronger signals to prevent API abuse
        if query_length == 2:
            # Get configurable known short patterns from settings
            SHORT_GEO_ABBREVIATIONS = ['uk', 'us', 'eu', 'ny', 'ca', 'tx', 'fl']  # Common geographic abbreviations
            known_short_patterns = getattr(settings, 'GEOCODING_SHORT_PATTERNS', SHORT_GEO_ABBREVIATIONS)
            
            # Check if query matches known patterns or contains non-ASCII
            is_likely_abbreviation = query.isupper() and query.isalpha()
            matches_known_pattern = query.lower() in known_short_patterns
            
            # For 2-character queries, require BOTH:
            # 1. Geographic context (country_code OR bbox parameter)
            # 2. Strong pattern signal (non-ASCII OR known pattern)
            has_geographic_context = (country_code is not None or bbox_list is not None)
            has_pattern_signal = (has_non_ascii or matches_known_pattern)
            
            meets_2char_requirement = has_geographic_context and has_pattern_signal
        else:
            meets_2char_requirement = True  # Not a 2-character query, no special restriction
        
        meets_length_requirement = (
            query_length >= 3 or  # Standard minimum length
            (query_length == 2 and meets_2char_requirement) or  # 2-char with enhanced conditions
            has_delimiter  # Query contains delimiter (relaxes length requirement)
        )
        
        fallback_conditions = [
            meets_length_requirement,  # Enhanced length requirement with 2-char restrictions
            country_code is not None or ',' in query or (has_non_ascii and meets_min_length)  # Original conditions
        ]
        
        if any(fallback_conditions):
            use_geocoding_fallback = True
        
        # Progressive fallback: local gazetteer → country-specific geocoding → global geocoding
        if len(suggestions) < limit and use_geocoding_fallback:
            # Check negative cache to avoid repeated external calls for same short query
            try:
                from .geocoding import get_geocoding_service
                geocoding_service_instance = get_geocoding_service()
                
                # Skip if query is in negative cache - defensive checks
                if hasattr(geocoding_service_instance, 'in_negative_cache'):
                    try:
                        if geocoding_service_instance.in_negative_cache(query, country_code, bbox=bbox_list):
                            logger.debug(f"Skipping autocomplete geocoding for '{query}' - found in negative cache")
                            use_geocoding_fallback = False
                    except Exception as cache_error:
                        logger.warning(f"Error calling in_negative_cache for '{query}': {cache_error}")
                        # Safe fallback - proceed with geocoding
                        use_geocoding_fallback = True
                else:
                    logger.debug("Geocoding service does not support negative cache, proceeding with fallback")
                    use_geocoding_fallback = True
            except Exception as e:
                logger.debug(f"Error checking negative cache in autocomplete: {e}")
                use_geocoding_fallback = True
                
            if use_geocoding_fallback:
                geocoding_service = get_geocoding_service()
                min_confidence = getattr(settings, 'GEOCODING_MIN_CONFIDENCE_AUTOCOMPLETE', 0.5)
                autocomplete_timeout = getattr(settings, 'GEOCODING_TIMEOUT_AUTOCOMPLETE', 5)
                
                # Use per-call timeout parameter instead of global overrides
                try:
                    # First try country-specific geocoding if country_code is provided
                    if country_code:
                        result = geocoding_service.geocode(
                            query, 
                            country_code=country_code, 
                            min_confidence=min_confidence,
                            timeout=autocomplete_timeout,
                            bbox=bbox_list
                        )
                        bbox_msg = f" with bbox {bbox_list}" if bbox_list else ""
                        logger.debug(f"Country-specific geocoding for {country_code}{bbox_msg}: {'success' if result else 'no results'}")
                    else:
                        # Try global geocoding without country restriction
                        result = geocoding_service.geocode(
                            query, 
                            min_confidence=min_confidence,
                            timeout=autocomplete_timeout,
                            bbox=bbox_list
                        )
                        bbox_msg = f" with bbox {bbox_list}" if bbox_list else ""
                        logger.debug(f"Global geocoding{bbox_msg}: {'success' if result else 'no results'}")
                    
                    # Add result if found and not duplicate
                    if result:
                        # Create suggestion object for duplicate detection
                        new_suggestion = {
                            'text': result.display_name,
                            'lat': result.lat,
                            'lon': result.lon,
                            'place_type': result.place_type,
                            'country_code': result.country_code,
                            'admin_hierarchy': result.admin_hierarchy,
                        }
                        
                        # Use enhanced duplicate detection
                        is_duplicate = is_duplicate_suggestion(new_suggestion, suggestions)
                        
                        if not is_duplicate:
                            # Enhanced suggestion formatting with country context for global platform
                            display_text = result.display_name
                            if result.country_code:
                                # Always show country context for global disambiguation
                                if result.country_name:
                                    display_text = f"{result.display_name}, {result.country_name}"
                                else:
                                    display_text = f"{result.display_name}, {result.country_code}"
                            
                            suggestions.append({
                                'text': display_text,
                                'display_name': display_text,
                                'type': 'location',
                                'place_type': result.place_type,
                                'coordinates': [result.lon, result.lat],
                                # Normalize lat/lon to None if not numeric when building suggestions from geocoding results
                                'lat': result.lat if isinstance(result.lat, (int, float)) else None,
                                'lon': result.lon if isinstance(result.lon, (int, float)) else None,
                                'country_code': result.country_code,
                                'country_name': result.country_name,
                                'admin_hierarchy': result.admin_hierarchy,
                                'confidence_score': normalize_confidence_score(result.confidence_score, result.provider),
                                'provider': result.provider,
                            })
                            logger.debug(f"Added geocoding result: {display_text}")
                            
                except Exception as e:
                    # Enhanced error handling for global geocoding failures
                    error_type = type(e).__name__
                    error_msg = str(e)
                    
                    # Categorise different types of geocoding errors
                    if 'network' in error_msg.lower() or 'connection' in error_msg.lower():
                        logger.warning(f"Network error in autocomplete geocoding for '{query}': {e}")
                    elif 'timeout' in error_msg.lower():
                        logger.warning(f"Timeout error in autocomplete geocoding for '{query}': {e}")
                    elif 'rate' in error_msg.lower() and 'limit' in error_msg.lower():
                        logger.warning(f"Rate limit error in autocomplete geocoding for '{query}': {e}")
                    elif 'not found' in error_msg.lower():
                        logger.debug(f"No results found in autocomplete geocoding for '{query}': {e}")
                    else:
                        logger.error(f"GlobalGeocodingService error in autocomplete for '{query}': {error_type} - {e}")
                    
                    # Add error info to response for frontend handling
                    suggestions.append({
                        'text': f"Error searching for '{query}'",
                        'type': 'error',
                        'error_type': error_type,
                        'error_message': 'Location search temporarily unavailable' if 'network' in error_msg.lower() 
                                       else 'Search timed out, please try again' if 'timeout' in error_msg.lower()
                                       else 'Too many requests, please wait' if 'rate' in error_msg.lower()
                                       else 'Location not found',
                        'is_retryable': 'network' in error_msg.lower() or 'timeout' in error_msg.lower()
                    })
        elif len(suggestions) < limit and not use_geocoding_fallback:
            # Log when geocoding fallback is skipped due to rate limiting
            logger.debug(f"Skipping geocoding fallback for autocomplete query '{query}' (length: {len(query)}, international: {has_international_pattern})")
        
        # Enhanced result deduplication using comprehensive duplicate detection
        if len(suggestions) > 1:
            unique_suggestions = []
            for suggestion in suggestions:
                # Use enhanced duplicate detection instead of simple text matching
                if not is_duplicate_suggestion(suggestion, unique_suggestions):
                    unique_suggestions.append(suggestion)
            
            # Sort by confidence score (descending) and data source quality
            unique_suggestions.sort(key=lambda s: (
                float(s.get('confidence_score') or 0),
                1 if s.get('country_code') else 0,  # Prioritize results with country info
                len(s.get('admin_hierarchy', {}))   # Prioritize results with more admin detail
            ), reverse=True)
            
            return unique_suggestions[:limit]
        else:
            return suggestions[:limit]
    
    @staticmethod
    def _is_duplicate_suggestion(new_suggestion, existing_suggestions, coordinate_tolerance=0.001, text_similarity_threshold=0.8):
        """
        Enhanced duplicate detection for autocomplete suggestions
        
        Args:
            new_suggestion: New suggestion to check
            existing_suggestions: List of existing suggestions
            coordinate_tolerance: Maximum difference in coordinates to consider duplicate (degrees)
            text_similarity_threshold: Minimum similarity ratio for text comparison (0-1)
            
        Returns:
            True if duplicate is found, False otherwise
        """
        new_lat = new_suggestion.get('lat')
        new_lon = new_suggestion.get('lon')
        new_text = new_suggestion.get('text', '').lower().strip()
        new_place_type = new_suggestion.get('place_type', '')
        new_country = new_suggestion.get('country_code', '')
        
        for existing in existing_suggestions:
            existing_lat = existing.get('lat')
            existing_lon = existing.get('lon')
            existing_text = existing.get('text', '').lower().strip()
            existing_place_type = existing.get('place_type', '')
            existing_country = existing.get('country_code', '')
            
            # 1. Exact coordinate match (within tolerance)
            # Guard arithmetic with isinstance checks to ensure both lat/lon pairs are floats
            if (new_lat is not None and new_lon is not None and 
                existing_lat is not None and existing_lon is not None and
                isinstance(new_lat, (int, float)) and isinstance(new_lon, (int, float)) and
                isinstance(existing_lat, (int, float)) and isinstance(existing_lon, (int, float))):
                coord_distance = abs(new_lat - existing_lat) + abs(new_lon - existing_lon)
                if coord_distance < coordinate_tolerance:
                    logger.debug(f"Coordinate duplicate found: {new_text} vs {existing_text}")
                    return True
            
            # 2. Exact text match
            if new_text and existing_text and new_text == existing_text:
                logger.debug(f"Exact text duplicate found: {new_text}")
                return True
            
            # 3. Fuzzy text similarity for same country and place type
            if (new_text and existing_text and 
                new_country == existing_country and 
                new_place_type == existing_place_type):
                
                # Simple similarity calculation (Jaccard similarity for word sets)
                new_words = set(new_text.replace(',', ' ').split())
                existing_words = set(existing_text.replace(',', ' ').split())
                
                if new_words and existing_words:
                    intersection = len(new_words.intersection(existing_words))
                    union = len(new_words.union(existing_words))
                    similarity = intersection / union if union > 0 else 0
                    
                    if similarity >= text_similarity_threshold:
                        logger.debug(f"Text similarity duplicate found ({similarity:.2f}): {new_text} vs {existing_text}")
                        return True
            
            # 4. Hierarchical location matching - check if one location contains the other
            if new_text and existing_text and new_country == existing_country:
                # Check if one is a subset of the other (e.g., "London" vs "London, England")
                if (new_text in existing_text or existing_text in new_text) and len(new_text) > 3:
                    # Additional check: they should be geographically close if coordinates available
                    if (new_lat is not None and existing_lat is not None and new_lon is not None and existing_lon is not None and
                        isinstance(new_lat, (int, float)) and isinstance(existing_lat, (int, float)) and
                        isinstance(new_lon, (int, float)) and isinstance(existing_lon, (int, float)) and
                        abs(new_lat - existing_lat) < 0.1 and abs(new_lon - existing_lon) < 0.1):
                        logger.debug(f"Hierarchical location duplicate found: {new_text} vs {existing_text}")
                        return True
            
            # 5. Same admin hierarchy components (for places in same administrative region)
            new_admin = new_suggestion.get('admin_hierarchy', {})
            existing_admin = existing.get('admin_hierarchy', {})
            if new_admin and existing_admin and new_country == existing_country:
                # Check if they share significant administrative components
                shared_levels = 0
                total_levels = 0
                for level in ['level_1', 'level_2', 'level_3']:
                    if level in new_admin or level in existing_admin:
                        total_levels += 1
                        if (level in new_admin and level in existing_admin and 
                            normalize_admin_string(new_admin[level]) == normalize_admin_string(existing_admin[level])):
                            shared_levels += 1
                
                if total_levels > 0 and shared_levels / total_levels >= 0.75:
                    # High admin overlap - check if names are similar
                    new_name_parts = new_text.split(',')[0].strip()
                    existing_name_parts = existing_text.split(',')[0].strip()
                    if new_name_parts == existing_name_parts:
                        logger.debug(f"Admin hierarchy duplicate found: {new_text} vs {existing_text}")
                        return True
        
        return False


class LocationOnlyAutocompleteView(APIView):
    """
    Enhanced autocomplete endpoint specifically for location suggestions with global support
    """
    
    def get(self, request):
        query = request.query_params.get('q', '').strip()
        limit = min(int(request.query_params.get('limit', 10)), 50)
        country_code = request.query_params.get('country_code', '')
        language = request.query_params.get('language', '')
        
        if len(query) < 2:
            return Response({'location_suggestions': []})
        
        # Validate bbox parameter if provided
        bbox_param = request.query_params.get('bbox')
        if bbox_param:
            try:
                validate_bbox(bbox_param)
            except ValueError as e:
                logger.warning(f"Invalid bbox parameter: {e}")
                return Response({
                    'location_suggestions': [],  # Always present
                    'error': {
                        'type': 'INVALID_BBOX',
                        'message': str(e)
                        # Note: retry_after is optional and not needed for validation errors
                    }
                }, status=400)
        
        try:
            # Use the enhanced location suggestions method
            self.request = request
            all_suggestions = self._get_location_suggestions(query, limit)
            
            # Enhanced error bubbling: extract error suggestions for structured error response
            error_suggestions = [
                s for s in all_suggestions 
                if s.get('type') == 'error'
            ]
            
            # Runtime guard: ensure only location items are returned (filter out datasets, errors, etc.)
            location_suggestions = [
                s for s in all_suggestions 
                if s.get('type') == 'location'
            ]
            
            # Ensure response always includes location_suggestions key
            response_data = {
                'location_suggestions': location_suggestions,
                'query': query,
                'country_context': country_code or 'global',
                'total_found': len(location_suggestions),
                'search_metadata': {
                    'has_multiple_countries': len(set(
                        s.get('country_code') for s in location_suggestions 
                        if s.get('country_code')
                    )) > 1,
                    'provider_sources': list(set(
                        s.get('provider', 'unknown') 
                        for s in location_suggestions 
                        if s.get('provider')
                    )),
                    'confidence_range': {
                        'min': min((s.get('confidence_score', 0) for s in location_suggestions), default=0),
                        'max': max((s.get('confidence_score', 0) for s in location_suggestions), default=0)
                    } if location_suggestions else {'min': 0, 'max': 0}
                }
            }
            
            # Always ensure proper error envelope with required keys
            if error_suggestions:
                # Take the most relevant error (first one)
                error_info = error_suggestions[0]
                response_data['error'] = {
                    'type': error_info.get('error_type', 'GEOCODING_ERROR'),
                    'message': error_info.get('error_message', 'Location search failed'),
                    'retry_after': error_info.get('retry_after', None),  # Optional key
                    'provider_errors': [
                        {
                            'error_type': err.get('error_type'),
                            'message': err.get('error_message'),
                            'is_retryable': err.get('is_retryable', True)
                        } for err in error_suggestions
                    ]
                }
                
                # Add explicit rate limit handling for different error types
                if error_info.get('error_type') in ['RateLimitError', 'QuotaExceeded', 'TooManyRequests']:
                    response_data['error']['retry_after'] = error_info.get('retry_after', 60)
                    response_data['error']['rate_limit_source'] = error_info.get('provider', 'unknown')
                    status_code = 429
                elif 'network' in error_info.get('error_message', '').lower():
                    status_code = 503
                else:
                    status_code = 200
                
                return Response(response_data, status=status_code)
            
            # Always return with location_suggestions key
            return Response(response_data)
            
        except Exception as e:
            # Enhanced exception handling with explicit rate limit detection
            error_type = 'LOCATION_SEARCH_ERROR'
            status_code = 500
            
            # Check for rate limit exceptions in the main exception handler
            error_message = str(e).lower()
            if any(term in error_message for term in ['rate limit', 'quota', 'too many requests', '429']):
                error_type = 'RATE_LIMIT_ERROR' 
                status_code = 429
            elif any(term in error_message for term in ['network', 'connection', 'timeout']):
                error_type = 'NETWORK_ERROR'
                status_code = 503
            
            logger.error(f"LocationOnlyAutocompleteView error for query '{query}': {e}")
            
            # Always return proper error envelope with required keys
            error_response = {
                'location_suggestions': [],  # Always present
                'error': {
                    'type': error_type,
                    'message': 'Rate limit exceeded, please try again later' if error_type == 'RATE_LIMIT_ERROR'
                             else 'Network error, please try again later' if error_type == 'NETWORK_ERROR'  
                             else 'Unable to search for location suggestions'
                }
            }
            
            # Add optional retry_after for rate limits
            if error_type == 'RATE_LIMIT_ERROR':
                error_response['error']['retry_after'] = 60
            
            # Add debug info only in debug mode
            if hasattr(settings, 'DEBUG') and settings.DEBUG:
                error_response['error']['internal_error'] = str(e)
            
            return Response(error_response, status=status_code)
    
    def _get_title_suggestions(self, query, limit):
        """Get title-based suggestions - delegates to AutocompleteView to avoid duplication"""
        autocomplete_view = AutocompleteView()
        autocomplete_view.request = getattr(self, 'request', None)
        return autocomplete_view._get_title_suggestions(query, limit)
    
    def _get_thematic_suggestions(self, query, limit):
        """Get thematic suggestions - delegates to AutocompleteView to avoid duplication"""
        autocomplete_view = AutocompleteView()
        autocomplete_view.request = getattr(self, 'request', None)
        return autocomplete_view._get_thematic_suggestions(query, limit)
    

    def _get_location_suggestions(self, query, limit):
        """Get location-based suggestions - delegates to AutocompleteView to avoid duplication"""
        # Create a temporary AutocompleteView instance to use shared method
        autocomplete_view = AutocompleteView()
        autocomplete_view.request = getattr(self, 'request', None)
        return autocomplete_view._get_location_suggestions(query, limit)
>>>>>>> origin/main
