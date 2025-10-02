import django_filters
<<<<<<< HEAD
from django.contrib.gis.geos import Polygon
from .models import Dataset, DataSource
=======
import logging
from django.contrib.gis.geos import Polygon, Point
from django.db import models
from .models.normalized_schema import Dataset
from core.models import DataSource
from .services.location_search import LocationSearchService
from .services.global_country_detection import GlobalCountryDetectionService
from .utils.search_helpers import apply_metric_dwithin

# Module-level cached instances for performance
_location_service_instance = None
_country_service_instance = None

def get_location_service():
    """Get cached LocationSearchService instance"""
    global _location_service_instance
    if _location_service_instance is None:
        _location_service_instance = LocationSearchService()
    return _location_service_instance

def get_country_service():
    """Get cached GlobalCountryDetectionService instance"""
    global _country_service_instance
    if _country_service_instance is None:
        _country_service_instance = GlobalCountryDetectionService()
    return _country_service_instance
>>>>>>> origin/main

class DatasetFilter(django_filters.FilterSet):
    """Advanced filtering for datasets"""
    
    # Text filters
    title = django_filters.CharFilter(lookup_expr='icontains')
    description = django_filters.CharFilter(lookup_expr='icontains')
    keywords = django_filters.CharFilter(method='filter_keywords')
    
    # Source filters
    data_source = django_filters.ModelChoiceFilter(queryset=DataSource.objects.all())
    data_source_type = django_filters.CharFilter(field_name='data_source__source_type')
    
    # Format filters
<<<<<<< HEAD
    format = django_filters.CharFilter(lookup_expr='iexact')
=======
>>>>>>> origin/main
    formats = django_filters.CharFilter(method='filter_formats')
    
    # Temporal filters
    temporal_start_after = django_filters.DateTimeFilter(field_name='temporal_start', lookup_expr='gte')
    temporal_start_before = django_filters.DateTimeFilter(field_name='temporal_start', lookup_expr='lte')
    temporal_end_after = django_filters.DateTimeFilter(field_name='temporal_end', lookup_expr='gte')
    temporal_end_before = django_filters.DateTimeFilter(field_name='temporal_end', lookup_expr='lte')
    
    # Date range filter - datasets that overlap with the given range
    date_range_start = django_filters.DateTimeFilter(method='filter_date_range_start')
    date_range_end = django_filters.DateTimeFilter(method='filter_date_range_end')
    
    # File size filters
    file_size_min = django_filters.NumberFilter(field_name='file_size', lookup_expr='gte')
    file_size_max = django_filters.NumberFilter(field_name='file_size', lookup_expr='lte')
    
    # Spatial extent filters (bounding box)
    bbox_intersects = django_filters.CharFilter(method='filter_bbox_intersects')
    
<<<<<<< HEAD
=======
    # Location filters
    country = django_filters.CharFilter(method='filter_country')
    location = django_filters.CharFilter(method='filter_location')
    
    # New filters for normalized schema
    classification_scheme = django_filters.CharFilter(method='filter_classification_scheme')
    classification_code = django_filters.CharFilter(method='filter_classification_code')
    access_method = django_filters.CharFilter(method='filter_access_method')
    has_geometry = django_filters.BooleanFilter(method='filter_has_geometry')
    
    # Quality filters
    quality_completeness_min = django_filters.NumberFilter(method='filter_quality_completeness')
    quality_accuracy_min = django_filters.NumberFilter(method='filter_quality_accuracy')
    quality_currentness_min = django_filters.NumberFilter(method='filter_quality_currentness')
    
    # Usage filters
    min_view_count = django_filters.NumberFilter(method='filter_min_view_count')
    min_download_count = django_filters.NumberFilter(method='filter_min_download_count')
    
>>>>>>> origin/main
    class Meta:
        model = Dataset
        fields = {
            'is_public': ['exact'],
<<<<<<< HEAD
            'is_available': ['exact'],
=======
            'is_active': ['exact'],
>>>>>>> origin/main
            'created_at': ['gte', 'lte'],
            'updated_at': ['gte', 'lte'],
        }
    
    def filter_keywords(self, queryset, name, value):
<<<<<<< HEAD
        """Filter by keywords (case-insensitive, partial match)"""
        keywords = [kw.strip() for kw in value.split(',')]
        for keyword in keywords:
            queryset = queryset.filter(keywords__icontains=keyword)
        return queryset
    
    def filter_formats(self, queryset, name, value):
        """Filter by multiple formats"""
        formats = [fmt.strip() for fmt in value.split(',')]
        return queryset.filter(format__in=formats)
=======
        """Filter by keywords using classification system (case-insensitive, partial match)"""
        keywords = [kw.strip() for kw in value.split(',')]
        for keyword in keywords:
            queryset = queryset.filter(
                classification_links__classification__label__icontains=keyword
            ).distinct()
        return queryset
    
    def filter_formats(self, queryset, name, value):
        """Filter by multiple formats using endpoints relationship"""
        formats = [fmt.strip() for fmt in value.split(',')]
        return queryset.filter(
            endpoints__formats_available__overlap=formats
        ).distinct()
>>>>>>> origin/main
    
    def filter_date_range_start(self, queryset, name, value):
        """Filter datasets that have data after this date"""
        # Dataset overlaps if its end is after the range start (or end is null)
        return queryset.filter(
            models.Q(temporal_end__gte=value) | models.Q(temporal_end__isnull=True)
        )
    
    def filter_date_range_end(self, queryset, name, value):
        """Filter datasets that have data before this date"""
        # Dataset overlaps if its start is before the range end (or start is null)
        return queryset.filter(
            models.Q(temporal_start__lte=value) | models.Q(temporal_start__isnull=True)
        )
    
    def filter_bbox_intersects(self, queryset, name, value):
<<<<<<< HEAD
        """Filter datasets that intersect with the given bounding box"""
        try:
            west, south, east, north = map(float, value.split(','))
            
            # Filter using bounding box fields for performance
            return queryset.filter(
                bbox_west__lte=east,
                bbox_east__gte=west,
                bbox_south__lte=north,
                bbox_north__gte=south
            )
=======
        """Filter datasets that intersect with the given bounding box using coverage relationship"""
        try:
            from django.contrib.gis.geos import Polygon
            
            west, south, east, north = map(float, value.split(','))
            bbox_polygon = Polygon.from_bbox((west, south, east, north))
            
            # Use coverage geometry for spatial filtering
            return queryset.filter(
                coverage__geometry__intersects=bbox_polygon
            ).distinct()
            
        except (ValueError, TypeError):
            return queryset
    
    def filter_country(self, queryset, name, value):
        """Filter datasets by country codes using country_links relationship"""
        if not value or not value.strip():
            logging.warning("Empty country filter value provided")
            return queryset
        
        try:
            # Use cached country service for better performance
            country_service = get_country_service()
            
            # Parse comma-separated country codes and uppercase them once
            country_inputs = [c.strip().upper() for c in value.split(',') if c.strip()]
            resolved_countries = []
            
            for country_input in country_inputs:
                # Call GlobalCountryDetectionService directly for optimal performance
                country_info = country_service.get_country_info(country_input)
                if country_info and 'iso3' in country_info:
                    resolved_countries.append(country_info['iso3'])
                else:
                    logging.warning(f"Could not resolve country code: {country_input}")
            
            # Short-circuit if no countries resolved
            if not resolved_countries:
                logging.warning(f"No valid country codes found in: {value}")
                return queryset.none()
            
            # Filter using country_links relationship
            return queryset.filter(
                country_links__country__code__in=resolved_countries
            ).distinct()
            
        except Exception as e:
            logging.error(f"Error filtering by country '{value}': {e}")
            return queryset
    
    def _is_float(self, s):
        """Helper to check if a string can be parsed as float"""
        try:
            float(s)
            return True
        except (ValueError, TypeError):
            return False

    def filter_location(self, queryset, name, value):
        """Filter datasets by location using coordinates or place name"""
        if not value or not value.strip():
            logging.warning("Empty location filter value provided")
            return queryset
        
        try:
            # Use cached location service for better performance
            location_service = get_location_service()
            
            # Parse value - support formats: "lat,lon,radius", "place_name", "place_name,radius"
            parts = [p.strip() for p in value.split(',')]
            
            if len(parts) >= 2:
                # Improved parsing logic: check if both first two tokens are floats
                if self._is_float(parts[0]) and self._is_float(parts[1]):
                    # Coordinate mode: "lat,lon" or "lat,lon,radius"
                    try:
                        lat = float(parts[0])
                        lon = float(parts[1])
                        radius = float(parts[2]) if len(parts) > 2 and self._is_float(parts[2]) else 10  # Default 10km
                        
                        # Validate coordinates
                        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
                            raise ValueError("Invalid coordinate ranges")
                        
                        # Create spatial point and apply buffer using proper metric CRS transformation
                        point = Point(lon, lat, srid=4326)
                        radius_metres = radius * 1000  # Convert km to metres
                        return apply_metric_dwithin(
                            queryset, 
                            'coverage__geometry', 
                            point, 
                            radius_metres,
                            annotation_field='_filter_geom_3857'
                        )
                        
                    except ValueError as e:
                        logging.warning(f"Invalid coordinate format in '{value}': {e}")
                        return queryset
                
                elif self._is_float(parts[1]):
                    # (place, radius) mode: "place_name,radius"
                    place_name = parts[0]
                    try:
                        radius = float(parts[1])
                    except ValueError:
                        logging.warning(f"Invalid radius in '{value}', using default")
                        radius = None
                else:
                    # Invalid format like "London,UK" - log warning and return unchanged queryset
                    logging.warning(f"Invalid location format '{value}' - expected coordinates or place name with radius")
                    return queryset
                    
            else:
                # Single value - treat as place name with default radius
                place_name = parts[0]
                radius = None
            
            # Resolve place name and apply spatial filter
            location = location_service.resolve_place(place_name)
            if not location:
                logging.warning(f"Could not resolve location: {place_name}")
                return queryset
            
            # Use provided radius or location-appropriate default
            search_radius = radius if radius is not None else location['buffer_km']
            
            # Apply spatial filter using proper metric CRS transformation
            point = Point(location['lon'], location['lat'], srid=4326)
            search_radius_metres = search_radius * 1000  # Convert km to metres
            return apply_metric_dwithin(
                queryset, 
                'coverage__geometry', 
                point, 
                search_radius_metres,
                annotation_field='_filter_place_geom_3857'
            )
            
        except Exception as e:
            logging.error(f"Error filtering by location '{value}': {e}")
            return queryset
    
    # New filter methods for normalized schema
    def filter_classification_scheme(self, queryset, name, value):
        """Filter by classification scheme (iso19115, inspire, theme, tag)"""
        return queryset.filter(
            classification_links__classification__scheme=value
        ).distinct()
    
    def filter_classification_code(self, queryset, name, value):
        """Filter by specific classification codes"""
        codes = [code.strip() for code in value.split(',')]
        return queryset.filter(
            classification_links__classification__code__in=codes
        ).distinct()
    
    def filter_access_method(self, queryset, name, value):
        """Filter by available access methods using endpoints relationship"""
        methods = [method.strip() for method in value.split(',')]
        return queryset.filter(
            endpoints__method__in=methods
        ).distinct()
    
    def filter_has_geometry(self, queryset, name, value):
        """Filter datasets with spatial coverage"""
        # Handle boolean value directly
        if isinstance(value, bool):
            has_geometry = value
        else:
            # Handle string representations
            has_geometry = str(value).lower() in ('true', '1', 'yes')
        
        if has_geometry:
            return queryset.filter(coverage__geometry__isnull=False).distinct()
        else:
            return queryset.filter(coverage__geometry__isnull=True).distinct()
    
    def filter_quality_completeness(self, queryset, name, value):
        """Filter by quality completeness"""
        try:
            quality_value = float(value)
            return queryset.filter(quality_completeness__gte=quality_value)
        except (ValueError, TypeError):
            return queryset
    
    def filter_quality_accuracy(self, queryset, name, value):
        """Filter by quality accuracy"""
        try:
            quality_value = float(value)
            return queryset.filter(quality_accuracy__gte=quality_value)
        except (ValueError, TypeError):
            return queryset
    
    def filter_quality_currentness(self, queryset, name, value):
        """Filter by quality currentness"""
        try:
            quality_value = float(value)
            return queryset.filter(quality_currentness__gte=quality_value)
        except (ValueError, TypeError):
            return queryset
    
    def filter_min_view_count(self, queryset, name, value):
        """Filter by minimum view count using usage relationship"""
        try:
            min_views = int(value)
            return queryset.filter(usage__view_count__gte=min_views).distinct()
        except (ValueError, TypeError):
            return queryset
    
    def filter_min_download_count(self, queryset, name, value):
        """Filter by minimum download count using usage relationship"""
        try:
            min_downloads = int(value)
            return queryset.filter(usage__download_count__gte=min_downloads).distinct()
>>>>>>> origin/main
        except (ValueError, TypeError):
            return queryset