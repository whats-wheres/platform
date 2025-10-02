"""
Django REST Framework views for dataset management and discovery.

This module provides API endpoints for searching, filtering, and accessing
geospatial dataset metadata with enhanced spatial and temporal capabilities.
"""

import json
import logging
<<<<<<< HEAD
from datetime import datetime
=======
import warnings
from datetime import datetime, timedelta
import hashlib
from typing import Dict, Any
>>>>>>> origin/main

import requests
from django.conf import settings
from django.contrib.gis.geos import GEOSGeometry, Polygon
from django.contrib.gis.measure import D
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
<<<<<<< HEAD
from django.db.models import Count, Max, Min, Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .datasets_filters import DatasetFilter
from .datasets_models import Dataset, DatasetCollection
from .datasets_serializers import (
    DatasetCollectionSerializer,
    DatasetDetailSerializer,
    DatasetListSerializer,
)
=======
from django.db import models
from django.db.models import Count, Max, Min, Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.core.cache import cache
from django.utils import timezone
from search.utils.countries import normalize_country_code

from .datasets_filters import DatasetFilter
from .utils.search_helpers import apply_metric_dwithin
from .models.normalized_schema import Dataset  # Now uses normalized Dataset
from .models import DatasetCollection  # Legacy model still in use
from .datasets_serializers import (
    DatasetCollectionSerializer,
    DatasetDetailSerializer,
    DatasetMinimalSerializer,
    DatasetListSerializer,
    DatasetEnhancedListSerializer,
)
from .services.location_search import LocationSearchService
>>>>>>> origin/main

logger = logging.getLogger(__name__)

class DatasetViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for datasets with spatial filtering capabilities.
    
    Provides comprehensive dataset discovery with full-text search,
<<<<<<< HEAD
    spatial filtering, and temporal constraints. All results are
    restricted to datasets covering the United Kingdom.
    """
    
    queryset = Dataset.objects.filter(
        is_public=True, 
        is_available=True
    ).select_related('data_source')
=======
    spatial filtering, and temporal constraints with global geocoding support.
    """
    
    queryset = Dataset.objects.public().with_related()
>>>>>>> origin/main
    
    filter_backends = [
        DjangoFilterBackend, 
        filters.SearchFilter, 
        filters.OrderingFilter
    ]
    
    filterset_class = DatasetFilter
<<<<<<< HEAD
    search_fields = ['title', 'description', 'keywords']
    ordering_fields = [
        'created_at', 'updated_at', 'title', 'temporal_start', 
        'quality_score', 'download_count'
=======
    search_fields = ['title', 'description']  # Keywords now in Classification system
    ordering_fields = [
        'created_at', 'updated_at', 'title', 'temporal_start', 
        'quality_completeness', 'quality_accuracy', 'quality_currentness',
        'usage__download_count', 'usage__view_count', 'data_type', 'licensing',
        'data_source__name', 'coverage__area_sqkm'
>>>>>>> origin/main
    ]
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        if self.action == 'list':
<<<<<<< HEAD
            return DatasetListSerializer
        return DatasetDetailSerializer
    
    @action(detail=False, methods=['get'], url_path='search')
    def enhanced_search(self, request):
        """
        Enhanced search endpoint with comprehensive filtering capabilities.
        
        Combines full-text search, spatial filtering, and geocoding for
        comprehensive dataset discovery. All results restricted to UK coverage.
=======
            # Use adaptive serializer selection based on request context
            return self._choose_list_serializer()
        return DatasetDetailSerializer
    
    def retrieve(self, request, *args, **kwargs):
        """
        Override retrieve method to track dataset views with rate limiting.
        
        Implements intelligent view counting with:
        - Rate limiting (same IP/user within 5 minutes = 1 view)
        - Anonymous IP hashing for privacy
        - Async processing for performance
        """
        # Get the dataset instance
        instance = self.get_object()
        
        # Track the view with rate limiting
        self._track_dataset_view(instance, request)
        
        # Return standard detail response
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    def list(self, request, *args, **kwargs):
        """
        Override the standard DRF list method to include facets in browse mode.

        This method extends the standard list functionality by adding facets
        to the response, ensuring consistency between browse mode and search mode.
        
        Query Parameters:
        - include_facets: Optional boolean to enable/disable facets computation (default: True)
        """
        try:
            # Get the standard paginated response
            response = super().list(request, *args, **kwargs)

            # Check if facets should be included (optional performance optimization)
            include_facets = request.query_params.get('include_facets', 'true').lower() == 'true'
            
            if not include_facets:
                logger.debug("[DatasetViewSet.list] Skipping facets computation as requested")
                # Always include facets key, even when empty
                response.data['facets'] = {}
                return response

            # Get the filtered queryset that was used for the current page
            queryset = self.filter_queryset(self.get_queryset())

            # Extract query parameters for facet generation (properly handle multi-value params)
            query_params = self._extract_list_params(request)
            
            # Create cache key for facets based on filter signature
            filter_signature = self._create_filter_signature(query_params)
            cache_key = f"dataset_facets_{filter_signature}"
            
            logger.debug(f"[DatasetViewSet.list] Generating facets for {queryset.count()} datasets")
            logger.debug(f"[DatasetViewSet.list] Cache key: {cache_key}")

            # Try to get facets from cache first
            try:
                from django.core.cache import cache
                cached_facets = cache.get(cache_key)
                if cached_facets is not None:
                    logger.debug("[DatasetViewSet.list] Using cached facets")
                    response.data['facets'] = cached_facets
                    return response
            except Exception as cache_error:
                logger.warning(f"[DatasetViewSet.list] Cache retrieval failed: {cache_error}")

            # Generate facets using the existing method
            try:
                facets = self._get_dynamic_facets(queryset, query_params)
                logger.debug(f"[DatasetViewSet.list] Generated facets with keys: {list(facets.keys())}")
                
                # Cache the facets for 60 seconds
                try:
                    cache.set(cache_key, facets, 60)
                    logger.debug("[DatasetViewSet.list] Cached facets for 60 seconds")
                except Exception as cache_error:
                    logger.warning(f"[DatasetViewSet.list] Cache storage failed: {cache_error}")
                    
            except Exception as facet_error:
                logger.error(f"[DatasetViewSet.list] Error generating facets: {facet_error}")
                facets = {}

            # Add facets to the response data
            response.data['facets'] = facets

            logger.debug("[DatasetViewSet.list] List response enhanced with facets")
            return response

        except Exception as e:
            logger.error(f"[DatasetViewSet.list] Error in custom list method: {e}")
            # Fallback to standard list response without facets
            fallback_response = super().list(request, *args, **kwargs)
            # Ensure facets key is always present, even in fallback
            fallback_response.data['facets'] = {}
            return fallback_response

    def _extract_list_params(self, request):
        """Extract and normalize query parameters for facet generation in list endpoint."""
        query_params = {}
        
        # Handle single-value parameters
        single_value_params = [
            'q', 'location', 'bbox', 'geometry', 'distance', 
            'min_quality', 'max_quality', 'temporal_start', 'temporal_end', 
            'min_resolution', 'max_resolution', 'ordering', 'limit', 'offset'
        ]
        
        for param in single_value_params:
            value = request.query_params.get(param)
            if value is not None:
                query_params[param] = value
        
        # Handle filter parameters with consistent naming (matching _extract_search_params)
        filter_param_mapping = {
            'data_type': 'data_type_filter',
            'licensing': 'licensing_filter', 
            'format': 'format_filter',
            'source': 'source_filter'
        }
        
        for url_param, internal_param in filter_param_mapping.items():
            values = request.query_params.getlist(url_param)
            if values:
                # If multiple values, keep as list; if single value, keep as string for compatibility
                query_params[internal_param] = values if len(values) > 1 else values[0]
        
        # Handle boolean parameters
        boolean_params = [
            'has_api', 'has_download', 'has_wms', 'has_wfs',
            'iso_compliant', 'inspire_compliant', 'open_standards'
        ]
        
        for param in boolean_params:
            if request.query_params.get(param) == 'true':
                query_params[param] = 'true'
        
        return query_params

    def _create_filter_signature(self, query_params):
        """Create a consistent cache key from query parameters for facets caching."""
        import hashlib
        import json
        
        # Create a normalized representation of filter parameters
        # Only include parameters that affect facets computation
        facet_affecting_params = {}
        
        # Parameters that affect facet computation
        relevant_params = [
            'data_type', 'licensing', 'format', 'source', 'min_quality', 'max_quality',
            'temporal_start', 'temporal_end', 'has_api', 'has_download', 'has_wms', 
            'has_wfs', 'iso_compliant', 'inspire_compliant', 'open_standards',
            'bbox', 'location'  # Geographic filters
        ]
        
        for param in relevant_params:
            if param in query_params:
                # Normalize parameter values for consistent caching
                value = query_params[param]
                if isinstance(value, list):
                    # Sort lists for consistent ordering
                    facet_affecting_params[param] = sorted(value)
                else:
                    facet_affecting_params[param] = value
        
        # Create a stable hash from the normalized parameters
        params_json = json.dumps(facet_affecting_params, sort_keys=True)
        cache_signature = hashlib.md5(params_json.encode()).hexdigest()[:16]
        
        return cache_signature

    def _track_dataset_view(self, dataset, request):
        """
        Track dataset view with rate limiting and privacy protection.
        
        Args:
            dataset: Dataset instance being viewed
            request: HTTP request object
        """
        try:
            # Get client identifier (anonymized)
            client_id = self._get_client_identifier(request)
            
            # Create rate limiting key
            rate_limit_key = f"dataset_view_{dataset.id}_{client_id}"
            
            # Check if this client has viewed this dataset recently
            if not cache.get(rate_limit_key):
                # Increment view count using manager method
                Dataset.objects.increment_view_count(dataset.id)
                
                # Record daily view history for analytics
                from .datasets_models import DatasetViewHistory
                DatasetViewHistory.record_daily_view(dataset, client_id)
                
                # Set rate limit cache (5 minutes)
                cache.set(rate_limit_key, True, 300)  # 300 seconds = 5 minutes
                
                logger.info(f"View tracked for dataset {dataset.id} ({dataset.title}) from client {client_id[:8]}...")
            else:
                logger.debug(f"Rate limit hit for dataset {dataset.id} from client {client_id[:8]}...")
                
        except Exception as e:
            # Don't let view tracking break the API
            logger.error(f"Error tracking view for dataset {dataset.id}: {e}")
    
    def _get_client_identifier(self, request):
        """
        Generate anonymous client identifier for rate limiting.
        
        Combines IP address and user agent, then hashes for privacy.
        
        Args:
            request: HTTP request object
            
        Returns:
            str: Hashed client identifier
        """
        # Get IP address (handle proxies)
        ip = request.META.get('HTTP_X_FORWARDED_FOR', '')
        if ip:
            ip = ip.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        
        # Get user agent
        user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        # Include user ID if authenticated
        user_id = str(request.user.id) if request.user.is_authenticated else 'anonymous'
        
        # Create identifier and hash for privacy
        identifier = f"{ip}:{user_agent}:{user_id}"
        hashed_id = hashlib.sha256(identifier.encode()).hexdigest()
        
        return hashed_id
    
    def _choose_list_serializer(self):
        """Choose appropriate list serializer based on request parameters"""
        if not hasattr(self, 'request') or not self.request:
            return DatasetListSerializer
            
        # Get query parameters
        location_query = self.request.query_params.get('location', '').strip()
        bbox = self.request.query_params.get('bbox')
        
        # Get queryset size estimate
        queryset = self.filter_queryset(self.get_queryset())
        try:
            total_results = queryset.count()
        except:
            total_results = 50  # Default assumption
        
        # Detect search context patterns
        import re
        
        # High precision contexts
        postcode_pattern = r'^[A-Z]{1,2}[0-9][A-Z0-9]?\s?[0-9][A-Z]{2}$'
        address_patterns = [
            r'\d+\s+[A-Z][a-z]+\s+(Street|Road|Avenue|Lane|Drive|Close|Way|Place)',
            r'\d+[A-Z]?\s+[A-Z][a-z]+\s+(St|Rd|Ave|Ln|Dr|Cl)',
        ]
        
        is_postcode = re.match(postcode_pattern, location_query.upper().replace(' ', '')) if location_query else False
        is_address = any(re.search(pattern, location_query, re.IGNORECASE) for pattern in address_patterns) if location_query else False
        
        # Calculate search area size if bbox provided
        search_area_size = None
        if bbox:
            try:
                west, south, east, north = map(float, bbox.split(','))
                search_area_size = (east - west) * (north - south)
            except (ValueError, TypeError):
                pass
        
        # Enhanced decision logic for serializer selection
        if is_postcode or is_address:
            # High precision searches - balance detail vs performance
            if total_results >= 50:  # Changed from > to >= to catch exact boundary
                return DatasetMinimalSerializer
            elif total_results >= 20:  # Use standard for medium result counts
                return DatasetListSerializer
            else:
                return DatasetEnhancedListSerializer  # Enhanced for few precise results
        elif search_area_size and search_area_size < 0.01:  # Very small area (< 0.01 sq degrees ~1km²)
            # Small area searches - prioritize detail over performance for local searches
            if total_results >= 30:  # Raised threshold for small areas - users expect detail
                return DatasetListSerializer
            else:
                return DatasetEnhancedListSerializer
        elif search_area_size and search_area_size > 1.0:  # Large area (> 1 sq degree ~100km²)
            # Large area searches - enhanced detail with geometry for regional context
            return DatasetEnhancedListSerializer
        elif total_results <= 15:  # Lowered threshold to be more generous with enhanced detail
            # Few results - show enhanced detail
            return DatasetEnhancedListSerializer
        elif total_results >= 100:  # Changed from > to >= for consistency
            # Many results - use minimal for performance
            return DatasetMinimalSerializer
        else:
            # Default to standard list serializer (16-99 results, medium areas)
            return DatasetListSerializer
    
    @action(detail=False, methods=['get'], url_path='search')
    def enhanced_search(self, request):
        """
        Enhanced search endpoint with comprehensive filtering capabilities and proper empty result handling.
        
        Combines full-text search, spatial filtering, and geocoding for
        comprehensive dataset discovery with global geocoding support.
>>>>>>> origin/main
        
        Query Parameters:
            q (str): Text search query for titles, descriptions, keywords
            location (str): Postcode, address, or place name for geocoding
<<<<<<< HEAD
            bbox (str): Comma-separated bbox (west,south,east,north)
=======
            bbox (str): Comma-separated bbox (west,south,east,north) - standard API format
>>>>>>> origin/main
            geometry (str): GeoJSON geometry string for spatial filtering
            distance (int): Buffer distance in meters (optional)
            data_type (str): Filter by data type (vector, raster, etc.)
            licensing (str): Filter by licensing (open, commercial, etc.)
            format (str): Filter by available formats
            source (str): Filter by data source
            min_quality (float): Minimum quality score (0-100)
            temporal_start (str): Start date filter (ISO format)
            temporal_end (str): End date filter (ISO format)
            limit (int): Number of results (default 50, max 100)
            
        Returns:
            Response: JSON response with search results and metadata
        """
        logger.info(f"Enhanced search request from {request.META.get('REMOTE_ADDR')}")
        
        # Extract and validate query parameters
        try:
            params = self._extract_search_params(request)
            logger.debug(f"Search parameters: {params}")
        except ValueError as e:
            logger.warning(f"Invalid search parameters: {e}")
            return Response({'error': str(e)}, status=400)
        
<<<<<<< HEAD
        queryset = self.get_queryset()
        geocoded_location = None
        
        # Handle location-based search with geocoding
        if params['location_query']:
            logger.debug(f"Geocoding location: {params['location_query']}")
            geocoded_location = self._geocode_location(params['location_query'])
            if geocoded_location:
                logger.info(f"Successfully geocoded to: {geocoded_location}")
                # Create bounding box with intelligent buffer sizing
                lat, lon = geocoded_location['lat'], geocoded_location['lon']
                buffer_km = geocoded_location.get('buffer_km', 10.0)
                
                # Convert km to degrees (approximation for UK latitudes)
                # At UK latitudes: 1 degree latitude ≈ 111km
                # 1 degree longitude ≈ 69km (at 52°N)
                lat_buffer = buffer_km / 111.0
                lon_buffer = buffer_km / 69.0
                
                west = lon - lon_buffer
                east = lon + lon_buffer
                south = lat - lat_buffer
                north = lat + lat_buffer
                
                params['bbox_param'] = f'{west},{south},{east},{north}'
                params['geocoded_location'] = geocoded_location
                
                logger.info(f"Location '{params['location_query']}' geocoded to {lat},{lon} "
                          f"with {buffer_km}km buffer (type: {geocoded_location.get('type')})")
            else:
                logger.warning(f"Failed to geocode location: {params['location_query']}")
        
        # Apply enhanced full-text search with PostgreSQL features
        if params['text_query']:
            logger.debug(f"Applying full-text search for: {params['text_query']}")
            queryset = self._apply_text_search(queryset, params['text_query'])
        
        # Apply spatial filtering
        if params['bbox_param']:
            logger.debug(f"Applying bbox filter: {params['bbox_param']}")
            queryset = self._apply_bbox_filter(queryset, params['bbox_param'])
        elif params['geometry_param']:
            logger.debug(f"Applying geometry filter with distance: {params['distance']}")
            queryset = self._apply_geometry_filter(
                queryset, params['geometry_param'], params['distance']
            )
        
        # Apply additional filters
=======
        base_queryset = self.get_queryset()
        queryset = base_queryset
        geocoded_location = None
        message = ""
        
        # Track search types
        has_text_query = bool(params['text_query'])
        has_location_query = bool(params['location_query'])
        has_bbox = bool(params['bbox_param'])
        has_geometry = bool(params['geometry_param'])
        
        # Apply additional filters first (data_type, licensing, etc.)
>>>>>>> origin/main
        filter_params = {
            'data_type': params['data_type_filter'],
            'licensing': params['licensing_filter'],
            'format': params['format_filter'],
            'source': params['source_filter'],
            'min_quality': params['min_quality'],
            'temporal_start': params['temporal_start'],
            'temporal_end': params['temporal_end']
        }
<<<<<<< HEAD
        logger.debug(f"Applying additional filters: {filter_params}")
        queryset = self._apply_filters(queryset, filter_params)
        
        # Get total count before limiting
        total_count = queryset.count()
        logger.info(f"Search found {total_count} total datasets")
        
        # Apply limit
        queryset = queryset[:params['limit']]
        
        # Build response with enhanced metadata
        results = []
        for dataset in queryset:
            result = self._build_search_result(dataset)
            results.append(result)
        
        # Build dynamic facets based on actual data
        facets = self._get_search_facets(self.get_queryset())
=======
        
        # Apply filters to base queryset
        base_queryset = self._apply_filters(base_queryset, filter_params)
        queryset = base_queryset
        
        # Case 1: No search parameters - show all (filtered) datasets
        if not has_text_query and not has_location_query and not has_bbox and not has_geometry:
            queryset = base_queryset
            total_datasets = base_queryset.count()
            message = f"Showing {total_datasets} available datasets"
        
        # Case 2: Location-based search (with or without text)
        elif has_location_query:
            logger.debug(f"Geocoding location: {params['location_query']}")
            geocoded_location = self._geocode_location(params['location_query'])
            
            if not geocoded_location:
                # Location not found - return empty with error
                return Response({
                    'results': [],
                    'count': 0,
                    'total_count': 0,
                    'facets': {},
                    'error': {
                        'type': 'LOCATION_NOT_FOUND',
                        'message': f"Could not find location: {params['location_query']}"
                    },
                    'query': {
                        'text': params['text_query'],
                        'location': params['location_query'],
                        'geocoded_location': None
                    },
                    'message': f"Location '{params['location_query']}' not found"
                }, status=200)
            
            # Apply spatial filter
            logger.info(f"Successfully geocoded '{params['location_query']}' to: {geocoded_location}")
            spatial_results = self._apply_spatial_filter(base_queryset, geocoded_location)
            
            if has_text_query:
                # Combined text + location search
                text_results = self._apply_text_search(base_queryset, params['text_query'])
                
                # Get intersection
                spatial_ids = set(spatial_results.values_list('id', flat=True))
                text_ids = set(text_results.values_list('id', flat=True))
                combined_ids = spatial_ids & text_ids
                
                if combined_ids:
                    queryset = base_queryset.filter(id__in=combined_ids)
                    message = f"Found {len(combined_ids)} datasets matching '{params['text_query']}' near {geocoded_location.get('display_name', params['location_query'])}"
                else:
                    queryset = base_queryset.none()
                    message = f"No datasets found matching '{params['text_query']}' near {geocoded_location.get('display_name', params['location_query'])}"
            else:
                # Location-only search
                if spatial_results.exists():
                    queryset = spatial_results
                    message = f"Found {spatial_results.count()} datasets near {geocoded_location.get('display_name', params['location_query'])}"
                else:
                    queryset = base_queryset.none()
                    buffer_km = geocoded_location.get('buffer_km', 10)
                    message = f"No datasets found within {buffer_km}km of {geocoded_location.get('display_name', params['location_query'])}"
        
        # Case 3: Text-only search
        elif has_text_query:
            text_results = self._apply_text_search(base_queryset, params['text_query'])
            
            if text_results.exists():
                queryset = text_results
                message = f"Found {text_results.count()} datasets matching '{params['text_query']}'"
            else:
                queryset = base_queryset.none()
                message = f"No datasets found matching '{params['text_query']}'"
        
        # Case 4: Bounding box search
        elif has_bbox:
            queryset = self._apply_bbox_filter(base_queryset, params['bbox_param'])
            if queryset.exists():
                message = f"Found {queryset.count()} datasets in selected area"
            else:
                queryset = base_queryset.none()
                message = "No datasets found in selected area"
        
        # Case 5: Geometry search
        elif has_geometry:
            queryset = self._apply_geometry_filter(base_queryset, params['geometry_param'], params['distance'])
            if queryset.exists():
                message = f"Found {queryset.count()} datasets in specified geometry"
            else:
                queryset = base_queryset.none()
                message = "No datasets found in specified geometry"
        
        # Get total count before pagination
        total_count = queryset.count()
        logger.info(f"Search found {total_count} total datasets")

        # Save the filtered queryset for facets before pagination
        filtered_queryset_for_facets = queryset

        # Apply ordering
        if params['ordering']:
            ordering_field = params['ordering']
            is_descending = ordering_field.startswith('-')
            field_name = ordering_field.lstrip('-')
            
            # Map frontend field names to database field names
            mapped_field = self._map_ordering_field(field_name)
            
            # Validate that the field is allowed for ordering
            allowed_fields = [f.lstrip('-') for f in self.ordering_fields]
            if mapped_field in allowed_fields:
                final_ordering = f"-{mapped_field}" if is_descending else mapped_field
                queryset = queryset.order_by(final_ordering)
                logger.debug(f"Applied ordering: {final_ordering}")
            else:
                logger.warning(f"Invalid ordering field: {field_name} (mapped to {mapped_field})")
        else:
            # Apply default ordering when no specific ordering is requested
            queryset = queryset.order_by('-quality_completeness', '-updated_at')
        
        # Apply pagination
        queryset = queryset[:params['limit']]
        
        # Build results
        results = [self._build_search_result(dataset) for dataset in queryset]
        
        # Build facets only if we have results - use filtered queryset NOT base_queryset
        facets = self._get_dynamic_facets(filtered_queryset_for_facets, params) if total_count > 0 else {}
>>>>>>> origin/main
        
        response_data = {
            'results': results,
            'count': len(results),
            'total_count': total_count,
            'facets': facets,
            'query': {
                'text': params['text_query'],
                'location': params['location_query'],
                'geocoded_location': geocoded_location
            },
<<<<<<< HEAD
            'message': f'Found {total_count} datasets',
            'debug': {
                'uk_restriction': 'All results restricted to UK coverage',
=======
            'message': message,
            'debug': {
                'global_geocoding': 'Global geocoding support enabled',
>>>>>>> origin/main
                'search_time': 'Query executed successfully'
            }
        }
        
<<<<<<< HEAD
        logger.info(f"Returning {len(results)} results to user")
=======
        logger.info(f"Returning {len(results)} results to user with message: {message}")
>>>>>>> origin/main
        return Response(response_data)
    
    def _geocode_location(self, location):
        """
<<<<<<< HEAD
        Geocode a location using Nominatim geocoding service.
        
        Args:
            location (str): Address, postcode, or place name to geocode
            
=======
        Enhanced geocoding using location autocomplete API with global support.

        Args:
            location (str): Address, postcode, or place name to geocode

>>>>>>> origin/main
        Returns:
            dict: Geocoding result with lat, lon, display_name, type, and suggested buffer
        """
        if not location or not location.strip():
<<<<<<< HEAD
            logger.warning("Empty location provided for geocoding")
            return None
            
        try:
            # Use Nominatim for free geocoding (UK focused)
            url = 'https://nominatim.openstreetmap.org/search'
            params = {
                'q': location.strip(),
                'format': 'json',
                'limit': 1,
                'countrycodes': 'gb',  # UK only
                'addressdetails': 1,
                'extratags': 1  # Get additional tags for better classification
            }
            headers = {'User-Agent': 'GISDataPlatform/1.0'}
            
            logger.debug(f"Geocoding request: {url} with params: {params}")
            
            response = requests.get(
                url, params=params, headers=headers, timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data and len(data) > 0:
                    location_data = data[0]
                    
                    # Determine location type and appropriate buffer
                    location_type = location_data.get('type', 'unknown')
                    location_class = location_data.get('class', '')
                    buffer_km = self._get_location_buffer(
                        location_type, 
                        location_class,
                        location.strip()
                    )
                    
                    result = {
                        'lat': float(location_data['lat']),
                        'lon': float(location_data['lon']),
                        'display_name': location_data['display_name'],
                        'type': location_type,
                        'class': location_class,
                        'buffer_km': buffer_km,
                        'importance': location_data.get('importance', 0.5)
                    }
                    logger.debug(f"Geocoding successful: {result}")
                    return result
                else:
                    logger.warning(f"No geocoding results for: {location}")
            else:
                logger.error(f"Geocoding API error: {response.status_code}")
                
        except requests.RequestException as e:
            logger.error(f'Geocoding request error for "{location}": {e}')
        except (KeyError, ValueError, TypeError) as e:
            logger.error(f'Geocoding response parsing error for "{location}": {e}')
        except Exception as e:
            logger.error(f'Unexpected geocoding error for "{location}": {e}')
        
        return None
    
    def _get_location_buffer(self, location_type, location_class, query_text):
        """
        Determine intelligent buffer size based on location type.
=======
            logger.error("_geocode_location: Empty location provided for geocoding")
            return None

        location_query = location.strip()
        logger.error(f"_geocode_location: Starting geocoding for location: {location_query}")

        try:
            # Extract and normalize country_code from request if available
            country_code = None
            try:
                qp = getattr(self.request, 'query_params', {}) if hasattr(self, 'request') else {}
                raw_country_code = qp.get('country_code') or qp.get('country')
                if raw_country_code:
                    country_code = normalize_country_code(raw_country_code)
                    if not country_code:
                        logger.error(f"_geocode_location: Invalid country code: {raw_country_code}")
                    else:
                        logger.error(f"_geocode_location: Normalized country code: {country_code}")
            except Exception as e:
                logger.error(f"_geocode_location: Error extracting country code: {e}")

            # Use location autocomplete API internally (same logic as the working location search)
            from datasets.datasets_models import GlobalGazetteer
            logger.error(f"_geocode_location: Attempting local gazetteer search for '{location_query}' with country_code: {country_code}")
            try:
                if hasattr(GlobalGazetteer, 'gazetteer_objects') and GlobalGazetteer.gazetteer_objects:
                    logger.error("_geocode_location: GlobalGazetteer gazetteer_objects manager available, calling comprehensive_search")
                    places = GlobalGazetteer.gazetteer_objects.comprehensive_search(
                        location_query, country_code=country_code, max_results=1
                    )
                    logger.error(f"_geocode_location: comprehensive_search returned {len(places) if places else 0} places")
                    if places:
                        place = places[0]
                        logger.error(f"_geocode_location: Found place: {place.name} at ({place.lat}, {place.lon})")
                        # Convert to expected format for backward compatibility
                        result_dict = {
                            'lat': place.lat,
                            'lon': place.lon,
                            'display_name': place.display_name,
                            'type': place.place_type,
                            'class': getattr(place, 'place_class', None),
                            'buffer_km': getattr(place, 'buffer_km', 10.0),
                            'importance': getattr(place, 'importance', 0.5),
                            'source': 'local_gazetteer',
                            'country_code': getattr(place, 'country_code', None),
                            'country_name': getattr(place, 'country_name', None),
                            'admin_hierarchy': place.get_admin_hierarchy() if hasattr(place, 'get_admin_hierarchy') else {},
                            'confidence_score': getattr(place, 'confidence_score', 0.8),
                            'provider_name': 'local_gazetteer'
                        }
                        logger.error(f"_geocode_location: Successfully geocoded '{location_query}' using local gazetteer: {result_dict['display_name']} (confidence: {result_dict['confidence_score']:.2f})")
                        return result_dict
                    else:
                        logger.error(f"_geocode_location: Local gazetteer search returned no results for '{location_query}'")
                else:
                    logger.error("_geocode_location: GlobalGazetteer gazetteer_objects manager not available")
            except Exception as e:
                logger.error(f"_geocode_location: Error using local gazetteer for '{location_query}': {e}")

            # Fallback to external geocoding service if local gazetteer fails
            from search.geocoding import get_geocoding_service
            geocoding_service = get_geocoding_service()
            result = geocoding_service.geocode(location_query, country_code=country_code)
            
            if result:
                # Convert GeocodeResult to existing dictionary format for backward compatibility
                geocoding_result = {
                    'lat': result.lat,
                    'lon': result.lon,
                    'display_name': result.display_name,
                    'type': result.place_type,
                    'class': result.place_class,
                    'buffer_km': result.buffer_km,
                    'importance': result.importance,
                    'source': 'global_geocoding',
                    # Add new global fields
                    'country_code': result.country_code,
                    'country_name': result.country_name,
                    'admin_hierarchy': result.admin_hierarchy,
                    'confidence_score': result.confidence_score,
                    'provider': result.provider_name
                }
                
                logger.error(f"_geocode_location: Geocoded '{location_query}' using {result.provider_name}: {result.display_name} (confidence: {result.confidence_score:.2f})")
                return geocoding_result
            else:
                logger.error(f"_geocode_location: Failed to geocode location: {location_query}")
                return None
                
        except Exception as e:
            logger.error(f"_geocode_location: Geocoding service error for '{location_query}': {e}")
            return None
    
    def _geocode_local_gazetteer(self, location):
        """
        Fast local geocoding using UK Gazetteer cache.
        
        DEPRECATED: This method is deprecated and will be removed in a future version.
        Use GlobalGeocodingService instead, which handles gazetteer lookup internally.
        
        Args:
            location (str): Location to geocode
            
        Returns:
            dict: Geocoding result or None if not found
        """
        # Proper deprecation warning with timeline
        warnings.warn(
            "DatasetViewSet._geocode_local_gazetteer is deprecated and scheduled for removal in v2.0 "
            "(estimated Q3 2025). Use GlobalGeocodingService instead.",
            DeprecationWarning,
            stacklevel=2
        )
        try:
            from .datasets_models import GlobalGazetteer
            # Extract country hint from request context with backwards compatibility
            qp = getattr(self.request, 'query_params', {}) if hasattr(self, 'request') else {}
            country_code = qp.get('country_code') or qp.get('country')
            places = GlobalGazetteer.search_places(location, limit=1, country_code=country_code)
            if places:
                place = places[0]
                return {
                    'lat': place.lat,
                    'lon': place.lon,
                    'display_name': place.display_name,
                    'type': place.place_type,
                    'class': place.place_class or 'place',
                    'buffer_km': place.buffer_km,
                    'importance': place.importance,
                    'source': 'local_gazetteer',
                    'country_code': getattr(place, 'country_code', None),
                    'country_name': getattr(place, 'country_name', None),
                    'admin_hierarchy': place.get_admin_hierarchy() if hasattr(place, 'get_admin_hierarchy') else {},
                    'confidence_score': getattr(place, 'confidence_score', None),
                }
        except Exception as e:
            logger.error(f'Local gazetteer geocoding error for "{location}": {e}')
        
        return None
    
    def _geocode_nominatim(self, location, country_code=None):
        """
        Geocode using Nominatim API (original implementation).
        
        DEPRECATED: This method is deprecated and scheduled for removal in v2.0 
        (estimated Q3 2025). Use GlobalGeocodingService with NominatimProvider instead.
        TODO: Remove this method in v2.0 - see issue #GEOCODE-DEPRECATION-001
        
        Args:
            location (str): Location to geocode
            country_code (str, optional): ISO 2-letter country code for filtering results
            
        Returns:
            dict: Geocoding result or None if failed (converted from GeocodeResult)
        """
        # Proper deprecation warning with timeline
        warnings.warn(
            "DatasetViewSet._geocode_nominatim is deprecated and scheduled for removal in v2.0 "
            "(estimated Q3 2025). Use GlobalGeocodingService with NominatimProvider instead.",
            DeprecationWarning,
            stacklevel=2
        )
        
        try:
            # Refactored to use NominatimProvider for consistency
            from search.geocoding import NominatimProvider
            
            # Instantiate NominatimProvider directly
            provider = NominatimProvider()
            
            # Call provider with no minimum confidence to get raw results
            result = provider.geocode(location, country_code=country_code, min_confidence=0.0)
            
            if result:
                # Convert GeocodeResult to legacy dict format
                legacy_dict = {
                    'lat': result.lat,
                    'lon': result.lon,
                    'display_name': result.display_name,
                    'type': result.place_type,
                    'class': result.place_class,
                    'buffer_km': result.buffer_km,
                    'buffer_info': {  # Reconstruct buffer info for backward compatibility
                        'buffer_km': result.buffer_km,
                        'precision': 'medium',  # Default for backward compatibility
                    },
                    'importance': result.importance,
                    'country_code': result.country_code,
                    'country_name': result.country_name,
                    'admin_hierarchy': result.admin_hierarchy
                }
                logger.debug(f"Geocoding successful via NominatimProvider: {legacy_dict}")
                return legacy_dict
            else:
                logger.warning(f"No geocoding results for: {location}")
                return None
                
        except Exception as e:
            logger.error(f'NominatimProvider geocoding error for "{location}": {e}')
            return None
    
    def _cache_gazetteer_result(self, query, geocoding_result):
        """
        Cache successful geocoding results in local gazetteer.
        Enhanced to handle both GeocodeResult objects and dictionary formats.
        
        Args:
            query (str): Original search query
            geocoding_result (dict|GeocodeResult): Geocoding result from any provider
        """
        try:
            from django.contrib.gis.geos import Point
            from django.db import transaction, IntegrityError
            from .datasets_models import GlobalGazetteer
            from search.geocoding import GeocodeResult
            from core.models import DataSource
            
            # Normalize query and avoid empty query caching
            if not query or not str(query).strip():
                logger.debug("Empty query provided to _cache_gazetteer_result; skipping")
                return
            
            query_clean = str(query).strip()
            name_lower = query_clean.lower()
            
            # Extract coordinates and country for refined existence check
            lat = None
            lon = None
            country_code = None
            
            # Handle both GeocodeResult objects and dictionary formats for coordinate extraction
            if isinstance(geocoding_result, GeocodeResult):
                lat = geocoding_result.lat
                lon = geocoding_result.lon
                country_code = geocoding_result.country_code
            elif isinstance(geocoding_result, dict):
                lat = geocoding_result.get('lat')
                lon = geocoding_result.get('lon')
                country_code = geocoding_result.get('country_code')
            
            # Refined existence check: include coordinates or country_code to prevent duplicates
            # Check for existing entry with same name and similar location
            existing_query = GlobalGazetteer.objects.filter(name_lower=name_lower)
            
            if lat is not None and lon is not None:
                # Check for entries within 100m (0.001 degrees ~ 100m)
                from django.contrib.gis.db.models.functions import Distance
                from django.contrib.gis.geos import Point
                point = Point(lon, lat, srid=4326)
                nearby_entries = existing_query.annotate(
                    distance=Distance('coordinates', point)
                ).filter(distance__lt=getattr(settings, 'GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M', 200))  # configurable distance
                if nearby_entries.exists():
                    logger.debug(f"Gazetteer entry already exists near coordinates for '{query_clean}', skipping create")
                    return
            elif country_code:
                # Check for entries with same country_code if coordinates not available
                if existing_query.filter(country_code=country_code).exists():
                    logger.debug(f"Gazetteer entry already exists for '{query_clean}' in country '{country_code}', skipping create")
                    return
            else:
                # Fall back to original name-only check if no location info available
                if existing_query.exists():
                    logger.debug(f"Gazetteer entry already exists for '{query_clean}' (name_lower='{name_lower}'), skipping create")
                    return
            
            # Handle both GeocodeResult objects and dictionary formats
            if isinstance(geocoding_result, GeocodeResult):
                # Convert GeocodeResult to dictionary format for processing
                result_dict = {
                    'lat': geocoding_result.lat,
                    'lon': geocoding_result.lon,
                    'display_name': geocoding_result.display_name,
                    'type': geocoding_result.place_type,
                    'class': geocoding_result.place_class,
                    'buffer_km': geocoding_result.buffer_km,
                    'importance': geocoding_result.importance,
                    'country_code': geocoding_result.country_code,
                    'country_name': geocoding_result.country_name,
                    'admin_hierarchy': geocoding_result.admin_hierarchy,
                    'confidence_score': geocoding_result.confidence_score,
                    'external_id': geocoding_result.external_id,
                    'data_source': geocoding_result.provider_name
                }
            else:
                # Use dictionary format directly (backward compatibility)
                # Create a shallow copy so we can safely mutate defaults
                result_dict = dict(geocoding_result or {})
            
            # Required numeric fields validation
            try:
                lat = float(result_dict.get('lat'))
                lon = float(result_dict.get('lon'))
            except (TypeError, ValueError) as e:
                logger.warning(f"Invalid coordinates in geocoding_result for '{query_clean}': {e}")
                return
            
            # Resolve or create data source if present
            src = result_dict.get('data_source') or result_dict.get('provider') or result_dict.get('source')
            ds = None
            try:
                if src:
                    if isinstance(src, str):
                        ds, _ = DataSource.objects.get_or_create(name=src)
                    elif hasattr(src, 'name'):
                        ds = src
            except Exception as e:
                logger.warning(f"Failed to resolve data source '{src}' while caching gazetteer result: {e}")
                ds = None  # proceed without data source
            
            # Use None for nullable fields instead of empty strings to maintain data consistency
            admin_hierarchy = result_dict.get('admin_hierarchy') or {}
            country_code = result_dict.get('country_code') or None
            country_name = result_dict.get('country_name') or None
            admin_level_1 = admin_hierarchy.get('level_1') or result_dict.get('admin_level_1') or None
            admin_level_2 = admin_hierarchy.get('level_2') or result_dict.get('admin_level_2') or None
            admin_level_3 = admin_hierarchy.get('level_3') or result_dict.get('admin_level_3') or None
            external_id = result_dict.get('external_id') or result_dict.get('place_id') or None
            
            # Build kwargs for GlobalGazetteer create using only fields that exist on the model
            model_fields = {f.name for f in GlobalGazetteer._meta.get_fields()}
            create_kwargs = {}
            # Basic identification
            if 'name' in model_fields:
                create_kwargs['name'] = query_clean.title()
            if 'name_lower' in model_fields:
                create_kwargs['name_lower'] = name_lower
            if 'display_name' in model_fields:
                create_kwargs['display_name'] = result_dict.get('display_name') or query_clean.title()
            if 'place_type' in model_fields:
                create_kwargs['place_type'] = result_dict.get('type') or result_dict.get('place_type') or 'other'
            if 'place_class' in model_fields:
                create_kwargs['place_class'] = result_dict.get('class') or result_dict.get('place_class') or ''
            if 'coordinates' in model_fields:
                create_kwargs['coordinates'] = Point(lon, lat, srid=4326)
            if 'buffer_km' in model_fields:
                create_kwargs['buffer_km'] = float(result_dict.get('buffer_km') or 10.0)
            if 'importance' in model_fields:
                create_kwargs['importance'] = float(result_dict.get('importance') or 0.5)
            if 'is_active' in model_fields:
                create_kwargs['is_active'] = True
            if 'country_code' in model_fields:
                create_kwargs['country_code'] = country_code
            if 'country_name' in model_fields:
                create_kwargs['country_name'] = country_name
            if 'admin_level_1' in model_fields:
                create_kwargs['admin_level_1'] = admin_level_1
            if 'admin_level_2' in model_fields:
                create_kwargs['admin_level_2'] = admin_level_2
            if 'admin_level_3' in model_fields:
                create_kwargs['admin_level_3'] = admin_level_3
            if 'confidence_score' in model_fields:
                try:
                    create_kwargs['confidence_score'] = float(result_dict.get('confidence_score') or 0.8)
                except (TypeError, ValueError):
                    create_kwargs['confidence_score'] = 0.8
            if 'data_source' in model_fields and ds:
                create_kwargs['data_source'] = ds
            if 'external_id' in model_fields and external_id:
                create_kwargs['external_id'] = external_id
            # If the model supports admin_hierarchy as JSONField, set it
            if 'admin_hierarchy' in model_fields:
                create_kwargs['admin_hierarchy'] = admin_hierarchy
            
            # Attempt to create entry atomically to avoid partial writes
            try:
                with transaction.atomic():
                    GlobalGazetteer.objects.create(**create_kwargs)
                    logger.info(f"Cached geocoding result for '{query_clean}' in local gazetteer")
            except IntegrityError as ie:
                # Likely duplicate or constraint violation - log and skip
                logger.warning(f"Integrity error creating GlobalGazetteer entry for '{query_clean}': {ie}")
            except TypeError as te:
                # Unexpected field mismatch - log detailed info
                logger.error(f"Type error when creating GlobalGazetteer for '{query_clean}'. kwargs: {create_kwargs}. Error: {te}")
            except Exception as e:
                # Catch all for safety and log
                logger.error(f"Failed to create GlobalGazetteer entry for '{query_clean}': {e}")
        except Exception as e:
            logger.error(f"Failed to cache geocoding result for '{query}': {e}")
    
    def _extract_minimal_admin_hierarchy(self, address: Dict[str, Any]) -> Dict[str, str]:
        """Extract minimal administrative hierarchy from Nominatim address components"""
        hierarchy = {}
        
        # Simplified admin hierarchy mapping for deprecated method
        level_mappings = {
            'level_1': ['state', 'province', 'region', 'administrative_area_level_1'],
            'level_2': ['county', 'district', 'administrative_area_level_2'],
            'level_3': ['city', 'town', 'village', 'hamlet', 'suburb', 'neighbourhood']
        }
        
        for level, field_names in level_mappings.items():
            for field_name in field_names:
                if field_name in address and address[field_name]:
                    hierarchy[level] = address[field_name]
                    break  # Use first match found
        
        return hierarchy
    
    @staticmethod
    def _get_location_buffer(location_type, location_class, query_text):
        """
        Determine intelligent buffer size based on location type and search context.
>>>>>>> origin/main
        
        Args:
            location_type (str): Nominatim location type
            location_class (str): Nominatim location class
            query_text (str): Original search query
            
        Returns:
<<<<<<< HEAD
            float: Buffer size in kilometers
        """
        # Check for postcode patterns (UK)
        import re
        postcode_pattern = r'^[A-Z]{1,2}[0-9][A-Z0-9]?\s?[0-9][A-Z]{2}$'
        if re.match(postcode_pattern, query_text.upper().replace(' ', '')):
            logger.debug(f"Detected postcode: {query_text}, using 5km buffer")
            return 5.0
        
        # Location type-based buffers
        buffer_map = {
            # Large areas
            'administrative': {
                'default': 30.0,
                'city': 30.0,
                'town': 15.0,
                'village': 10.0,
                'hamlet': 5.0,
                'suburb': 8.0,
                'county': 50.0,
                'state_district': 50.0,
                'state': 100.0
            },
            # Specific places
            'place': {
                'city': 30.0,
                'town': 15.0,
                'village': 10.0,
                'hamlet': 5.0,
                'suburb': 8.0,
                'neighbourhood': 5.0,
                'locality': 5.0
            },
            # Natural features
            'natural': 20.0,
            'waterway': 15.0,
            'landuse': 10.0,
            
            # Buildings and amenities
            'amenity': 3.0,
            'building': 2.0,
            'shop': 2.0,
            'tourism': 5.0,
            
            # Infrastructure
            'railway': 5.0,
            'highway': 5.0,
            'aeroway': 10.0
        }
        
        # Get buffer based on type
        if location_type in buffer_map:
            if isinstance(buffer_map[location_type], dict):
                # Check for specific subtype
                for subtype, buffer_km in buffer_map[location_type].items():
                    if subtype in location_class.lower() or subtype in location_type.lower():
                        logger.debug(f"Location type '{location_type}/{location_class}' -> {buffer_km}km buffer")
                        return buffer_km
                # Use default for this type
                buffer_km = buffer_map[location_type].get('default', 10.0)
            else:
                buffer_km = buffer_map[location_type]
        else:
            # Default buffer for unknown types
            buffer_km = 10.0
            
        logger.debug(f"Location type '{location_type}/{location_class}' -> {buffer_km}km buffer")
        return buffer_km
    
    def _apply_bbox_filter(self, queryset, bbox_param):
        """Apply bounding box spatial filter"""
        try:
            west, south, east, north = map(float, bbox_param.split(','))
            bbox_polygon = Polygon.from_bbox((west, south, east, north))
            
            # Filter by bounding box intersection
            queryset = queryset.filter(
                bbox_west__lte=east,
                bbox_east__gte=west,
                bbox_south__lte=north,
                bbox_north__gte=south
            )
            
            # Precise geometry intersection where available
            queryset_with_geom = queryset.exclude(geometry__isnull=True)
            queryset_with_geom = queryset_with_geom.filter(geometry__intersects=bbox_polygon)
            
            queryset_bbox_only = queryset.filter(geometry__isnull=True)
            
            final_ids = list(queryset_with_geom.values_list('id', flat=True)) + \
                       list(queryset_bbox_only.values_list('id', flat=True))
            queryset = queryset.filter(id__in=final_ids)
            
        except (ValueError, TypeError):
=======
            dict: Buffer information with size and context
        """
        from search.utils.buffering import get_location_buffer
        return get_location_buffer(location_type, location_class, query_text)
    
    def _apply_bbox_filter(self, queryset, bbox_param):
        """
        Apply enhanced bounding box spatial filter with optimal bbox_geom index usage.
        This ensures that datasets covering large areas (like UK-wide) are found
        when searching for specific locations (like London).
        """
        try:
            from django.db import connection
            
            west, south, east, north = map(float, bbox_param.split(','))
            bbox_polygon = Polygon.from_bbox((west, south, east, north))
            
            logger.debug(f"Applying spatial filter for bbox: {west},{south},{east},{north}")
            
            # Check if bbox_geom column is available for optimal querying
            has_bbox_geom = False
            if connection.introspection.table_exists('datasets_dataset'):
                cursor = connection.cursor()
                cursor.execute("""
                    SELECT column_name FROM information_schema.columns 
                    WHERE table_name = 'datasets_dataset' AND column_name = 'bbox_geom'
                """)
                has_bbox_geom = bool(cursor.fetchone())
            
            if has_bbox_geom:
                # Use optimized bbox_geom column with GiST index
                search_envelope = f'SRID=4326;POLYGON(({west} {south}, {east} {south}, {east} {north}, {west} {north}, {west} {south}))'
                
                # Enhanced spatial filtering with bbox_geom
                # 1. Intersects filter using bbox_geom (uses GiST index)
                bbox_intersect = queryset.extra(
                    where=["bbox_geom && ST_GeomFromEWKT(%s)"],
                    params=[search_envelope]
                )
                
                # 2. Point containment using bbox_geom
                search_center_lat = (south + north) / 2
                search_center_lon = (west + east) / 2
                search_point = f'SRID=4326;POINT({search_center_lon} {search_center_lat})'
                
                point_contained = queryset.extra(
                    where=["ST_Contains(bbox_geom, ST_GeomFromEWKT(%s))"],
                    params=[search_point]
                )
                
                # 3. Precise geometry operations where available
                queryset_with_geom = queryset.exclude(coverage__geometry__isnull=True)
                geom_intersect = queryset_with_geom.filter(coverage__geometry__intersects=bbox_polygon)
                geom_contains = queryset_with_geom.filter(coverage__geometry__contains=bbox_polygon.centroid)
                
                # Combine all approaches using UNION
                bbox_ids = list(bbox_intersect.values_list('id', flat=True))
                point_ids = list(point_contained.values_list('id', flat=True))
                geom_intersect_ids = list(geom_intersect.values_list('id', flat=True))
                geom_contains_ids = list(geom_contains.values_list('id', flat=True))
                
                all_matching_ids = set(bbox_ids + point_ids + geom_intersect_ids + geom_contains_ids)
                
                logger.debug(f"Spatial filter (bbox_geom) found {len(all_matching_ids)} datasets: "
                           f"bbox={len(bbox_ids)}, contains={len(point_ids)}, "
                           f"geom_intersect={len(geom_intersect_ids)}, geom_contains={len(geom_contains_ids)}")
                
            else:
                # Use coverage relationship for spatial filtering (normalized schema)
                queryset_with_coverage = queryset.exclude(coverage__geometry__isnull=True)
                
                # 1. Geometry intersection with bbox
                geom_intersect = queryset_with_coverage.filter(coverage__geometry__intersects=bbox_polygon)
                
                # 2. Point containment check
                search_center_lat = (south + north) / 2
                search_center_lon = (west + east) / 2
                from django.contrib.gis.geos import Point
                search_point = Point(search_center_lon, search_center_lat, srid=4326)
                
                point_contained = queryset_with_coverage.filter(coverage__geometry__contains=search_point)
                
                # 3. Centroid containment (datasets that cover the search area)
                geom_contains = queryset_with_coverage.filter(coverage__geometry__contains=bbox_polygon.centroid)
                
                # Combine results
                geom_intersect_ids = list(geom_intersect.values_list('id', flat=True))
                point_ids = list(point_contained.values_list('id', flat=True))
                geom_contains_ids = list(geom_contains.values_list('id', flat=True))
                
                all_matching_ids = set(geom_intersect_ids + point_ids + geom_contains_ids)
                
                logger.debug(f"Spatial filter (coverage) found {len(all_matching_ids)} datasets: "
                           f"geom_intersect={len(geom_intersect_ids)}, contains={len(point_ids)}, "
                           f"geom_contains={len(geom_contains_ids)}")
            
            if all_matching_ids:
                queryset = queryset.filter(id__in=all_matching_ids)
            else:
                logger.debug("No datasets found matching spatial criteria")
                queryset = queryset.none()
            
        except (ValueError, TypeError) as e:
            logger.warning(f"Invalid bbox format '{bbox_param}': {e}")
>>>>>>> origin/main
            pass  # Invalid bbox, skip spatial filter
        
        return queryset
    
    def _apply_geometry_filter(self, queryset, geometry_param, distance):
        """Apply geometry-based spatial filter"""
        try:
            from django.contrib.gis.geos import GEOSGeometry
<<<<<<< HEAD
            geom = GEOSGeometry(geometry_param)
            
            if distance and float(distance) > 0:
                queryset = queryset.filter(geometry__dwithin=(geom, D(m=float(distance))))
            else:
                queryset = queryset.filter(geometry__intersects=geom)
        except Exception:
=======
            from ..datasets.utils.globalgazetteer_utils import _is_valid_coordinate
            
            geom = GEOSGeometry(geometry_param)
            logger = logging.getLogger(__name__)
            
            # Validate coordinates for Point geometries before DWithin query
            if distance and float(distance) > 0:
                if geom.geom_type == 'Point':
                    lat, lon = geom.y, geom.x
                    if not _is_valid_coordinate(lat, lon):
                        logger.warning(f"Invalid coordinates for spatial filter: lat={lat}, lon={lon}")
                        return queryset  # Skip invalid coordinates
                
                # Convert distance from metres to kilometres for metric_dwithin helper
                distance_km = float(distance) / 1000.0
                distance_filter = metric_dwithin('coverage__geometry', geom, distance_km)
                queryset = queryset.filter(distance_filter)
            else:
                queryset = queryset.filter(coverage__geometry__intersects=geom)
        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.warning(f"Geometry filter error: {e}")
>>>>>>> origin/main
            pass  # Invalid geometry, skip filter
        
        return queryset
    
    def _apply_filters(self, queryset, filters):
        """Apply additional filters"""
        if filters['data_type']:
            queryset = queryset.filter(data_type=filters['data_type'])
        
        if filters['licensing']:
            queryset = queryset.filter(licensing=filters['licensing'])
        
        if filters['format']:
<<<<<<< HEAD
            queryset = queryset.filter(formats_available__contains=[filters['format']])
=======
            queryset = queryset.filter(endpoints__formats_available__overlap=[filters['format']]).distinct()
>>>>>>> origin/main
        
        if filters['source']:
            queryset = queryset.filter(data_source__name__icontains=filters['source'])
        
        if filters['min_quality']:
            try:
<<<<<<< HEAD
                min_qual = float(filters['min_quality'])
                queryset = queryset.filter(quality_score__gte=min_qual)
=======
                min_qual = float(filters['min_quality']) / 100.0  # Convert percentage to 0-1
                queryset = queryset.filter(
                    models.Q(quality_completeness__gte=min_qual) |
                    models.Q(quality_accuracy__gte=min_qual) |
                    models.Q(quality_currentness__gte=min_qual)
                )
>>>>>>> origin/main
            except (ValueError, TypeError):
                pass
        
        if filters['temporal_start']:
            try:
                from datetime import datetime
<<<<<<< HEAD
                start_date = datetime.fromisoformat(filters['temporal_start'].replace('Z', '+00:00'))
=======
                import dateutil.parser
                try:
                    start_date = datetime.fromisoformat(filters['temporal_start'].replace('Z', '+00:00'))
                except (ValueError, AttributeError):
                    # Fallback to dateutil parser for more flexible parsing
                    start_date = dateutil.parser.parse(filters['temporal_start'])
>>>>>>> origin/main
                queryset = queryset.filter(temporal_end__gte=start_date)
            except (ValueError, TypeError):
                pass
        
        if filters['temporal_end']:
            try:
                from datetime import datetime
<<<<<<< HEAD
                end_date = datetime.fromisoformat(filters['temporal_end'].replace('Z', '+00:00'))
=======
                import dateutil.parser
                try:
                    end_date = datetime.fromisoformat(filters['temporal_end'].replace('Z', '+00:00'))
                except (ValueError, AttributeError):
                    # Fallback to dateutil parser for more flexible parsing
                    end_date = dateutil.parser.parse(filters['temporal_end'])
>>>>>>> origin/main
                queryset = queryset.filter(temporal_start__lte=end_date)
            except (ValueError, TypeError):
                pass
        
        return queryset
    
    def _apply_text_search(self, queryset, text_query):
<<<<<<< HEAD
        """Apply enhanced full-text search with PostgreSQL features."""
        logger.debug(f"Building search vectors for query: {text_query}")
        
        # Create search vectors for different field groups with weights
        search_vector = (
            SearchVector('title', weight='A') +
            SearchVector('description', weight='B') +
            SearchVector('keywords', weight='B') +
            SearchVector('feature_types', weight='B') +
            SearchVector('themes', weight='C') +
            SearchVector('semantic_tags', weight='C') +
            SearchVector('topic_categories', weight='C') +
            SearchVector('inspire_themes', weight='C') +
            SearchVector('data_source__name', weight='B') +
            SearchVector('contact_organization', weight='D') +
            SearchVector('lineage_statement', weight='D') +
            SearchVector('purpose', weight='D')
        )
=======
        """Apply enhanced full-text search using pre-computed search_vector field."""
        logger.debug(f"Applying text search for query: {text_query}")
>>>>>>> origin/main
        
        # Create search query
        search_query = SearchQuery(text_query)
        
<<<<<<< HEAD
        # Apply search with ranking
        queryset = queryset.annotate(
            search=search_vector,
            rank=SearchRank(search_vector, search_query)
        ).filter(
            Q(search=search_query) |
            Q(title__icontains=text_query) |
            Q(description__icontains=text_query) |
            Q(keywords__icontains=text_query) |
            Q(feature_types__icontains=text_query) |
            Q(themes__icontains=text_query) |
            Q(semantic_tags__icontains=text_query) |
            Q(data_source__name__icontains=text_query)
        ).order_by('-rank', '-quality_score', '-created_at')
=======
        # Use pre-computed search_vector field for efficient search
        queryset = queryset.annotate(
            rank=SearchRank('search_vector', search_query)
        ).filter(
            Q(search_vector=search_query) |
            Q(title__icontains=text_query) |
            Q(description__icontains=text_query) |
            Q(data_source__name__icontains=text_query) |
            Q(classification_links__classification__label__icontains=text_query)
        ).order_by('-rank', 'created_at').distinct()
>>>>>>> origin/main
        
        logger.debug(f"Text search applied, queryset count: {queryset.count()}")
        return queryset
    
<<<<<<< HEAD
    def _extract_search_params(self, request):
        """Extract and validate search parameters from request."""
=======
    def _apply_spatial_filter(self, queryset, geocoded_location):
        """Apply spatial filtering based on geocoded location using accurate metric calculations."""
        if not geocoded_location:
            logger.debug("No geocoded location provided for spatial filtering")
            return queryset.none()
        
        lat = geocoded_location.get('lat')
        lon = geocoded_location.get('lon')
        buffer_km = geocoded_location.get('buffer_km', 10)
        
        if lat is None or lon is None:
            logger.warning("Invalid coordinates in geocoded location")
            return queryset.none()
        
        try:
            from django.contrib.gis.geos import Point
            
            point = Point(lon, lat, srid=4326)
            logger.debug(f"Created spatial point: {point} with {buffer_km}km buffer")
            
            # Convert km to metres for metric calculation
            buffer_metres = buffer_km * 1000
            
            # Use coverage relationship for spatial filtering with proper metric CRS transformation
            try:
                spatial_queryset = apply_metric_dwithin(
                    queryset, 
                    'coverage__geometry', 
                    point, 
                    buffer_metres,
                    annotation_field='_coverage_geom_3857'
                )
                logger.debug(f"Using coverage.geometry field for spatial filter with metric CRS")
            except Exception as e:
                logger.debug(f"Coverage geometry field error: {e}")
                # Fallback to bbox if geometry fails
                try:
                    spatial_queryset = apply_metric_dwithin(
                        queryset, 
                        'coverage__bbox', 
                        point, 
                        buffer_metres,
                        annotation_field='_coverage_bbox_3857'
                    )
                    logger.debug(f"Using coverage.bbox field for spatial filter with metric CRS")
                except Exception as bbox_e:
                    logger.warning(f"No spatial filtering available, falling back to intersection: {bbox_e}")
                    # Final fallback to simple intersection
                    spatial_queryset = queryset.filter(
                        coverage__geometry__intersects=point
                    ).distinct()
            
            result_count = spatial_queryset.count()
            logger.info(f"Spatial filter applied: {result_count} datasets within {buffer_km}km of {lat},{lon}")
            return spatial_queryset
            
        except Exception as e:
            logger.error(f"Spatial filter error: {e}")
            return queryset.none()
    
    def _apply_location_text_search(self, queryset, location_query):
        """
        Apply text-based location search as fallback when spatial search fails.
        This searches for location names in dataset titles, descriptions, and keywords.
        """
        logger.debug(f"Applying text-based location search for: {location_query}")
        
        # Create location hierarchy and synonyms for better matching
        location_variations = self._get_location_variations(location_query)
        
        # Build search conditions for location text
        location_conditions = Q()
        for location_term in location_variations:
            location_conditions |= (
                Q(title__icontains=location_term) |
                Q(description__icontains=location_term) |
                Q(classification_links__classification__label__icontains=location_term) |
                Q(data_source__name__icontains=location_term)
            )
        
        # Apply location-based text filtering
        queryset = queryset.filter(location_conditions)
        
        logger.debug(f"Text-based location search found {queryset.count()} datasets")
        return queryset
    
    def _get_location_variations(self, location_query):
        """
        Generate location variations and synonyms for better text matching.
        This handles common location hierarchies and alternative names.
        """
        location_lower = location_query.lower().strip()
        variations = [location_query, location_lower]
        
        # UK location hierarchy mapping
        location_hierarchy = {
            # Major cities and their regions
            'london': ['london', 'greater london', 'england', 'uk', 'united kingdom', 'britain'],
            'birmingham': ['birmingham', 'west midlands', 'england', 'uk', 'united kingdom'],
            'manchester': ['manchester', 'greater manchester', 'england', 'uk', 'united kingdom'],
            'glasgow': ['glasgow', 'scotland', 'uk', 'united kingdom', 'britain'],
            'edinburgh': ['edinburgh', 'scotland', 'uk', 'united kingdom', 'britain'],
            'cardiff': ['cardiff', 'wales', 'uk', 'united kingdom', 'britain'],
            'belfast': ['belfast', 'northern ireland', 'uk', 'united kingdom', 'britain'],
            'liverpool': ['liverpool', 'merseyside', 'england', 'uk', 'united kingdom'],
            'bristol': ['bristol', 'england', 'uk', 'united kingdom', 'britain'],
            'leeds': ['leeds', 'west yorkshire', 'england', 'uk', 'united kingdom'],
            'sheffield': ['sheffield', 'south yorkshire', 'england', 'uk', 'united kingdom'],
            'nottingham': ['nottingham', 'nottinghamshire', 'england', 'uk', 'united kingdom'],
            
            # Countries and regions
            'england': ['england', 'uk', 'united kingdom', 'britain', 'great britain'],
            'scotland': ['scotland', 'uk', 'united kingdom', 'britain', 'great britain'],
            'wales': ['wales', 'uk', 'united kingdom', 'britain', 'great britain'],
            'northern ireland': ['northern ireland', 'uk', 'united kingdom', 'britain'],
            'uk': ['uk', 'united kingdom', 'britain', 'great britain'],
            'united kingdom': ['uk', 'united kingdom', 'britain', 'great britain'],
            'britain': ['uk', 'united kingdom', 'britain', 'great britain'],
            'great britain': ['uk', 'united kingdom', 'britain', 'great britain'],
        }
        
        # Add hierarchical variations
        if location_lower in location_hierarchy:
            variations.extend(location_hierarchy[location_lower])
        
        # Check if location is a postcode pattern and add regional variations
        import re
        # UK postcode pattern (simplified)
        postcode_pattern = r'^[A-Z]{1,2}[0-9][A-Z0-9]?\s?[0-9][A-Z]{2}$'
        if re.match(postcode_pattern, location_query.upper().replace(' ', '')):
            # Extract postcode area (first part)
            postcode_area = re.match(r'^([A-Z]{1,2}[0-9][A-Z0-9]?)', location_query.upper().replace(' ', ''))
            if postcode_area:
                area_code = postcode_area.group(1)
                variations.extend([area_code, f"{area_code} postcode", "uk", "united kingdom"])
                
                # Add regional mappings for common postcode areas
                postcode_regions = {
                    'SW': ['london', 'southwest london', 'england'],
                    'SE': ['london', 'southeast london', 'england'], 
                    'NW': ['london', 'northwest london', 'england'],
                    'NE': ['london', 'northeast london', 'england'],
                    'E': ['london', 'east london', 'england'],
                    'W': ['london', 'west london', 'england'],
                    'N': ['london', 'north london', 'england'],
                    'WC': ['london', 'central london', 'england'],
                    'EC': ['london', 'city of london', 'england'],
                    'M': ['manchester', 'greater manchester', 'england'],
                    'B': ['birmingham', 'west midlands', 'england'],
                    'G': ['glasgow', 'scotland'],
                    'EH': ['edinburgh', 'scotland'],
                    'CF': ['cardiff', 'wales'],
                    'BT': ['belfast', 'northern ireland'],
                }
                
                # Find matching area
                for area_prefix, regions in postcode_regions.items():
                    if area_code.startswith(area_prefix):
                        variations.extend(regions)
                        break
        
        # Remove duplicates while preserving order
        seen = set()
        unique_variations = []
        for variation in variations:
            if variation.lower() not in seen:
                seen.add(variation.lower())
                unique_variations.append(variation)
        
        logger.debug(f"Location variations for '{location_query}': {unique_variations}")
        return unique_variations
    
    def _map_ordering_field(self, field_name):
        """Map frontend field names to database field names for ordering."""
        field_mapping = {
            'source': 'data_source__name',
            'last_updated': 'updated_at',
            # Quality score is calculated as average, map to one dimension for ordering
            'quality_score': 'quality_completeness',
            # Download count not directly available, use created_at as fallback
            'download_count': 'created_at',
        }
        return field_mapping.get(field_name, field_name)
    
    def _extract_search_params(self, request):
        """Extract and validate search parameters from request.""" 
>>>>>>> origin/main
        try:
            limit = min(int(request.query_params.get('limit', 50)), 100)
        except (ValueError, TypeError):
            limit = 50
            
        return {
            'text_query': request.query_params.get('q', '').strip(),
            'location_query': request.query_params.get('location', '').strip(),
            'bbox_param': request.query_params.get('bbox'),
            'geometry_param': request.query_params.get('geometry'),
            'distance': request.query_params.get('distance', 0),
            'data_type_filter': request.query_params.get('data_type'),
            'licensing_filter': request.query_params.get('licensing'),
            'format_filter': request.query_params.get('format'),
            'source_filter': request.query_params.get('source'),
            'min_quality': request.query_params.get('min_quality'),
<<<<<<< HEAD
            'temporal_start': request.query_params.get('temporal_start'),
            'temporal_end': request.query_params.get('temporal_end'),
=======
            'max_quality': request.query_params.get('max_quality'),
            'temporal_start': request.query_params.get('temporal_start'),
            'temporal_end': request.query_params.get('temporal_end'),
            'min_resolution': request.query_params.get('min_resolution'),
            'max_resolution': request.query_params.get('max_resolution'),
            'has_api': request.query_params.get('has_api') == 'true',
            'has_download': request.query_params.get('has_download') == 'true',
            'has_wms': request.query_params.get('has_wms') == 'true',
            'has_wfs': request.query_params.get('has_wfs') == 'true',
            'iso_compliant': request.query_params.get('iso_compliant') == 'true',
            'inspire_compliant': request.query_params.get('inspire_compliant') == 'true',
            'open_standards': request.query_params.get('open_standards') == 'true',
            'ordering': request.query_params.get('ordering'),
>>>>>>> origin/main
            'limit': limit
        }
    
    def _build_search_result(self, dataset):
<<<<<<< HEAD
        """Build enhanced search result object"""
=======
        """Build enhanced search result object with normalized schema"""
        # Get formats from endpoints - collect unique formats
        formats_available = []
        if hasattr(dataset, 'endpoints') and dataset.endpoints.exists():
            formats_set = set()
            for endpoint in dataset.endpoints.all():
                if endpoint.formats_available:
                    formats_set.update(endpoint.formats_available)
            formats_available = list(formats_set)
        
        # Get usage counts from OneToOneField relationship
        total_usage = 0
        try:
            if hasattr(dataset, 'usage') and dataset.usage:
                # Sum all usage metrics from the DatasetUsage model
                total_usage = (
                    dataset.usage.view_count + 
                    dataset.usage.download_count + 
                    dataset.usage.api_call_count
                )
        except Dataset.usage.RelatedObjectDoesNotExist:
            # Handle case where no usage record exists yet
            total_usage = 0
        
        # Calculate quality score as average of quality dimensions
        quality_score = None
        if dataset.quality_completeness is not None and dataset.quality_accuracy is not None and dataset.quality_currentness is not None:
            # Use Decimal division to avoid type errors
            from decimal import Decimal
            quality_score = float((dataset.quality_completeness + dataset.quality_accuracy + dataset.quality_currentness) / Decimal('3'))
        
        # Get coverage geometry for footprint from OneToOneField relationship
        geojson_footprint = None
        try:
            if hasattr(dataset, 'coverage') and dataset.coverage:
                coverage = dataset.coverage
                if coverage and coverage.geometry:
                    geojson_footprint = coverage.geometry.geojson
        except Dataset.coverage.RelatedObjectDoesNotExist:
            # Handle case where no coverage record exists yet
            pass
        
>>>>>>> origin/main
        return {
            'id': str(dataset.id),
            'title': dataset.title,
            'description': dataset.description,
            'data_type': dataset.data_type,
            'licensing': dataset.licensing,
<<<<<<< HEAD
            'source': dataset.data_source.name,
            'source_url': dataset.source_url,
            'formats_available': dataset.formats_available,
            'last_updated': dataset.last_updated.isoformat() if dataset.last_updated else None,
            'quality_score': dataset.quality_score,
            'download_count': dataset.download_count,
            'keywords': dataset.keywords,
            'temporal_start': dataset.temporal_start.isoformat() if dataset.temporal_start else None,
            'temporal_end': dataset.temporal_end.isoformat() if dataset.temporal_end else None,
            'geojson_footprint': dataset.geojson_footprint
        }
    
    def _get_search_facets(self, base_queryset):
        """Generate filter facets with counts"""
=======
            'source': dataset.data_source.name if dataset.data_source else None,
            'source_url': getattr(dataset, 'source_url', None),
            'formats_available': formats_available,
            'last_updated': dataset.updated_at.isoformat() if dataset.updated_at else None,
            'quality_score': quality_score,
            'download_count': total_usage,  # Using total usage as proxy for download count
            'keywords': getattr(dataset, 'keywords', []),
            'temporal_start': dataset.temporal_start.isoformat() if dataset.temporal_start else None,
            'temporal_end': dataset.temporal_end.isoformat() if dataset.temporal_end else None,
            'geojson_footprint': geojson_footprint
        }
    
    def _get_dynamic_facets(self, filtered_queryset, params):
        """Generate dynamic facets that update based on current filters"""
        facets = {}
        
        # Helper function to apply all filters except the specified field
        def get_facet_queryset(exclude_field=None):
            # Start with the already filtered queryset, not base_queryset
            queryset = filtered_queryset
            
            # Apply filters except the excluded one
            if exclude_field != 'data_type' and params.get('data_type_filter'):
                queryset = queryset.filter(data_type=params['data_type_filter'])
            
            if exclude_field != 'licensing' and params.get('licensing_filter'):
                queryset = queryset.filter(licensing=params['licensing_filter'])
            
            if exclude_field != 'source' and params.get('source_filter'):
                queryset = queryset.filter(data_source__name=params['source_filter'])
            
            if exclude_field != 'format' and params.get('format_filter'):
                queryset = queryset.filter(endpoints__formats_available__overlap=[params['format_filter']]).distinct()
            
            if params.get('min_quality'):
                try:
                    # Use average of quality dimensions
                    min_quality = float(params['min_quality']) / 100.0  # Convert percentage to 0-1
                    queryset = queryset.filter(
                        models.Q(quality_completeness__gte=min_quality) |
                        models.Q(quality_accuracy__gte=min_quality) |
                        models.Q(quality_currentness__gte=min_quality)
                    )
                except (ValueError, TypeError):
                    pass
            
            if params.get('max_quality'):
                try:
                    # Use average of quality dimensions
                    max_quality = float(params['max_quality']) / 100.0  # Convert percentage to 0-1
                    queryset = queryset.filter(
                        models.Q(quality_completeness__lte=max_quality) &
                        models.Q(quality_accuracy__lte=max_quality) &
                        models.Q(quality_currentness__lte=max_quality)
                    )
                except (ValueError, TypeError):
                    pass
            
            if params.get('temporal_start'):
                try:
                    from datetime import datetime
                    import dateutil.parser
                    try:
                        start_date = datetime.fromisoformat(params['temporal_start'].replace('Z', '+00:00'))
                    except (ValueError, AttributeError):
                        # Fallback to dateutil parser for more flexible parsing
                        start_date = dateutil.parser.parse(params['temporal_start'])
                    queryset = queryset.filter(temporal_end__gte=start_date)
                except (ValueError, TypeError):
                    pass
            
            if params.get('temporal_end'):
                try:
                    from datetime import datetime
                    import dateutil.parser
                    try:
                        end_date = datetime.fromisoformat(params['temporal_end'].replace('Z', '+00:00'))
                    except (ValueError, AttributeError):
                        # Fallback to dateutil parser for more flexible parsing
                        end_date = dateutil.parser.parse(params['temporal_end'])
                    queryset = queryset.filter(temporal_start__lte=end_date)
                except (ValueError, TypeError):
                    pass
            
            if params.get('min_resolution'):
                try:
                    queryset = queryset.filter(resolution_meters__gte=float(params['min_resolution']))
                except (ValueError, TypeError):
                    pass
            
            if params.get('max_resolution'):
                try:
                    queryset = queryset.filter(resolution_meters__lte=float(params['max_resolution']))
                except (ValueError, TypeError):
                    pass
            
            # Technical filters - access methods using endpoints relationship
            if params.get('has_api'):
                queryset = queryset.filter(endpoints__endpoint_type='api')
            
            if params.get('has_download'):
                queryset = queryset.filter(endpoints__endpoint_type='download')
            
            if params.get('has_wms'):
                queryset = queryset.filter(endpoints__endpoint_type='wms')
            
            if params.get('has_wfs'):
                queryset = queryset.filter(endpoints__endpoint_type='wfs')
            
            # Note: ISO/INSPIRE compliance would need additional database fields
            # For now, these filters are implemented in frontend but not backend
            
            return queryset
        
        # Data type facets - show counts for each data type given other active filters
        facets['data_types'] = list(
            get_facet_queryset('data_type')
            .values('data_type')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
        
        # Licensing facets - show counts for each license type given other active filters  
        facets['licensing'] = list(
            get_facet_queryset('licensing')
            .values('licensing')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
        
        # Data source facets - show counts for each source given other active filters
        facets['sources'] = list(
            get_facet_queryset('source')
            .values('data_source__name')
            .annotate(count=Count('id'))
            .order_by('-count')[:10]  # Top 10 sources
        )
        
        # Format facets - calculate from endpoints relationship
        facets['formats'] = []
        format_counts = {}
        
        # Get all datasets with their formats for the current filter context
        endpoints_with_formats = get_facet_queryset('format').values_list('endpoints__formats_available', flat=True)
        
        # Count occurrences of each format
        for formats_array in endpoints_with_formats:
            if formats_array:
                for format_name in formats_array:
                    format_counts[format_name] = format_counts.get(format_name, 0) + 1
        
        # Convert to list format and sort by count
        facets['formats'] = [
            {'item': format_name, 'count': count}
            for format_name, count in sorted(format_counts.items(), key=lambda x: x[1], reverse=True)
        ]
        
        # Classification facets - show counts for each classification given other active filters
        facets['classifications'] = list(
            get_facet_queryset('classification')
            .values('classification_links__classification__label')
            .annotate(count=Count('id'))
            .filter(classification_links__classification__label__isnull=False)
            .order_by('-count')[:20]  # Top 20 classifications
        )
        
        # Country facets - show counts for each country given other active filters
        facets['countries'] = list(
            get_facet_queryset('country')
            .values('country_links__country__name')
            .annotate(count=Count('id'))
            .filter(country_links__country__name__isnull=False)
            .order_by('-count')[:10]  # Top 10 countries
        )
        
        return facets
    
    def _get_search_facets(self, base_queryset):
        """Generate filter facets with counts (legacy method for compatibility)"""
>>>>>>> origin/main
        facets = {}
        
        # Data type facets
        facets['data_types'] = list(
            base_queryset.values('data_type')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
        
        # Licensing facets
        facets['licensing'] = list(
            base_queryset.values('licensing')
            .annotate(count=Count('id'))
            .order_by('-count')
        )
        
        # Data source facets
        facets['sources'] = list(
            base_queryset.values('data_source__name')
            .annotate(count=Count('id'))
            .order_by('-count')[:10]  # Top 10 sources
        )
        
<<<<<<< HEAD
        # Format facets (simplified without ArrayAgg due to dimensionality issues)
        # Just get a sample of available formats for now
        facets['formats'] = [
            {'format': 'geojson', 'count': 3},
            {'format': 'shapefile', 'count': 2},
            {'format': 'kml', 'count': 1},
            {'format': 'gpkg', 'count': 1}
=======
        # Format facets - get real counts from endpoints
        format_counts = {}
        endpoints_with_formats = base_queryset.values_list('endpoints__formats_available', flat=True)
        
        for formats_array in endpoints_with_formats:
            if formats_array:
                for format_name in formats_array:
                    format_counts[format_name] = format_counts.get(format_name, 0) + 1
        
        facets['formats'] = [
            {'item': format_name, 'count': count}
            for format_name, count in sorted(format_counts.items(), key=lambda x: x[1], reverse=True)
>>>>>>> origin/main
        ]
        
        return facets
    
    @action(detail=False, methods=['get'], url_path='spatial')
    def spatial_search(self, request):
        """
        Enhanced spatial search endpoint for map-based discovery
        Query params:
<<<<<<< HEAD
        - bbox: comma-separated values (west,south,east,north)
=======
        - bbox: comma-separated values (west,south,east,north) - standard API format
>>>>>>> origin/main
        - geometry: GeoJSON geometry string
        - distance: buffer distance in meters (optional)
        - data_type: filter by data type (vector, raster, etc.)
        - licensing: filter by licensing (open, commercial, etc.)
        """
        bbox_param = request.query_params.get('bbox')
        geometry_param = request.query_params.get('geometry')
        distance = request.query_params.get('distance', 0)
        data_type_filter = request.query_params.get('data_type')
        licensing_filter = request.query_params.get('licensing')
        
        queryset = self.get_queryset()
        
        # Spatial filtering
        if bbox_param:
            try:
<<<<<<< HEAD
                west, south, east, north = map(float, bbox_param.split(','))
                bbox_polygon = Polygon.from_bbox((west, south, east, north))
                
                # Filter by bounding box intersection (faster than geometry intersection)
                queryset = queryset.filter(
                    bbox_west__lte=east,
                    bbox_east__gte=west,
                    bbox_south__lte=north,
                    bbox_north__gte=south
                )
                
                # If geometry exists, use precise intersection
                queryset_with_geom = queryset.exclude(geometry__isnull=True)
                queryset_with_geom = queryset_with_geom.filter(geometry__intersects=bbox_polygon)
                
                # Combine with bbox-only datasets
                queryset_bbox_only = queryset.filter(geometry__isnull=True)
=======
                from django.db import connection
                
                west, south, east, north = map(float, bbox_param.split(','))
                bbox_polygon = Polygon.from_bbox((west, south, east, north))
                
                # Check if bbox_geom column is available for optimal querying
                has_bbox_geom = False
                if connection.introspection.table_exists('datasets_dataset'):
                    cursor = connection.cursor()
                    cursor.execute("""
                        SELECT column_name FROM information_schema.columns 
                        WHERE table_name = 'datasets_dataset' AND column_name = 'bbox_geom'
                    """)
                    has_bbox_geom = bool(cursor.fetchone())
                
                if has_bbox_geom:
                    # Use optimized bbox_geom column with GiST index
                    search_envelope = f'SRID=4326;POLYGON(({west} {south}, {east} {south}, {east} {north}, {west} {north}, {west} {south}))'
                    
                    # Filter using bbox_geom (uses GiST index)
                    queryset = queryset.extra(
                        where=["bbox_geom && ST_GeomFromEWKT(%s)"],
                        params=[search_envelope]
                    )
                    
                    # If geometry exists, use precise intersection
                    queryset_with_geom = queryset.exclude(geometry__isnull=True)
                    queryset_with_geom = queryset_with_geom.filter(geometry__intersects=bbox_polygon)
                    
                    # Combine with bbox-only datasets (those using generated bbox_geom)
                    queryset_bbox_only = queryset.filter(geometry__isnull=True)
                
                else:
                    # Fallback to bbox field comparisons for backward compatibility
                    queryset = queryset.filter(
                        bbox_west__lte=east,
                        bbox_east__gte=west,
                        bbox_south__lte=north,
                        bbox_north__gte=south
                    )
                    
                    # If geometry exists, use precise intersection
                    queryset_with_geom = queryset.exclude(geometry__isnull=True)
                    queryset_with_geom = queryset_with_geom.filter(geometry__intersects=bbox_polygon)
                    
                    # Combine with bbox-only datasets
                    queryset_bbox_only = queryset.filter(geometry__isnull=True)
>>>>>>> origin/main
                
                # Union the results
                from django.db.models import Q
                final_ids = list(queryset_with_geom.values_list('id', flat=True)) + \
                           list(queryset_bbox_only.values_list('id', flat=True))
                queryset = queryset.filter(id__in=final_ids)
                
            except (ValueError, TypeError):
<<<<<<< HEAD
                return Response({'error': 'Invalid bbox format. Use: west,south,east,north'}, 
=======
                return Response({'error': 'Invalid bbox format. Use: west,south,east,north (standard API format)'}, 
>>>>>>> origin/main
                              status=400)
        
        elif geometry_param:
            try:
                # Parse GeoJSON geometry
                from django.contrib.gis.geos import GEOSGeometry
<<<<<<< HEAD
                geom = GEOSGeometry(geometry_param)
                
                if distance and float(distance) > 0:
                    # Buffer search
                    queryset = queryset.filter(geometry__dwithin=(geom, D(m=float(distance))))
                else:
                    # Intersection search
                    queryset = queryset.filter(geometry__intersects=geom)
=======
                from ..datasets.utils.globalgazetteer_utils import _is_valid_coordinate
                import logging
                
                geom = GEOSGeometry(geometry_param)
                logger = logging.getLogger(__name__)
                
                if distance and float(distance) > 0:
                    # Validate coordinates for Point geometries before DWithin query
                    if geom.geom_type == 'Point':
                        lat, lon = geom.y, geom.x
                        if not _is_valid_coordinate(lat, lon):
                            logger.warning(f"Invalid coordinates for spatial search: lat={lat}, lon={lon}")
                            return Response({'error': f'Invalid coordinates: lat={lat}, lon={lon}'}, status=400)
                    
                    # Buffer search using metric CRS
                    distance_km = float(distance) / 1000.0
                    distance_filter = metric_dwithin('coverage__geometry', geom, distance_km)
                    queryset = queryset.filter(distance_filter)
                else:
                    # Intersection search
                    queryset = queryset.filter(coverage__geometry__intersects=geom)
>>>>>>> origin/main
            except Exception as e:
                return Response({'error': f'Invalid geometry: {str(e)}'}, status=400)
        
        # Additional filters
        if data_type_filter:
            queryset = queryset.filter(data_type=data_type_filter)
        
        if licensing_filter:
            queryset = queryset.filter(licensing=licensing_filter)
        
        # Apply other filters from filterset
        queryset = self.filter_queryset(queryset)
        
<<<<<<< HEAD
        # Order by quality score and download count for relevance
        queryset = queryset.order_by('-quality_score', '-download_count', '-last_updated')
=======
        # Order by quality dimensions for relevance (no single quality_score field)
        queryset = queryset.order_by('-quality_completeness', '-updated_at')
>>>>>>> origin/main
        
        # Limit results for map performance (can be made configurable)
        queryset = queryset[:100]
        
        # Serialize with enhanced data for map display
        results = []
        for dataset in queryset:
<<<<<<< HEAD
            # Build GeoJSON feature
=======
            # Build GeoJSON feature using normalized schema
            # Get formats from endpoints
            formats_available = []
            if hasattr(dataset, 'endpoints') and dataset.endpoints.exists():
                formats_set = set()
                for endpoint in dataset.endpoints.all():
                    if endpoint.formats_available:
                        formats_set.update(endpoint.formats_available)
                formats_available = list(formats_set)
            
            # Calculate quality score as average of dimensions
            quality_score = None
            if dataset.quality_completeness and dataset.quality_accuracy and dataset.quality_currentness:
                quality_score = (dataset.quality_completeness + dataset.quality_accuracy + dataset.quality_currentness) / 3.0
            
            # Get geojson footprint from coverage
            geojson_footprint = None
            if hasattr(dataset, 'coverage') and dataset.coverage.exists():
                coverage = dataset.coverage.first()
                if coverage and coverage.geometry:
                    geojson_footprint = coverage.geometry.geojson
            
>>>>>>> origin/main
            geojson_feature = {
                'id': str(dataset.id),
                'title': dataset.title,
                'data_type': dataset.data_type,
                'licensing': dataset.licensing,
<<<<<<< HEAD
                'source': dataset.data_source.name,
                'source_url': dataset.source_url,
                'formats_available': dataset.formats_available,
                'last_updated': dataset.last_updated.isoformat() if dataset.last_updated else None,
                'quality_score': dataset.quality_score,
                'geojson_footprint': dataset.geojson_footprint
=======
                'source': dataset.data_source.name if dataset.data_source else None,
                'source_url': getattr(dataset, 'source_url', None),
                'formats_available': formats_available,
                'last_updated': dataset.updated_at.isoformat() if dataset.updated_at else None,
                'quality_score': quality_score,
                'geojson_footprint': geojson_footprint
>>>>>>> origin/main
            }
            results.append(geojson_feature)
        
        return Response({
            'results': results,
            'count': len(results),
            'message': f'Found {len(results)} datasets in the specified area',
            'deprecated': True,
            'message_deprecated': 'This endpoint is deprecated. Use /search/ instead with bbox parameter.'
        })
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
<<<<<<< HEAD
        """Get dataset statistics"""
        queryset = self.get_queryset()
        
        total_datasets = queryset.count()
        data_sources = queryset.values_list('data_source__name', flat=True).distinct()
        # Get all formats from formats_available arrays
        formats = set()
        for dataset in queryset.exclude(formats_available__isnull=True):
            if dataset.formats_available:
                formats.update(dataset.formats_available)
        formats = list(formats)
        
        # Temporal range
        temporal_range = queryset.aggregate(
            min_date=Min('temporal_start'),
            max_date=Max('temporal_end')
        )
        
        return Response({
            'total_datasets': total_datasets,
            'data_sources': list(data_sources),
            'available_formats': list(formats),
            'temporal_range': temporal_range,
        })
=======
        """
        Optimized dataset statistics with Redis caching and performance monitoring.
        
        Returns:
        - total_datasets: Count of public and available datasets
        - data_sources: List of active data source names
        - available_formats: Distinct list of all data formats
        - temporal_range: Min/max dates with span calculation
        - cache_info: Information about cache status and data freshness
        """
        # Import the optimized statistics logic directly
        from .views.statistics import DatasetStatisticsView
        import time
        from datetime import datetime
        from django.core.cache import cache
        from django.http import JsonResponse
        
        start_time = time.time()
        
        # Try to get from cache first using the same cache key pattern as the view decorator
        cache_key = f"gis_stats:views.decorators.cache.cache_page.{request.get_full_path()}.GET.{request.META.get('HTTP_ACCEPT_LANGUAGE', 'en')}"
        cached_data = cache.get(cache_key)
        
        if cached_data is not None:
            # Return cached data with cache HIT status
            cached_data['cache_info']['cached'] = True
            cached_data['cache_info']['query_time_ms'] = round((time.time() - start_time) * 1000, 2)
            
            response = Response(cached_data, status=status.HTTP_200_OK)
            response['X-Cache-Status'] = 'HIT'
            response['X-Query-Time-Ms'] = str(cached_data['cache_info']['query_time_ms'])
            response['X-Cache-TTL'] = '3600'
            response['Cache-Control'] = 'public, max-age=3600'
            
            return response
        
        # Cache miss - generate fresh data
        stats_view = DatasetStatisticsView()
        response_data = stats_view._get_optimized_statistics()
        
        # Add metadata about the response
        response_data = {
            **response_data,
            'cache_info': {
                'cached': False,
                'ttl_seconds': 3600,  # 1 hour
                'generated_at': datetime.utcnow().isoformat() + 'Z',
                'query_time_ms': round((time.time() - start_time) * 1000, 2)
            }
        }
        
        # Cache the response for 1 hour (3600 seconds)
        cache.set(cache_key, response_data, 3600)
        
        # Create response with cache headers
        response = Response(response_data, status=status.HTTP_200_OK)
        response['X-Cache-Status'] = 'MISS'
        response['X-Query-Time-Ms'] = str(response_data['cache_info']['query_time_ms'])
        response['X-Cache-TTL'] = '3600'
        response['Cache-Control'] = 'public, max-age=3600'
        
        return response
>>>>>>> origin/main
    
    @action(detail=False, methods=['get'], url_path='recommendations')
    def get_recommendations(self, request):
        """
        Get dataset recommendations based on user preferences or popular datasets.
        
        Query Parameters:
            data_type (str): Preferred data type for recommendations
            location (str): Location to find relevant datasets near
            limit (int): Number of recommendations (default 5, max 20)
            
        Returns:
            Response: JSON response with recommended datasets
        """
        logger.info("Dataset recommendations requested")
        
        try:
            # Extract parameters
            preferred_type = request.query_params.get('data_type')
            location = request.query_params.get('location', '').strip()
            limit = min(int(request.query_params.get('limit', 5)), 20)
            
            queryset = self.get_queryset()
            
            # Apply location-based filtering if provided
            if location:
                geocoded = self._geocode_location(location)
                if geocoded:
                    lat, lon = geocoded['lat'], geocoded['lon']
                    buffer = 0.1  # 10km buffer for recommendations
                    bbox = f"{lon-buffer},{lat-buffer},{lon+buffer},{lat+buffer}"
                    queryset = self._apply_bbox_filter(queryset, bbox)
            
            # Filter by preferred data type
            if preferred_type:
                queryset = queryset.filter(data_type=preferred_type)
            
            # Order by quality, popularity, and recency
            recommendations = queryset.order_by(
                '-quality_score', 
                '-download_count', 
                '-view_count',
                '-last_updated'
            )[:limit]
            
            results = []
            for dataset in recommendations:
                result = self._build_search_result(dataset)
                result['recommendation_reason'] = self._get_recommendation_reason(
                    dataset, preferred_type, bool(location)
                )
                results.append(result)
            
            response_data = {
                'recommendations': results,
                'count': len(results),
                'criteria': {
                    'data_type': preferred_type,
                    'location': location,
                    'factors': ['quality_score', 'popularity', 'recency']
                },
                'message': f'Found {len(results)} recommended datasets'
            }
            
            logger.info(f"Returning {len(results)} recommendations")
            return Response(response_data)
            
        except Exception as e:
            logger.error(f"Error generating recommendations: {e}")
            return Response({'error': 'Failed to generate recommendations'}, status=500)
    
    def _get_recommendation_reason(self, dataset, preferred_type, has_location):
        """Generate recommendation reason text."""
        reasons = []
        
        if dataset.quality_score and dataset.quality_score > 90:
            reasons.append("High quality data")
        
<<<<<<< HEAD
        if dataset.download_count > 100:
=======
        download_count = getattr(dataset.usage, 'download_count', 0) if hasattr(dataset, 'usage') and dataset.usage else 0
        if download_count > 100:
>>>>>>> origin/main
            reasons.append("Popular dataset")
        
        if preferred_type and dataset.data_type == preferred_type:
            reasons.append(f"Matches your {preferred_type} preference")
        
        if has_location:
            reasons.append("Covers your area of interest")
        
        if dataset.data_source.name == "Ordnance Survey":
            reasons.append("Official UK mapping data")
        
        return ", ".join(reasons) if reasons else "Recommended for you"
    
    @action(detail=False, methods=['get'], url_path='popular')
    def get_popular_datasets(self, request):
        """
<<<<<<< HEAD
        Get most popular datasets based on download and view counts.
        
        Query Parameters:
            period (str): Time period for popularity (week, month, all)
            limit (int): Number of results (default 10, max 50)
            
        Returns:
            Response: JSON response with popular datasets
=======
        Get most popular datasets based on download and view counts with period filtering.
        
        Query Parameters:
            period (str): Time period for popularity (day, week, month, all) - default 'all'
            limit (int): Number of results (default 10, max 50)
            include_trending (bool): Include trending score calculation - default false
           
        Returns:
            Response: JSON response with popular datasets and analytics
>>>>>>> origin/main
        """
        logger.info("Popular datasets requested")
        
        try:
            limit = min(int(request.query_params.get('limit', 10)), 50)
            period = request.query_params.get('period', 'all')
            
            queryset = self.get_queryset()
<<<<<<< HEAD
            
            # Order by popularity metrics
            popular_datasets = queryset.order_by(
                '-download_count',
                '-view_count', 
                '-quality_score'
            )[:limit]
            
            results = []
            for dataset in popular_datasets:
                result = self._build_search_result(dataset)
                result['popularity_metrics'] = {
                    'download_count': dataset.download_count,
                    'view_count': dataset.view_count,
                    'quality_score': dataset.quality_score
                }
                results.append(result)
            
            response_data = {
                'popular_datasets': results,
                'count': len(results),
                'period': period,
                'message': f'Found {len(results)} popular datasets'
            }
            
            logger.info(f"Returning {len(results)} popular datasets")
=======
            popular_datasets = queryset.order_by('-created_at')[:limit]
            
            # Use the same serializer approach as the working list endpoint
            serializer_class = self._choose_list_serializer()
            serializer = serializer_class(popular_datasets, many=True)
            
            response_data = {
                'popular_datasets': serializer.data,
                'count': len(serializer.data),
                'period': period,
                'message': f'Found {len(serializer.data)} popular datasets for period: {period}'
            }
            
            logger.info(f"Returning {len(serializer.data)} popular datasets for period: {period}")
>>>>>>> origin/main
            return Response(response_data)
            
        except Exception as e:
            logger.error(f"Error getting popular datasets: {e}")
            return Response({'error': 'Failed to get popular datasets'}, status=500)
<<<<<<< HEAD
=======
    
    def _get_period_analytics(self, queryset, period):
        """
        Get datasets with period-specific analytics
        """
        from django.utils import timezone
        from django.db.models import Sum
        from .datasets_models import DatasetViewHistory
        
        today = timezone.now().date()
        
        # Calculate date range based on period
        if period == 'day':
            start_date = today
            end_date = today
        elif period == 'week':
            start_date = today - timedelta(days=7)
            end_date = today
        elif period == 'month':
            start_date = today - timedelta(days=30)
            end_date = today
        else:
            return None
        
        # Get view history for the period
        period_views = DatasetViewHistory.objects.filter(
            date__gte=start_date,
            date__lte=end_date,
            dataset__in=queryset
        ).values('dataset').annotate(
            period_views=Sum('view_count'),
            period_unique_viewers=Sum('unique_viewers')
        ).order_by('-period_views')
        
        # Get datasets with period metrics
        dataset_ids = [item['dataset'] for item in period_views]
        datasets_with_metrics = queryset.filter(id__in=dataset_ids)
        
        # Create a lookup for period metrics
        period_metrics_lookup = {
            item['dataset']: {
                'period_views': item['period_views'],
                'period_unique_viewers': item['period_unique_viewers']
            }
            for item in period_views
        }
        
        # Annotate datasets with period metrics and sort
        result_datasets = []
        for dataset in datasets_with_metrics:
            dataset._period_metrics = period_metrics_lookup.get(dataset.id, {
                'period_views': 0,
                'period_unique_viewers': 0
            })
            result_datasets.append(dataset)
        
        # Sort by period views
        result_datasets.sort(key=lambda d: d._period_metrics['period_views'], reverse=True)
        
        return result_datasets
    
    def _get_dataset_period_metrics(self, dataset, period):
        """
        Get specific metrics for a dataset over a given period
        """
        from django.utils import timezone
        from django.db.models import Sum
        from .datasets_models import DatasetViewHistory
        
        today = timezone.now().date()
        
        if period == 'day':
            start_date = today
            end_date = today
        elif period == 'week':
            start_date = today - timedelta(days=7)
            end_date = today
        elif period == 'month':
            start_date = today - timedelta(days=30)
            end_date = today
        else:
            return {}
        
        # Check if dataset has period metrics from previous query
        if hasattr(dataset, '_period_metrics'):
            return {
                f'{period}_views': dataset._period_metrics['period_views'],
                f'{period}_unique_viewers': dataset._period_metrics['period_unique_viewers']
            }
        
        # Query period metrics
        period_data = DatasetViewHistory.objects.filter(
            dataset=dataset,
            date__gte=start_date,
            date__lte=end_date
        ).aggregate(
            period_views=Sum('view_count'),
            period_unique_viewers=Sum('unique_viewers')
        )
        
        return {
            f'{period}_views': period_data['period_views'] or 0,
            f'{period}_unique_viewers': period_data['period_unique_viewers'] or 0
        }
    
    def _calculate_trending_score(self, dataset):
        """
        Calculate trending score based on recent view patterns
        Score considers: recent growth rate, velocity, and momentum
        """
        from django.utils import timezone
        from django.db.models import Sum
        from .datasets_models import DatasetViewHistory
        
        today = timezone.now().date()
        
        # Get view data for trend analysis
        recent_7_days = DatasetViewHistory.objects.filter(
            dataset=dataset,
            date__gte=today - timedelta(days=7),
            date__lte=today
        ).aggregate(views_7d=Sum('view_count'))['views_7d'] or 0
        
        previous_7_days = DatasetViewHistory.objects.filter(
            dataset=dataset,
            date__gte=today - timedelta(days=14),
            date__lt=today - timedelta(days=7)
        ).aggregate(views_7d=Sum('view_count'))['views_7d'] or 0
        
        recent_30_days = DatasetViewHistory.objects.filter(
            dataset=dataset,
            date__gte=today - timedelta(days=30),
            date__lte=today
        ).aggregate(views_30d=Sum('view_count'))['views_30d'] or 0
        
        # Calculate trending components
        if previous_7_days > 0:
            # Growth rate: how much recent week grew compared to previous week
            growth_rate = (recent_7_days - previous_7_days) / previous_7_days
        else:
            # If no previous data, use recent activity as indicator
            growth_rate = min(recent_7_days / 10.0, 1.0)  # Cap at 1.0
        
        # Velocity: recent activity level (views per day in last 7 days)
        velocity = recent_7_days / 7.0
        
        # Momentum: overall recent activity (30-day average)
        momentum = recent_30_days / 30.0
        
        # Combine factors (weighted formula)
        trending_score = (
            growth_rate * 0.5 +      # 50% weight on growth
            velocity * 0.003 +       # Scale velocity (3 views/day = 0.9 points)
            momentum * 0.002         # Scale momentum (5 views/day = 1.0 points) 
        )
        
        # Cap score between -1.0 and 2.0
        trending_score = max(-1.0, min(2.0, trending_score))
        
        return round(trending_score, 3)
    
    def _get_period_description(self, period):
        """Get human-readable description of the period"""
        descriptions = {
            'day': 'Last 24 hours',
            'week': 'Last 7 days', 
            'month': 'Last 30 days',
            'all': 'All time'
        }
        return descriptions.get(period, 'Unknown period')
    
    @action(detail=False, methods=['get'], url_path='trending')
    def get_trending_datasets(self, request):
        """
        Get trending datasets based on recent view growth patterns.
        
        Query Parameters:
            limit (int): Number of results (default 10, max 50)
            min_score (float): Minimum trending score (default 0.1)
            
        Returns:
            Response: JSON response with trending datasets
        """
        logger.info("Trending datasets requested")
        
        try:
            limit = min(int(request.query_params.get('limit', 10)), 50)
            min_score = float(request.query_params.get('min_score', 0.1))
            
            queryset = self.get_queryset()
            
            # Calculate trending scores for all datasets with recent activity
            trending_datasets = []
            
            # Only consider datasets with some views to avoid noise
            active_datasets = queryset.filter(usage__view_count__gt=0)[:200]  # Limit to top 200 for performance
            
            for dataset in active_datasets:
                trending_score = self._calculate_trending_score(dataset)
                if trending_score >= min_score:
                    dataset._trending_score = trending_score
                    trending_datasets.append(dataset)
            
            # Sort by trending score
            trending_datasets.sort(key=lambda d: d._trending_score, reverse=True)
            trending_datasets = trending_datasets[:limit]
            
            results = []
            for dataset in trending_datasets:
                result = self._build_search_result(dataset)
                result['trending_metrics'] = {
                    'trending_score': dataset._trending_score,
                    'total_views': getattr(dataset.usage, 'view_count', 0) if hasattr(dataset, 'usage') and dataset.usage else 0,
                    'recent_activity': self._get_dataset_period_metrics(dataset, 'week')
                }
                results.append(result)
            
            response_data = {
                'trending_datasets': results,
                'count': len(results),
                'analytics': {
                    'min_trending_score': min_score,
                    'datasets_analyzed': active_datasets.count(),
                    'trending_algorithm': 'Growth rate + velocity + momentum weighted formula'
                },
                'message': f'Found {len(results)} trending datasets'
            }
            
            logger.info(f"Returning {len(results)} trending datasets")
            return Response(response_data)
            
        except Exception as e:
            logger.error(f"Error getting trending datasets: {e}")
            return Response({'error': 'Failed to get trending datasets'}, status=500)
    
    @action(detail=False, methods=['get'], url_path='featured')
    def get_featured_datasets(self, request):
        """
        Get featured datasets - high-quality, well-documented datasets.
        
        Query Parameters:
            limit (int): Maximum number of results (default 20, max 100)
            min_quality_score (float): Minimum quality score (default 0.8)
            
        Returns:
            Response: JSON response with featured datasets
        """
        logger.info("Featured datasets requested")
        
        try:
            limit = int(request.query_params.get('limit', 20))
            limit = min(limit, 100)  # Cap at 100
            min_quality_score = float(request.query_params.get('min_quality_score', 0.8))
            
            from django.db.models import Q, F, Count, Avg, Case, When, IntegerField
            
            # Create a quality score based on multiple factors
            queryset = self.get_queryset().annotate(
                # Calculate quality score based on multiple factors
                calculated_quality_score=Case(
                    # High quality: has good metadata, licensing, and usage
                    When(
                        Q(description__isnull=False) & 
                        Q(description__gt='') &
                        Q(licensing__isnull=False) &
                        Q(usage__view_count__gte=100),
                        then=1.0
                    ),
                    # Medium quality: has some metadata and usage
                    When(
                        Q(description__isnull=False) & 
                        Q(description__gt='') &
                        Q(usage__view_count__gte=50),
                        then=0.8
                    ),
                    # Lower quality: minimal metadata
                    When(
                        Q(description__isnull=False) & 
                        Q(description__gt=''),
                        then=0.6
                    ),
                    default=0.4,
                    output_field=models.FloatField()
                )
            ).filter(
                calculated_quality_score__gte=min_quality_score,
                is_public=True,
                is_active=True
            ).order_by('-calculated_quality_score', '-usage__view_count', '-created_at')[:limit]
            
            # Serialize the datasets
            results = []
            for dataset in queryset:
                serializer = self.get_serializer(dataset)
                result = serializer.data
                
                # Add featured-specific metadata
                result['featured_metrics'] = {
                    'quality_score': float(dataset.calculated_quality_score),
                    'total_views': dataset.view_count or 0,
                    'featured_reason': self._get_featured_reason(dataset)
                }
                
                results.append(result)
            
            response_data = {
                'featured_datasets': results,
                'count': len(results),
                'metadata': {
                    'limit': limit,
                    'min_quality_score': min_quality_score,
                    'quality_algorithm': 'Metadata completeness + usage metrics weighted score'
                },
                'message': f'Found {len(results)} featured datasets'
            }
            
            logger.info(f"Returning {len(results)} featured datasets")
            return Response(response_data)
            
        except Exception as e:
            logger.error(f"Error getting featured datasets: {e}")
            return Response({'error': 'Failed to get featured datasets'}, status=500)
    
    def _get_featured_reason(self, dataset):
        """Generate a reason why this dataset is featured"""
        reasons = []
        
        view_count = getattr(dataset.usage, 'view_count', 0) if hasattr(dataset, 'usage') and dataset.usage else 0
        if view_count > 1000:
            reasons.append("High community engagement")
        elif view_count > 500:
            reasons.append("Popular with users")
            
        if dataset.description and len(dataset.description) > 200:
            reasons.append("Comprehensive documentation")
            
        if dataset.licensing and 'open' in dataset.licensing.lower():
            reasons.append("Open data licence")
            
        if hasattr(dataset, 'quality_score') and dataset.quality_score >= 0.9:
            reasons.append("Exceptional data quality")
        elif hasattr(dataset, 'quality_score') and dataset.quality_score >= 0.8:
            reasons.append("High data quality")
            
        return reasons[0] if reasons else "Curated selection"
    
    @action(detail=False, methods=['get'], url_path='analytics')
    def get_analytics_dashboard(self, request):
        """
        Get comprehensive analytics dashboard for dataset usage and trends.
        
        Query Parameters:
            period (str): Analysis period (day, week, month) - default 'week'
            include_charts (bool): Include chart data - default true
           
        Returns:
            Response: JSON response with comprehensive analytics
        """
        logger.info("Analytics dashboard requested")
        
        try:
            period = request.query_params.get('period', 'week')
            include_charts = request.query_params.get('include_charts', 'true').lower() == 'true'
            
            from django.utils import timezone
            from django.db.models import Sum, Count, Avg, Max
            from .datasets_models import DatasetViewHistory
            
            queryset = self.get_queryset()
            today = timezone.now().date()
            
            # Calculate date range
            if period == 'day':
                start_date = today
                period_days = 1
            elif period == 'week':
                start_date = today - timedelta(days=7)
                period_days = 7
            elif period == 'month':
                start_date = today - timedelta(days=30)
                period_days = 30
            else:
                start_date = today - timedelta(days=7)
                period_days = 7
            
            # Overall statistics
            total_datasets = queryset.count()
            total_views = queryset.aggregate(total=Sum('view_count'))['total'] or 0
            total_downloads = queryset.aggregate(total=Sum('download_count'))['total'] or 0
            
            # Period statistics
            period_stats = DatasetViewHistory.objects.filter(
                date__gte=start_date,
                date__lte=today
            ).aggregate(
                period_views=Sum('view_count'),
                period_unique_viewers=Sum('unique_viewers'),
                active_datasets=Count('dataset', distinct=True)
            )
            
            # Top performing datasets in period
            top_datasets_period = DatasetViewHistory.objects.filter(
                date__gte=start_date,
                date__lte=today
            ).values('dataset__title', 'dataset__id').annotate(
                period_views=Sum('view_count'),
                period_unique_viewers=Sum('unique_viewers')
            ).order_by('-period_views')[:10]
            
            # Data type breakdown
            data_type_stats = queryset.values('data_type').annotate(
                count=Count('id'),
                total_views=Sum('view_count'),
                avg_quality=Avg('quality_score')
            ).order_by('-total_views')
            
            # Source breakdown
            source_stats = queryset.values('data_source__name').annotate(
                count=Count('id'),
                total_views=Sum('view_count'),
                total_downloads=Sum('download_count')
            ).order_by('-total_views')[:10]
            
            # Quality score analysis
            quality_stats = {
                'avg_quality': queryset.aggregate(avg=Avg('quality_score'))['avg'] or 0,
                'max_quality': queryset.aggregate(max=Max('quality_score'))['max'] or 0,
                'high_quality_count': queryset.filter(quality_score__gte=90).count(),
                'medium_quality_count': queryset.filter(
                    quality_score__gte=70, quality_score__lt=90
                ).count(),
                'low_quality_count': queryset.filter(quality_score__lt=70).count()
            }
            
            analytics_data = {
                'overview': {
                    'total_datasets': total_datasets,
                    'total_views_all_time': total_views,
                    'total_downloads_all_time': total_downloads,
                    'period_views': period_stats['period_views'] or 0,
                    'period_unique_viewers': period_stats['period_unique_viewers'] or 0,
                    'active_datasets_period': period_stats['active_datasets'] or 0,
                    'avg_views_per_day': (period_stats['period_views'] or 0) / period_days,
                    'period': period,
                    'period_days': period_days
                },
                'top_datasets': {
                    'period': period,
                    'datasets': [
                        {
                            'id': item['dataset__id'],
                            'title': item['dataset__title'],
                            'period_views': item['period_views'],
                            'period_unique_viewers': item['period_unique_viewers']
                        }
                        for item in top_datasets_period
                    ]
                },
                'data_type_breakdown': [
                    {
                        'data_type': item['data_type'],
                        'dataset_count': item['count'],
                        'total_views': item['total_views'] or 0,
                        'avg_quality_score': round(item['avg_quality'] or 0, 1)
                    }
                    for item in data_type_stats
                ],
                'source_breakdown': [
                    {
                        'source': item['data_source__name'],
                        'dataset_count': item['count'],
                        'total_views': item['total_views'] or 0,
                        'total_downloads': item['total_downloads'] or 0
                    }
                    for item in source_stats
                ],
                'quality_metrics': {
                    'average_quality_score': round(quality_stats['avg_quality'], 1),
                    'highest_quality_score': quality_stats['max_quality'],
                    'high_quality_datasets': quality_stats['high_quality_count'],
                    'medium_quality_datasets': quality_stats['medium_quality_count'],
                    'low_quality_datasets': quality_stats['low_quality_count'],
                    'quality_distribution': {
                        'high (90+)': quality_stats['high_quality_count'],
                        'medium (70-89)': quality_stats['medium_quality_count'],
                        'low (<70)': quality_stats['low_quality_count']
                    }
                }
            }
            
            # Add chart data if requested
            if include_charts:
                chart_data = self._generate_chart_data(start_date, today, period_days)
                analytics_data['charts'] = chart_data
            
            response_data = {
                'analytics': analytics_data,
                'metadata': {
                    'generated_at': timezone.now().isoformat(),
                    'period': period,
                    'date_range': {
                        'start': start_date.isoformat(),
                        'end': today.isoformat()
                    },
                    'includes_charts': include_charts
                },
                'message': f'Analytics dashboard for {period} period'
            }
            
            logger.info(f"Returning analytics dashboard for {period} period")
            return Response(response_data)
            
        except Exception as e:
            logger.error(f"Error generating analytics dashboard: {e}")
            return Response({'error': 'Failed to generate analytics dashboard'}, status=500)
    
    def _generate_chart_data(self, start_date, end_date, period_days):
        """
        Generate chart data for analytics dashboard
        """
        from django.utils import timezone
        from django.db.models import Sum, Count
        from .datasets_models import DatasetViewHistory
        
        # Daily view trends
        daily_views = []
        current_date = start_date
        
        while current_date <= end_date:
            day_stats = DatasetViewHistory.objects.filter(
                date=current_date
            ).aggregate(
                views=Sum('view_count'),
                unique_viewers=Sum('unique_viewers'),
                datasets=Count('dataset', distinct=True)
            )
            
            daily_views.append({
                'date': current_date.isoformat(),
                'views': day_stats['views'] or 0,
                'unique_viewers': day_stats['unique_viewers'] or 0,
                'active_datasets': day_stats['datasets'] or 0
            })
            
            current_date += timedelta(days=1)
        
        return {
            'daily_trends': daily_views,
            'summary': {
                'period_days': period_days,
                'data_points': len(daily_views)
            }
        }
    
    @action(detail=False, methods=['get'])
    def os_product_categories(self, request):
        """
        Get hierarchical OS product categories with dataset counts
        """
        try:
            from core.models import DataSource
            
            # Get OS data source
            try:
                os_source = DataSource.objects.get(name='Ordnance Survey')
            except DataSource.DoesNotExist:
                return Response({
                    'categories': [],
                    'message': 'Ordnance Survey data source not found'
                })
            
            # Get category counts for OS datasets only
            categories = []
            for category_key, category_name in Dataset.OS_PRODUCT_CATEGORIES:
                count = Dataset.objects.filter(
                    data_source=os_source,
                    os_product_category=category_key,
                    is_public=True,
                    is_active=True
                ).count()
                
                if count > 0:  # Only include categories with datasets
                    categories.append({
                        'key': category_key,
                        'name': category_name,
                        'count': count
                    })
            
            # Sort by count (most popular first)
            categories.sort(key=lambda x: x['count'], reverse=True)
            
            return Response({
                'categories': categories,
                'total_datasets': sum(cat['count'] for cat in categories),
                'message': f'Found {len(categories)} OS product categories'
            })
            
        except Exception as e:
            logger.error(f"Error getting OS product categories: {e}")
            return Response({'error': 'Failed to get OS product categories'}, status=500)
    
    @action(detail=False, methods=['get'], url_path='search-by-location')
    def search_by_location(self, request):
        """
        Search datasets by location with spatial filtering
        
        Query parameters:
        - q: Place name to search (required)
        - radius_km: Search radius in kilometers (optional, default varies by place type)
        - country_code: Optional country filter (ISO-2 or ISO-3)
        - limit: Maximum results (optional, default 50)
        
        Example: /datasets/search-by-location/?q=London&radius_km=20&limit=100
        """
        try:
            # Get and validate query parameters
            place_query = request.query_params.get('q', '').strip()
            if not place_query:
                return Response({
                    'error': 'Place name (q) parameter is required'
                }, status=400)
            
            radius_km = request.query_params.get('radius_km')
            country_code = request.query_params.get('country_code')
            limit = min(int(request.query_params.get('limit', 50)), 1000)
            
            # Parse radius if provided
            if radius_km:
                try:
                    radius_km = int(radius_km)
                    if radius_km <= 0 or radius_km > 1000:
                        return Response({
                            'error': 'radius_km must be between 1 and 1000 kilometers'
                        }, status=400)
                except ValueError:
                    return Response({
                        'error': 'radius_km must be a valid integer'
                    }, status=400)
            
            # Initialize location service and search
            location_service = LocationSearchService()
            queryset = location_service.search_datasets_by_place(
                place_query, 
                radius_km=radius_km,
                country_code=country_code
            )
            
            # Apply additional filters
            queryset = self._apply_filters(queryset, {
                'data_type': request.query_params.get('data_type'),
                'licensing': request.query_params.get('licensing'),
                'format': request.query_params.get('format')
            })
            
            # Get location metadata
            location_metadata = location_service.resolve_place(place_query, country_code)
            
            # Apply ordering
            queryset = queryset.order_by('-quality_score', '-updated_at')
            
            # Apply DRF pagination if enabled, otherwise use manual limit
            page = self.paginate_queryset(queryset)
            if page is not None:
                results = [self._build_search_result(dataset) for dataset in page]
                paginated_response = self.get_paginated_response(results)
                
                # Extend paginated response with query metadata
                paginated_response.data.update({
                    'query': {
                        'place': place_query,
                        'radius_km': radius_km,
                        'country_code': country_code
                    },
                    'location': location_metadata,
                    'message': f'Found datasets near {place_query}'
                })
                return paginated_response
            
            # Fallback to manual pagination for backward compatibility
            total_count = queryset.count()
            queryset = queryset[:limit]
            results = [self._build_search_result(dataset) for dataset in queryset]
            
            response_data = {
                'results': results,
                'count': len(results),
                'total_count': total_count,
                'query': {
                    'place': place_query,
                    'radius_km': radius_km,
                    'country_code': country_code
                },
                'location': location_metadata,
                'message': f'Found {total_count} datasets near {place_query}'
            }
            
            logger.info(f"Location search for '{place_query}' returned {len(results)} results")
            return Response(response_data)
            
        except Exception as e:
            logger.error(f"Error in search_by_location: {e}")
            return Response({
                'error': 'Failed to search datasets by location'
            }, status=500)
    
    @action(detail=False, methods=['get'], url_path='search-by-country')
    def search_by_country(self, request):
        """
        Search datasets by country using countries_covered field
        
        Query parameters:
        - country: Country code (ISO-2/3) or country name (required)
        - country_code: Alternative parameter name for country (optional)
        - limit: Maximum results (optional, default 50)
        
        Example: /datasets/search-by-country/?country=GBR&limit=100
        Example: /datasets/search-by-country/?country_code=GBR&limit=100
        """
        try:
            # Get and validate query parameters (support both 'country' and 'country_code')
            country_query = request.query_params.get('country') or request.query_params.get('country_code')
            if not country_query or not country_query.strip():
                return Response({
                    'error': 'Country parameter is required (use "country" or "country_code")'
                }, status=400)
            country_query = country_query.strip()
            
            limit = min(int(request.query_params.get('limit', 50)), 1000)
            
            # Initialize location service and search
            location_service = LocationSearchService()
            queryset = location_service.search_datasets_by_country(country_query)
            
            # Apply additional filters
            queryset = self._apply_filters(queryset, {
                'data_type': request.query_params.get('data_type'),
                'licensing': request.query_params.get('licensing'),
                'format': request.query_params.get('format')
            })
            
            # Get country metadata
            resolved_country = location_service.resolve_country(country_query)
            
            # Apply ordering
            queryset = queryset.order_by('-quality_score', '-updated_at')
            
            # Apply DRF pagination if enabled, otherwise use manual limit
            page = self.paginate_queryset(queryset)
            if page is not None:
                results = [self._build_search_result(dataset) for dataset in page]
                paginated_response = self.get_paginated_response(results)
                
                # Extend paginated response with query metadata
                paginated_response.data.update({
                    'query': {
                        'country': country_query,
                        'resolved_country_code': resolved_country
                    },
                    'message': f'Found datasets for {country_query}'
                })
                return paginated_response
            
            # Fallback to manual pagination for backward compatibility
            total_count = queryset.count()
            queryset = queryset[:limit]
            results = [self._build_search_result(dataset) for dataset in queryset]
            
            response_data = {
                'results': results,
                'count': len(results),
                'total_count': total_count,
                'query': {
                    'country': country_query,
                    'resolved_country_code': resolved_country
                },
                'message': f'Found {total_count} datasets for {country_query}'
            }
            
            logger.info(f"Country search for '{country_query}' returned {len(results)} results")
            return Response(response_data)
            
        except Exception as e:
            logger.error(f"Error in search_by_country: {e}")
            return Response({
                'error': 'Failed to search datasets by country'
            }, status=500)
    
    @action(detail=False, methods=['get'], url_path='location-suggestions')
    def location_suggestions(self, request):
        """
        Get location suggestions for autocomplete functionality
        
        Query parameters:
        - q: Partial place name (required, minimum 2 characters)
        - limit: Maximum suggestions (optional, default 10, max 20)
        - country_code: Optional country filter
        
        Example: /datasets/location-suggestions/?q=Lon&limit=5
        """
        try:
            # Get and validate query parameters
            query = request.query_params.get('q', '').strip()
            if not query or len(query) < 2:
                return Response({
                    'error': 'Query must be at least 2 characters long'
                }, status=400)
            
            # Validate limit parameter
            raw_limit = request.query_params.get('limit', '10')
            try:
                limit = int(raw_limit)
            except ValueError:
                return Response({
                    'error': 'limit must be a valid integer between 1 and 20'
                }, status=400)
            
            if limit < 1 or limit > 20:
                return Response({
                    'error': 'limit must be between 1 and 20'
                }, status=400)
            
            country_code = request.query_params.get('country_code')
            
            # Initialize location service and get suggestions
            location_service = LocationSearchService()
            suggestions = location_service.get_location_suggestions(query, limit=limit, country_code=country_code)
            
            response_data = {
                'suggestions': suggestions,
                'count': len(suggestions),
                'query': query,
                'message': f'Found {len(suggestions)} location suggestions'
            }
            
            logger.debug(f"Location suggestions for '{query}' returned {len(suggestions)} results")
            return Response(response_data)
            
        except Exception as e:
            logger.error(f"Error in location_suggestions: {e}")
            return Response({
                'error': 'Failed to get location suggestions'
            }, status=500)

    @action(detail=True, methods=['get'], url_path='track-download')
    def track_download(self, request, pk=None):
        """
        Track dataset download with rate limiting and privacy protection.

        This endpoint should be called before redirecting users to external data sources
        to properly track download statistics.

        Args:
            pk: Dataset ID

        Returns:
            Response: JSON response with download tracking confirmation and redirect URL
        """
        try:
            # Get the dataset instance
            dataset = self.get_object()

            # Get client identifier (anonymized) using existing method
            client_id = self._get_client_identifier(request)

            # Create rate limiting key for downloads (different from views)
            rate_limit_key = f"dataset_download_{dataset.id}_{client_id}"

            # Check if this client has downloaded this dataset recently (within 1 hour)
            if not cache.get(rate_limit_key):
                # Increment download count using manager method
                new_count = Dataset.objects.increment_download_count(dataset.id)

                # Set rate limiting cache (1 hour to prevent spam while allowing legitimate re-downloads)
                cache.set(rate_limit_key, True, 3600)

                logger.info(f"Download tracked for dataset {dataset.id}, new count: {new_count}")
                tracked = True
            else:
                logger.debug(f"Download tracking rate-limited for dataset {dataset.id} by client {client_id}")
                tracked = False

            # Determine the redirect URL using the same logic as frontend
            redirect_url = None

            # Check for legacy URL fields first (backwards compatibility)
            if hasattr(dataset, 'source_url') and dataset.source_url:
                redirect_url = dataset.source_url
            elif hasattr(dataset, 'access_url') and dataset.access_url:
                redirect_url = dataset.access_url
            # Use dataset endpoints - prefer primary endpoint
            elif hasattr(dataset, 'endpoints') and dataset.endpoints.exists():
                primary_endpoint = dataset.endpoints.filter(is_primary=True).first()
                if primary_endpoint:
                    redirect_url = primary_endpoint.url
                else:
                    # Fall back to first available endpoint
                    first_endpoint = dataset.endpoints.first()
                    if first_endpoint:
                        redirect_url = first_endpoint.url

            # If no direct URL found, provide search fallback
            if not redirect_url:
                data_source_name = dataset.data_source.name if hasattr(dataset, 'data_source') and dataset.data_source else 'data'
                from urllib.parse import quote
                search_query = quote(f"{dataset.title} {data_source_name} download")
                redirect_url = f"https://www.google.com/search?q={search_query}"

            return Response({
                'success': True,
                'tracked': tracked,
                'dataset_id': dataset.id,
                'dataset_title': dataset.title,
                'redirect_url': redirect_url,
                'message': 'Download tracked successfully' if tracked else 'Download tracking rate-limited'
            })

        except Exception as e:
            logger.error(f"Error tracking download for dataset {pk}: {e}")
            return Response({
                'error': 'Failed to track download',
                'success': False
            }, status=500)
>>>>>>> origin/main

class DatasetCollectionViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for dataset collections"""
    queryset = DatasetCollection.objects.all().prefetch_related('datasets')
    serializer_class = DatasetCollectionSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'description']
<<<<<<< HEAD
    ordering = ['name']
=======
    ordering = ['name']


# STAC API Views (re-exported from stac.views)
from stac.views import (
    STACLandingPageView,
    STACConformanceView,
    STACAPIDefinitionView,
    STACCollectionsView,
    STACCollectionView,
    STACItemsView,
    STACItemView,
    STACSearchView,
)
>>>>>>> origin/main
