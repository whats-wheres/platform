"""
Shared validation utilities for geocoding configuration.

This module provides common validation functions to avoid duplication
between settings.py and apps.py validation code.
"""

from urllib.parse import urlparse


def validate_geocoding_settings_data(settings_dict):
    """
    Validate geocoding configuration settings from a dictionary.
    
    Args:
        settings_dict: Dictionary containing geocoding settings
        
    Raises:
        ValueError: If any setting is invalid
    """
    # Extract settings with defaults
    cache_ttl = settings_dict.get('GEOCODING_CACHE_TTL_DAYS', 30)
    min_confidence = settings_dict.get('GEOCODING_MIN_CONFIDENCE', 0.7)
    request_timeout = settings_dict.get('GEOCODING_REQUEST_TIMEOUT', 10)
    request_interval = settings_dict.get('NOMINATIM_REQUEST_INTERVAL', 1.0)
    max_retries = settings_dict.get('GEOCODING_MAX_RETRIES', 3)
    nominatim_base_url = settings_dict.get('NOMINATIM_BASE_URL', 'https://nominatim.openstreetmap.org')
    
    # Validate cache TTL
    if cache_ttl <= 0 or cache_ttl > 365:
        raise ValueError(
            f"GEOCODING_CACHE_TTL_DAYS must be between 1 and 365 days, "
            f"got {cache_ttl}"
        )
    
    # Validate confidence score
    if not (0.0 <= min_confidence <= 1.0):
        raise ValueError(
            f"GEOCODING_MIN_CONFIDENCE must be between 0.0 and 1.0, "
            f"got {min_confidence}"
        )
    
    # Validate request timeout
    if request_timeout <= 0 or request_timeout > 60:
        raise ValueError(
            f"GEOCODING_REQUEST_TIMEOUT must be between 1 and 60 seconds, "
            f"got {request_timeout}"
        )
    
    # Validate request interval
    if request_interval < 0.1 or request_interval > 10.0:
        raise ValueError(
            f"NOMINATIM_REQUEST_INTERVAL must be between 0.1 and 10.0 seconds, "
            f"got {request_interval}"
        )
    
    # Validate max retries
    if max_retries < 0 or max_retries > 10:
        raise ValueError(
            f"GEOCODING_MAX_RETRIES must be between 0 and 10, "
            f"got {max_retries}"
        )
    
    # Validate Nominatim base URL format
    if nominatim_base_url:
        try:
            parsed_url = urlparse(nominatim_base_url)
            if not parsed_url.scheme or not parsed_url.netloc:
                raise ValueError(
                    f"NOMINATIM_BASE_URL must be a valid URL, "
                    f"got '{nominatim_base_url}'"
                )
            if parsed_url.scheme not in ['http', 'https']:
                raise ValueError(
                    f"NOMINATIM_BASE_URL must use http or https scheme, "
                    f"got '{parsed_url.scheme}'"
                )
        except Exception as e:
            raise ValueError(
                f"Invalid NOMINATIM_BASE_URL format: {e}"
            )


def validate_geocoding_settings_from_module(settings_module):
    """
    Validate geocoding settings from a Django settings module.
    
    Args:
        settings_module: Django settings module or object
        
    Raises:
        ValueError: If any setting is invalid
    """
    settings_dict = {}
    
    # Extract all geocoding-related settings
    geocoding_attrs = [
        'GEOCODING_CACHE_TTL_DAYS',
        'GEOCODING_MIN_CONFIDENCE', 
        'GEOCODING_REQUEST_TIMEOUT',
        'NOMINATIM_REQUEST_INTERVAL',
        'GEOCODING_MAX_RETRIES',
        'NOMINATIM_BASE_URL'
    ]
    
    for attr in geocoding_attrs:
        if hasattr(settings_module, attr):
            settings_dict[attr] = getattr(settings_module, attr)
    
    validate_geocoding_settings_data(settings_dict)


def validate_bbox(bbox_str):
    """
    Validate and parse bounding box coordinates.
    
    Args:
        bbox_str: Bounding box string in format "west,south,east,north"
        
    Returns:
        tuple: (west, south, east, north) as floats, or None if invalid
        
    Raises:
        ValueError: If bbox format is invalid
    """
    if not bbox_str or not isinstance(bbox_str, str):
        return None
    
    # Handle undefined values from frontend
    if 'undefined' in bbox_str.lower():
        return None
    
    try:
        coords = [float(coord.strip()) for coord in bbox_str.split(',')]
        
        if len(coords) != 4:
            raise ValueError(f"Bounding box must have exactly 4 coordinates, got {len(coords)}")
        
        west, south, east, north = coords
        
        # Validate coordinate ranges
        if not (-180 <= west <= 180) or not (-180 <= east <= 180):
            raise ValueError(f"Longitude values must be between -180 and 180, got west={west}, east={east}")
        
        if not (-90 <= south <= 90) or not (-90 <= north <= 90):
            raise ValueError(f"Latitude values must be between -90 and 90, got south={south}, north={north}")
        
        # Validate logical relationships
        if west > east:
            raise ValueError(f"West longitude ({west}) cannot be greater than east longitude ({east})")
        
        if south > north:
            raise ValueError(f"South latitude ({south}) cannot be greater than north latitude ({north})")
        
        # Check for reasonable bounding box size (prevent extremely large boxes)
        width = east - west
        height = north - south
        
        if width > 360 or height > 180:
            raise ValueError(f"Bounding box too large: width={width}, height={height}")
        
        # Check for reasonable minimum size (prevent point-like boxes)
        if width < 0.0001 or height < 0.0001:
            raise ValueError(f"Bounding box too small: width={width}, height={height}")
        
        return west, south, east, north
        
    except ValueError as e:
        # Re-raise ValueError with context, but don't expose 'undefined' errors to user
        if 'undefined' in str(e).lower():
            return None
        raise ValueError(f"Invalid bounding box '{bbox_str}': {e}")
    except Exception as e:
        raise ValueError(f"Failed to parse bounding box '{bbox_str}': {e}")


def validate_coordinates(lat, lon):
    """
    Validate latitude and longitude coordinates.
    
    Args:
        lat: Latitude coordinate
        lon: Longitude coordinate
        
    Returns:
        tuple: (lat, lon) as floats, or None if invalid
        
    Raises:
        ValueError: If coordinates are invalid
    """
    # Handle undefined values from frontend
    if lat is None or lon is None:
        return None
    
    if isinstance(lat, str) and 'undefined' in lat.lower():
        return None
    
    if isinstance(lon, str) and 'undefined' in lon.lower():
        return None
    
    try:
        lat_float = float(lat)
        lon_float = float(lon)
        
        if not (-90 <= lat_float <= 90):
            raise ValueError(f"Latitude must be between -90 and 90, got {lat_float}")
        
        if not (-180 <= lon_float <= 180):
            raise ValueError(f"Longitude must be between -180 and 180, got {lon_float}")
        
        return lat_float, lon_float
        
    except ValueError as e:
        # Re-raise ValueError with context, but don't expose 'undefined' errors to user
        if 'undefined' in str(e).lower():
            return None
        raise ValueError(f"Invalid coordinates lat={lat}, lon={lon}: {e}")
    except Exception as e:
        raise ValueError(f"Failed to parse coordinates lat={lat}, lon={lon}: {e}")