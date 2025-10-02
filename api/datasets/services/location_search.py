"""
LocationSearchService - Comprehensive location-based dataset search functionality

This service encapsulates location-based dataset search logic, providing methods for:
- Place name resolution and geocoding
- Country-based dataset filtering  
- Spatial filtering with buffer distances
- Location suggestions for autocomplete

Integrates with existing infrastructure:
- GlobalGeocodingService for place resolution
- GlobalCountryDetectionService for country handling
- GlobalGazetteer managers for tiered search
- Dataset spatial indexes for optimal performance
"""

import logging
from typing import Dict, List, Optional, Any
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import QuerySet
from django.db import models

from search.geocoding import GlobalGeocodingService
from ..services.global_country_detection import GlobalCountryDetectionService
from ..models.normalized_schema import Dataset
from ..datasets_models import GlobalGazetteer
from ..utils.search_helpers import apply_spatial_filter, perform_text_search, generate_facets

logger = logging.getLogger(__name__)


class LocationSearchService:
    """
    Service for location-based dataset search operations
    
    Provides consistent interface for place resolution, country detection,
    and spatial filtering while leveraging existing geocoding infrastructure.
    """
    
    def __init__(self, 
                 default_buffer_km: int = 10,
                 max_results: int = 1000,
                 confidence_threshold: float = 0.5):
        """
        Initialize LocationSearchService with configuration
        
        Args:
            default_buffer_km: Default spatial buffer distance in kilometers
            max_results: Maximum number of results to return
            confidence_threshold: Minimum confidence for geocoding results
        """
        self.default_buffer_km = default_buffer_km
        self.max_results = max_results
        self.confidence_threshold = confidence_threshold
        
        # Initialize dependent services
        self.geocoding_service = GlobalGeocodingService()
        self.country_service = GlobalCountryDetectionService()
        
        logger.info(f"Initialized LocationSearchService with buffer={default_buffer_km}km, "
                   f"max_results={max_results}, confidence={confidence_threshold}")
    
    def resolve_place(self, query: str, country_code: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Resolve place name to geographic coordinates and metadata
        
        Args:
            query: Place name to resolve
            country_code: Optional country filter (ISO-2 or ISO-3)
            
        Returns:
            Dict with lat, lon, display_name, buffer_km, country_code, place_type
            None if place cannot be resolved
        """
        if not query or not query.strip():
            logger.warning("Empty query provided to resolve_place")
            return None
            
        try:
            # Use GlobalGeocodingService for place resolution
            geocode_result = self.geocoding_service.geocode(
                query.strip(), 
                country_code=country_code
            )
            
            if not geocode_result or geocode_result.confidence_score < self.confidence_threshold:
                logger.info(f"Place '{query}' not found or low confidence")
                return None
                
            # Determine appropriate buffer based on place type
            buffer_km = self._get_default_buffer(geocode_result.place_type)
            
            result = {
                'lat': geocode_result.lat,
                'lon': geocode_result.lon,
                'display_name': geocode_result.display_name,
                'buffer_km': buffer_km,
                'country_code': geocode_result.country_code,
                'place_type': geocode_result.place_type,
                'confidence_score': geocode_result.confidence_score,
                # TODO: Remove deprecated 'confidence' alias in next minor version
                'confidence': geocode_result.confidence_score  # Deprecated, use confidence_score
            }
            
            logger.debug(f"Resolved '{query}' to {result['display_name']} "
                        f"({result['lat']}, {result['lon']}) with {buffer_km}km buffer")
            
            return result
            
        except Exception as e:
            logger.error(f"Error resolving place '{query}': {e}")
            return None
    
    def resolve_country(self, country_identifier: str) -> Optional[str]:
        """
        Resolve country name or code to ISO-3 country code
        
        Args:
            country_identifier: Country name or ISO-2/ISO-3 code
            
        Returns:
            ISO-3 country code or None if not found
        """
        if not country_identifier or not country_identifier.strip():
            logger.warning("Empty country identifier provided")
            return None
            
        try:
            country_info = self.country_service.get_country_info(country_identifier.strip())
            
            if country_info and 'iso3' in country_info:
                logger.debug(f"Resolved country '{country_identifier}' to {country_info['iso3']}")
                return country_info['iso3']
                
            logger.warning(f"Could not resolve country '{country_identifier}'")
            return None
            
        except Exception as e:
            logger.error(f"Error resolving country '{country_identifier}': {e}")
            return None
    
    def get_location_suggestions(self, query: str, limit: int = 5, country_code: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get location suggestions for autocomplete functionality
        
        Args:
            query: Partial place name
            limit: Maximum number of suggestions
            country_code: Optional country filter (ISO-2 or ISO-3)
            
        Returns:
            List of suggestion dictionaries
        """
        if not query or len(query.strip()) < 2:
            return []
            
        try:
            # Use GlobalGazetteer's fast_geocode for suggestions with optional country filtering
            suggestions = GlobalGazetteer.objects.fast_geocode(
                query.strip(), 
                country_code=country_code,
                max_results=limit
            )
            
            results = []
            for suggestion in suggestions[:limit]:
                results.append({
                    'name': suggestion.name,
                    'display_name': suggestion.display_name,
                    'country_code': suggestion.country_code,
                    'place_type': suggestion.place_type,
                    'lat': float(suggestion.latitude) if suggestion.latitude else None,
                    'lon': float(suggestion.longitude) if suggestion.longitude else None
                })
            
            logger.debug(f"Found {len(results)} suggestions for '{query}'")
            return results
            
        except Exception as e:
            logger.error(f"Error getting suggestions for '{query}': {e}")
            return []
    
    def search_datasets_by_place(self, 
                                 query: str, 
                                 radius_km: Optional[int] = None,
                                 country_code: Optional[str] = None,
                                 relevance_boost: bool = False) -> QuerySet:
        """
        Search datasets by place name with spatial filtering
        
        Args:
            query: Place name to search
            radius_km: Search radius in kilometers (uses default if None)
            country_code: Optional country filter
            relevance_boost: Enable relevance boosting via GlobalGazetteer features
            
        Returns:
            QuerySet of matching Dataset objects
        """
        # Resolve place to coordinates
        location = self.resolve_place(query, country_code)
        if not location:
            logger.info(f"No location found for query '{query}', returning empty queryset")
            return Dataset.objects.none()
        
        # Use provided radius or location-appropriate default
        search_radius = radius_km if radius_km is not None else location['buffer_km']
        
        # Create spatial point and apply buffer filter
        point = self._create_spatial_point(location['lat'], location['lon'])
        queryset = Dataset.objects.public().with_related()
        queryset = apply_spatial_filter(queryset, point, search_radius)
        
        # Add relevance boosting via GlobalGazetteer spatial joins if requested
        if relevance_boost:
            queryset = self._apply_gazetteer_relevance_boost(queryset, point, search_radius)
        
        return queryset
    
    def search_datasets_by_country(self, country_code: str) -> QuerySet:
        """
        Search datasets by country using countries_covered field
        
        Uses __overlap semantics: finds datasets where the countries_covered array
        overlaps with the provided country code. This is consistent with DatasetFilter
        implementation and supports both single country lookups and multiple countries.
        
        Args:
            country_code: ISO-2 or ISO-3 country code
            
        Returns:
            QuerySet of datasets covering the specified country
        """
        # Resolve to ISO-3 code
        resolved_code = self.resolve_country(country_code)
        if not resolved_code:
            logger.warning(f"Could not resolve country code '{country_code}'")
            return Dataset.objects.none()
        
        # Filter using country_links relationship for normalized schema
        queryset = Dataset.objects.public().with_related().filter(
            country_links__country__code__in=[resolved_code]
        )
        
        logger.debug(f"Searching datasets for country {resolved_code}")
        return queryset
    
    def search_datasets_by_bbox(self, 
                                west: float, 
                                south: float, 
                                east: float, 
                                north: float) -> QuerySet:
        """
        Search datasets by bounding box intersection
        
        Args:
            west, south, east, north: Bounding box coordinates
            
        Returns:
            QuerySet of datasets intersecting the bounding box
        """
        # Validate coordinates
        if not self._validate_coordinates(south, west) or not self._validate_coordinates(north, east):
            logger.error(f"Invalid bounding box coordinates: {west},{south},{east},{north}")
            return Dataset.objects.none()
        
        # Apply bbox filter using coverage relationship
        queryset = Dataset.objects.public().with_related()
        
        try:
            from django.contrib.gis.geos import Polygon
            
            # Handle antimeridian-crossing bounding box (west > east)
            if west > east:
                # Create two polygons: west to 180 and -180 to east
                polygon1 = Polygon.from_bbox((west, south, 180, north))
                polygon1.srid = 4326
                polygon2 = Polygon.from_bbox((-180, south, east, north))
                polygon2.srid = 4326
                
                # Filter using OR logic for antimeridian-crossing case
                queryset = queryset.filter(
                    models.Q(coverage__bbox__intersects=polygon1) |
                    models.Q(coverage__bbox__intersects=polygon2) |
                    models.Q(coverage__geometry__intersects=polygon1) |
                    models.Q(coverage__geometry__intersects=polygon2)
                )
            else:
                # Normal case: west <= east
                search_polygon = Polygon.from_bbox((west, south, east, north))
                search_polygon.srid = 4326
                
                # Filter using both bbox and geometry intersection for comprehensive coverage
                queryset = queryset.filter(
                    models.Q(coverage__bbox__intersects=search_polygon) |
                    models.Q(coverage__geometry__intersects=search_polygon)
                )
            
        except Exception as e:
            logger.error(f"Error applying bbox filter: {e}")
            return Dataset.objects.none()
        
        logger.debug(f"Applied bbox filter: {west},{south},{east},{north}")
        return queryset
    
    def _create_spatial_point(self, lat: float, lon: float) -> Point:
        """
        Create PostGIS Point geometry from coordinates
        
        Args:
            lat: Latitude
            lon: Longitude
            
        Returns:
            Point geometry object
        """
        if not self._validate_coordinates(lat, lon):
            raise ValueError(f"Invalid coordinates: {lat}, {lon}")
            
        return Point(lon, lat, srid=4326)  # PostGIS uses lon,lat order
    
    def search_with_text_ranking(self, text_query: str, **filters) -> QuerySet:
        """
        Perform text search using search_vector field for enhanced relevance
        
        Args:
            text_query: Text to search for
            **filters: Additional filters to apply
            
        Returns:
            QuerySet with text search ranking
        """
        if not text_query or not text_query.strip():
            return Dataset.objects.public().with_related()
        
        try:
            queryset = Dataset.objects.public().with_related()
            if filters:
                queryset = queryset.filter(**filters)
            return perform_text_search(queryset, text_query.strip())
            
        except Exception as e:
            logger.error(f"Error performing text search: {e}")
            return Dataset.objects.none()
    
    def search_datasets_by_classification(self, 
                                        scheme: Optional[str] = None,
                                        code: Optional[str] = None,
                                        label: Optional[str] = None) -> QuerySet:
        """
        Search datasets by classification scheme, code, or label
        
        Args:
            scheme: Classification scheme name (e.g. 'iso_19115')
            code: Classification code
            label: Classification label
            
        Returns:
            QuerySet of datasets with matching classifications
        """
        queryset = Dataset.objects.public().with_related()
        
        try:
            filters = {}
            
            if scheme:
                filters['classification_links__classification__scheme__iexact'] = scheme
            if code:
                filters['classification_links__classification__code__iexact'] = code
            if label:
                filters['classification_links__classification__label__icontains'] = label
            
            if filters:
                queryset = queryset.filter(**filters).distinct()
                logger.debug(f"Applied classification filters: {filters}")
            
            return queryset
            
        except Exception as e:
            logger.error(f"Error filtering by classification: {e}")
            return Dataset.objects.none()
    
    def get_search_facets(self, queryset: QuerySet) -> Dict[str, List[Dict[str, Any]]]:
        """
        Generate facets for current search results
        
        Args:
            queryset: Current search results queryset
            
        Returns:
            Dictionary of facet data
        """
        try:
            return generate_facets(queryset)
        except Exception as e:
            logger.error(f"Error generating search facets: {e}")
            return {}
    
    def _validate_coordinates(self, lat: float, lon: float) -> bool:
        """
        Validate coordinate ranges
        
        Args:
            lat: Latitude to validate
            lon: Longitude to validate
            
        Returns:
            True if coordinates are valid
        """
        try:
            lat_float = float(lat)
            lon_float = float(lon)
            
            if not (-90 <= lat_float <= 90):
                logger.warning(f"Invalid latitude: {lat_float}")
                return False
                
            if not (-180 <= lon_float <= 180):
                logger.warning(f"Invalid longitude: {lon_float}")
                return False
                
            return True
            
        except (ValueError, TypeError):
            logger.warning(f"Non-numeric coordinates: {lat}, {lon}")
            return False
    
    def _get_default_buffer(self, place_type: str) -> int:
        """
        Get appropriate buffer distance based on place type
        
        Args:
            place_type: Type of place (city, country, region, etc.)
            
        Returns:
            Buffer distance in kilometers
        """
        place_type_lower = place_type.lower() if place_type else ""
        
        buffer_map = {
            'city': 10,
            'town': 5,
            'village': 2,
            'country': 50,
            'region': 25,
            'state': 30,
            'county': 15,
            'province': 20
        }
        
        # Check for partial matches
        for place_key, buffer_km in buffer_map.items():
            if place_key in place_type_lower:
                return buffer_km
        
        # Default buffer
        return self.default_buffer_km
    
    def _apply_gazetteer_relevance_boost(self, queryset: QuerySet, point: Point, radius_km: int) -> QuerySet:
        """
        Apply relevance boosting by joining to GlobalGazetteer features near coverage
        
        Args:
            queryset: Base queryset to boost
            point: Search point geometry
            radius_km: Search radius in kilometres
            
        Returns:
            QuerySet with relevance boost annotation and ordering
        """
        try:
            from django.contrib.gis.measure import D
            from django.db.models import Case, When, Value, DecimalField, Count
            from django.contrib.gis.db.models.functions import Distance
            
            # Get nearby important GlobalGazetteer features for boosting
            nearby_features = GlobalGazetteer.objects.filter(
                geom__dwithin=(point, D(km=radius_km))
            ).filter(
                place_type__in=['city', 'town', 'country', 'region']  # Important feature types
            ).annotate(
                distance_to_search=Distance('geom', point)
            ).order_by('distance_to_search')[:20]  # Limit to top 20 nearby features
            
            if not nearby_features.exists():
                # No nearby features, return queryset without boost
                return queryset
            
            # Annotate datasets with boost score based on proximity to important features
            # Higher score for datasets near important gazetteer features
            boost_cases = []
            
            for feature in nearby_features:
                # Calculate boost weight based on feature importance and distance
                if hasattr(feature, 'importance') and feature.importance:
                    base_boost = min(float(feature.importance) / 100.0, 0.5)  # Cap at 0.5
                else:
                    # Default boost based on place type
                    place_boosts = {
                        'country': 0.3,
                        'city': 0.4, 
                        'town': 0.2,
                        'region': 0.25
                    }
                    base_boost = place_boosts.get(feature.place_type.lower(), 0.1)
                
                # Reduce boost for more distant features
                if hasattr(feature, 'distance_to_search'):
                    distance_factor = max(0.1, 1.0 - (float(feature.distance_to_search.km) / radius_km))
                    boost_score = base_boost * distance_factor
                else:
                    boost_score = base_boost * 0.5
                
                # Apply boost to datasets whose coverage intersects this feature
                boost_cases.append(
                    When(
                        coverage__geometry__intersects=feature.geom,
                        then=Value(boost_score, output_field=DecimalField(max_digits=5, decimal_places=3))
                    )
                )
            
            # Apply boost annotation and ordering
            if boost_cases:
                queryset = queryset.annotate(
                    relevance_boost=Case(
                        *boost_cases,
                        default=Value(0.0, output_field=DecimalField(max_digits=5, decimal_places=3))
                    )
                ).order_by('-relevance_boost', 'id')  # Secondary sort by ID for consistency
                
                logger.debug(f"Applied gazetteer relevance boost using {len(boost_cases)} nearby features")
            
            return queryset
            
        except Exception as e:
            logger.warning(f"Error applying gazetteer relevance boost: {e}")
            # Return original queryset if boosting fails
            return queryset