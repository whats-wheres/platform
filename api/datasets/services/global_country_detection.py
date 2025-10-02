"""
Global Country Detection Service

Uses the Global Gazetteer dataset to detect which countries are covered 
by a dataset's bounding box.

This service queries country boundaries from the 11M+ Global Gazetteer records.
"""

import logging
from typing import List, Optional, Dict, Tuple
from django.contrib.gis.geos import Polygon, Point
from django.contrib.gis.measure import Distance
from django.db import models
from datasets.models import GlobalGazetteer

logger = logging.getLogger(__name__)


class GlobalCountryDetectionService:
    """
    Service to detect countries covered by geographic bounding boxes
    using the Global Gazetteer dataset.
    
    Uses GlobalGazetteer model which contains both UK data and 11M+ global
    gazetteer records with country boundaries.
    """
    
    def __init__(self):
        self._country_cache = {}
        
    def detect_countries_from_bbox(self, 
                                   bbox_west: float, 
                                   bbox_south: float, 
                                   bbox_east: float, 
                                   bbox_north: float) -> List[str]:
        """
        Detect countries that intersect with the given bounding box.
        
        Args:
            bbox_west: Western longitude (-180 to 180)
            bbox_south: Southern latitude (-90 to 90)
            bbox_east: Eastern longitude (-180 to 180)
            bbox_north: Northern latitude (-90 to 90)
            
        Returns:
            List of ISO 3166-1 alpha-2 country codes
        """
        if not self._is_valid_bbox(bbox_west, bbox_south, bbox_east, bbox_north):
            logger.warning(f"Invalid bbox: {bbox_west}, {bbox_south}, {bbox_east}, {bbox_north}")
            return []
            
        try:
            # Handle antimeridian crossing by querying both parts separately
            if bbox_west > bbox_east:
                # Query western part (west to 180)
                west_polygon = Polygon.from_bbox((bbox_west, bbox_south, 180, bbox_north))
                west_countries = self._find_intersecting_countries(west_polygon)
                
                # Query eastern part (-180 to east)
                east_polygon = Polygon.from_bbox((-180, bbox_south, bbox_east, bbox_north))
                east_countries = self._find_intersecting_countries(east_polygon)
                
                # Union the results
                countries = list(set(west_countries + east_countries))
            else:
                # Normal case - no antimeridian crossing
                bbox_polygon = self._create_bbox_polygon(bbox_west, bbox_south, bbox_east, bbox_north)
                countries = self._find_intersecting_countries(bbox_polygon)
            
            # If no spatial matches, fall back to centroid-based detection
            if not countries:
                countries = self._detect_countries_by_centroid(bbox_west, bbox_south, bbox_east, bbox_north)
            
            logger.info(f"Detected {len(countries)} countries for bbox [{bbox_west}, {bbox_south}, {bbox_east}, {bbox_north}]: {countries}")
            return countries
            
        except Exception as e:
            logger.error(f"Error detecting countries for bbox: {e}", exc_info=True)
            return []
    
    def detect_countries_from_point(self, longitude: float, latitude: float, buffer_km: float = 50) -> List[str]:
        """
        Detect countries near a specific point.
        
        Args:
            longitude: Longitude (-180 to 180)
            latitude: Latitude (-90 to 90)
            buffer_km: Search buffer in kilometres
            
        Returns:
            List of ISO 3166-1 alpha-2 country codes
        """
        if not self._is_valid_coordinate(longitude, latitude):
            logger.warning(f"Invalid coordinates: {longitude}, {latitude}")
            return []
            
        try:
            point = Point(longitude, latitude, srid=4326)
            
            # Find countries within buffer distance using Global Gazetteer
            countries = GlobalGazetteer.objects.filter(
                feature_class='A',  # Administrative features
                feature_code__in=['PCL', 'PCLI'],  # Countries (Political entity, Independent political entity)
                country_code__isnull=False,  # Ensure it's global data
                coordinates__distance_lte=(point, Distance(km=buffer_km))
            ).values_list('country_code', flat=True).distinct()
            
            result = list(countries)
            logger.info(f"Detected {len(result)} countries for point [{longitude}, {latitude}]: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Error detecting countries for point: {e}", exc_info=True)
            return []
    
    def get_country_info(self, country_code: str) -> Optional[Dict]:
        """
        Get detailed information about a country from the Global Gazetteer.
        
        Args:
            country_code: ISO 3166-1 alpha-2 country code
            
        Returns:
            Dictionary with country information or None
        """
        try:
            country = GlobalGazetteer.objects.filter(
                feature_class='A',
                feature_code__in=['PCL', 'PCLI'], 
                country_code=country_code.upper()
            ).first()
            
            if country:
                return {
                    'country_code': country.country_code,
                    'country_name': country.country_name,
                    'name': country.name,
                    'coordinates': [country.coordinates.x, country.coordinates.y] if country.coordinates else None,
                    'bbox': country.bbox,
                    'confidence_score': country.confidence_score
                }
            return None
            
        except Exception as e:
            logger.error(f"Error getting country info for {country_code}: {e}")
            return None
    
    def _is_valid_bbox(self, west: float, south: float, east: float, north: float) -> bool:
        """Validate bounding box coordinates."""
        return (
            -180 <= west <= 180 and
            -180 <= east <= 180 and
            -90 <= south <= 90 and
            -90 <= north <= 90 and
            west <= east and
            south <= north
        )
    
    def _is_valid_coordinate(self, longitude: float, latitude: float) -> bool:
        """Validate coordinate pair."""
        return -180 <= longitude <= 180 and -90 <= latitude <= 90
    
    def _create_bbox_polygon(self, west: float, south: float, east: float, north: float) -> Polygon:
        """Create a polygon from bounding box coordinates, handling antimeridian crossing."""
        # Handle antimeridian crossing
        if west > east:
            # Bbox crosses the antimeridian (e.g., west=170, east=-170)
            # Create two polygons and union them for complete coverage
            logger.info(f"Antimeridian crossing detected in bbox: {west}, {south}, {east}, {north}")
            
            # Create western polygon (west to 180)
            west_polygon = Polygon.from_bbox((west, south, 180, north))
            
            # Create eastern polygon (-180 to east) 
            east_polygon = Polygon.from_bbox((-180, south, east, north))
            
            # Return union of both polygons for complete coverage
            return west_polygon.union(east_polygon)
        
        return Polygon.from_bbox((west, south, east, north))
    
    def _find_intersecting_countries(self, bbox_polygon: Polygon) -> List[str]:
        """
        Find countries that intersect with the bounding box polygon using Global Gazetteer data.
        """
        try:
            # First try to find country-level administrative features
            countries = GlobalGazetteer.objects.filter(
                feature_class='A',  # Administrative features  
                feature_code__in=['PCL', 'PCLI'],  # Countries
                country_code__isnull=False,  # Ensure it's global data
                coordinates__within=bbox_polygon  # Point-in-polygon check
            ).values_list('country_code', flat=True).distinct()
            
            result = list(countries)
            
            # If no country-level features found, fallback to any gazetteer points within bbox
            # This handles cases where feature_class/feature_code are NULL but we have city/place data
            if not result:
                logger.debug("No country-level features found, trying fallback to gazetteer points")
                countries = GlobalGazetteer.objects.filter(
                    country_code__isnull=False,  # Must have country code
                    coordinates__within=bbox_polygon  # Point-in-polygon check
                ).values_list('country_code', flat=True).distinct()
                result = list(countries)
            
            # If still no results, try with a buffer for edge cases
            if not result:
                buffered_bbox = bbox_polygon.buffer(0.1)  # ~11km buffer at equator
                countries = GlobalGazetteer.objects.filter(
                    country_code__isnull=False,
                    coordinates__within=buffered_bbox
                ).values_list('country_code', flat=True).distinct()
                result = list(countries)
            
            return result
            
        except Exception as e:
            logger.error(f"Error in spatial query: {e}")
            return []
    
    def _detect_countries_by_centroid(self, west: float, south: float, east: float, north: float) -> List[str]:
        """
        Fallback method: detect countries by checking the centroid of the bounding box.
        """
        try:
            # Calculate centroid
            center_lon = (west + east) / 2
            center_lat = (south + north) / 2
            
            # Handle antimeridian crossing for centroid
            if west > east:
                center_lon = (west + east + 360) / 2
                if center_lon > 180:
                    center_lon -= 360
            
            # Find nearest countries to centroid
            point = Point(center_lon, center_lat, srid=4326)
            
            # Calculate reasonable search buffer based on bbox size
            bbox_width = abs(east - west) if east > west else abs(east - west + 360)
            bbox_height = abs(north - south)
            buffer_km = max(100, min(2000, (bbox_width + bbox_height) * 111))  # ~111 km per degree
            
            countries = GlobalGazetteer.objects.filter(
                feature_class='A',
                feature_code__in=['PCL', 'PCLI'], 
                country_code__isnull=False,
                coordinates__distance_lte=(point, Distance(km=buffer_km))
            ).values_list('country_code', flat=True).distinct()
            
            return list(countries)
            
        except Exception as e:
            logger.error(f"Error in centroid-based detection: {e}")
            return []
    
    def get_available_countries(self) -> List[Dict]:
        """
        Get list of all countries available in the Global Gazetteer.
        
        Returns:
            List of dictionaries with country_code and country_name
        """
        try:
            countries = GlobalGazetteer.objects.filter(
                feature_class='A',
                feature_code__in=['PCL', 'PCLI'],
                country_code__isnull=False,
                country_name__isnull=False
            ).values('country_code', 'country_name').distinct().order_by('country_name')
            
            return list(countries)
            
        except Exception as e:
            logger.error(f"Error getting available countries: {e}")
            return []


# Singleton instance
_country_detection_service = None

def get_country_detection_service() -> GlobalCountryDetectionService:
    """Get singleton instance of GlobalCountryDetectionService."""
    global _country_detection_service
    if _country_detection_service is None:
        _country_detection_service = GlobalCountryDetectionService()
    return _country_detection_service