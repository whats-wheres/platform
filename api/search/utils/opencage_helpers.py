"""
Utility functions for OpenCage-specific geocoding operations.

This module provides helper functions for OpenCage API operations including
API key validation, result processing, error handling, configuration management,
testing utilities, and performance monitoring.
"""

import time
import logging
from typing import Dict, Any, Optional, List, Tuple
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)


# =============================================================================
# API Key Validation Utilities
# =============================================================================

def validate_opencage_api_key(api_key: Optional[str] = None) -> Tuple[bool, str]:
    """
    Check API key format and test with simple query.
    
    Args:
        api_key: API key to validate, or None to use settings
        
    Returns:
        Tuple of (is_valid, message)
    """
    if api_key is None:
        api_key = getattr(settings, 'OPENCAGE_API_KEY', None)
    
    if not api_key:
        return False, "No API key provided"
    
    if not isinstance(api_key, str):
        return False, "API key must be a string"
    
    if len(api_key) < 20:
        return False, "API key appears too short (expected at least 20 characters)"
    
    # Test with simple query if health check is enabled
    if getattr(settings, 'OPENCAGE_HEALTH_CHECK_ENABLED', False):
        try:
            from opencage.geocoder import OpenCageGeocode
            client = OpenCageGeocode(api_key)
            result = client.geocode('London', limit=1, no_record=1)
            
            if result and len(result) > 0:
                return True, "API key is valid and functional"
            else:
                return False, "API key valid but returned no results for test query"
                
        except Exception as e:
            return False, f"API key validation failed: {e}"
    else:
        # Skip live API call if health check is disabled
        return True, "API key format appears valid (live test skipped)"


def get_opencage_quota_info(api_key: Optional[str] = None) -> Dict[str, Any]:
    """
    Retrieve remaining quota information from API.
    
    Args:
        api_key: API key to check, or None to use settings
        
    Returns:
        Dictionary with quota information or error details
    """
    if api_key is None:
        api_key = getattr(settings, 'OPENCAGE_API_KEY', None)
    
    if not api_key:
        return {'error': 'No API key configured'}
    
    # Only make API calls if health check is enabled
    if not getattr(settings, 'OPENCAGE_HEALTH_CHECK_ENABLED', False):
        return {'error': 'Quota check disabled (OPENCAGE_HEALTH_CHECK_ENABLED=False)'}
    
    try:
        from opencage.geocoder import OpenCageGeocode
        client = OpenCageGeocode(api_key)
        
        # Make a test request to get rate limit headers
        result = client.geocode('London', limit=1, no_record=1)
        
        # Extract quota information from last response headers
        resp = getattr(client, 'last_response', None)
        if resp and hasattr(resp, 'headers'):
            remaining = resp.headers.get('X-RateLimit-Remaining')
            reset = resp.headers.get('X-RateLimit-Reset')
            limit = resp.headers.get('X-RateLimit-Limit')
            
            return {
                'requests_remaining': int(remaining) if remaining else None,
                'requests_reset': int(reset) if reset else None,
                'daily_limit': int(limit) if limit else None,
                'success': True
            }
        else:
            return {
                'error': 'Unable to retrieve quota information from response headers',
                'success': False
            }
            
    except Exception as e:
        logger.error(f"Failed to get OpenCage quota info: {e}")
        return {
            'error': str(e),
            'success': False
        }


def is_opencage_available() -> bool:
    """
    Test if OpenCage service is accessible.
    
    Returns:
        True if service is available, False otherwise
    """
    cache_key = 'opencage_availability_check'
    cached_result = cache.get(cache_key)
    
    if cached_result is not None:
        return cached_result
    
    try:
        api_key = getattr(settings, 'OPENCAGE_API_KEY', None)
        if not api_key:
            cache.set(cache_key, False, 60)  # Cache for 1 minute
            return False
        
        # Only make API calls if health check is enabled
        if not getattr(settings, 'OPENCAGE_HEALTH_CHECK_ENABLED', False):
            # Return True for format-valid API key without live test
            available = len(api_key) >= 20
            cache.set(cache_key, available, 3600)  # Cache for 1 hour when skipping API test
            return available
        
        from opencage.geocoder import OpenCageGeocode
        client = OpenCageGeocode(api_key)
        result = client.geocode('London', limit=1, no_record=1)
        
        available = bool(result and len(result) > 0)
        cache.set(cache_key, available, 300)  # Cache for 5 minutes
        return available
        
    except Exception as e:
        logger.warning(f"OpenCage availability check failed: {e}")
        cache.set(cache_key, False, 60)  # Cache failure for 1 minute
        return False


# =============================================================================
# Result Processing Utilities
# =============================================================================

def normalize_opencage_confidence(opencage_confidence: int) -> float:
    """
    Convert OpenCage confidence (0-10) to standard (0.0-1.0).
    
    Args:
        opencage_confidence: OpenCage confidence score (0-10)
        
    Returns:
        Normalized confidence score (0.0-1.0)
    """
    if not isinstance(opencage_confidence, (int, float)):
        return 0.5  # Default confidence
    
    # Clamp to valid range
    clamped = max(0, min(10, opencage_confidence))
    
    # Convert to 0.0-1.0 scale
    normalized = clamped / 10.0
    
    return round(normalized, 3)


def extract_opencage_hierarchy(components: Dict[str, Any]) -> Dict[str, str]:
    """
    Parse OpenCage address components into admin hierarchy.
    
    Args:
        components: OpenCage address components dictionary
        
    Returns:
        Standardized admin hierarchy dictionary
    """
    hierarchy = {}
    
    # OpenCage administrative level mappings (comprehensive version)
    # Level 1: Country subdivisions (states, provinces, regions)
    level_1_fields = [
        'state', 'province', 'region', 'state_district',
        'administrative_area_level_1'
    ]
    
    # Level 2: Counties, districts, metropolitan areas  
    level_2_fields = [
        'county', 'district', 'administrative_area_level_2',
        'city_district', 'municipality'
    ]
    
    # Level 3: Cities, towns, villages
    level_3_fields = [
        'city', 'town', 'village', 'municipality',
        'administrative_area_level_3', 'suburb', 'neighbourhood'
    ]
    
    # Level 4: Neighborhoods, quarters, local areas
    level_4_fields = [
        'neighbourhood', 'neighborhood', 'quarter', 'suburb',
        'administrative_area_level_4', 'district'
    ]
    
    # Extract hierarchy levels
    for level, fields in [
        ('level_1', level_1_fields),
        ('level_2', level_2_fields), 
        ('level_3', level_3_fields),
        ('level_4', level_4_fields)
    ]:
        for field in fields:
            if field in components and components[field]:
                hierarchy[level] = components[field]
                break
    
    # Add special address components (comprehensive version)
    address_mappings = {
        'postal_code': ['postcode', 'postal_code', 'zipcode'],
        'street': ['road', 'street', 'pedestrian', 'footway'],
        'house_number': ['house_number']
    }
    
    for hierarchy_key, component_keys in address_mappings.items():
        for component_key in component_keys:
            if component_key in components and components[component_key]:
                hierarchy[hierarchy_key] = components[component_key]
                break
    
    return hierarchy


def calculate_opencage_buffer(components: Dict[str, Any], annotations: Dict[str, Any], confidence: float) -> float:
    """
    Determine buffer size based on OpenCage place type and confidence.
    
    Args:
        components: OpenCage address components
        annotations: OpenCage annotations with metadata
        confidence: Normalized confidence score (0.0-1.0)
        
    Returns:
        Buffer size in kilometers
    """
    # Base buffer sizes by place type
    buffer_map = {
        'address': 0.5,
        'postcode': 2.0,
        'city': 20.0,
        'town': 10.0,
        'village': 5.0,
        'county': 40.0,
        'state': 80.0,
        'country': 200.0
    }
    
    # Determine place type from components
    if components.get('house_number') and components.get('road'):
        place_type = 'address'
    elif components.get('postcode'):
        place_type = 'postcode'
    elif components.get('city'):
        place_type = 'city'
    elif components.get('town'):
        place_type = 'town'
    elif components.get('village'):
        place_type = 'village'
    elif components.get('county'):
        place_type = 'county'
    elif components.get('state') or components.get('province'):
        place_type = 'state'
    elif components.get('country'):
        place_type = 'country'
    else:
        place_type = 'city'  # Default
    
    base_buffer = buffer_map.get(place_type, 10.0)
    
    # Adjust based on confidence
    if confidence >= 0.9:
        return round(base_buffer * 0.8, 1)  # High confidence - smaller buffer
    elif confidence <= 0.5:
        return round(base_buffer * 1.3, 1)  # Low confidence - larger buffer
    else:
        return base_buffer


# =============================================================================
# Error Handling Utilities
# =============================================================================

def handle_opencage_error(error: Exception) -> Dict[str, Any]:
    """
    Standardized error handling for different OpenCage error types.
    
    Args:
        error: Exception from OpenCage API
        
    Returns:
        Error information dictionary
    """
    from opencage.geocoder import RateLimitExceededError, InvalidInputError
    
    error_info = {
        'error_type': type(error).__name__,
        'message': str(error),
        'should_retry': False,
        'retry_delay': 0
    }
    
    if isinstance(error, RateLimitExceededError):
        error_info.update({
            'should_retry': True,
            'retry_delay': 60,  # Wait 1 minute for rate limit
            'category': 'rate_limit'
        })
    elif isinstance(error, InvalidInputError):
        error_info.update({
            'should_retry': False,
            'category': 'invalid_input'
        })
    elif 'timeout' in str(error).lower():
        error_info.update({
            'should_retry': True,
            'retry_delay': 5,  # Wait 5 seconds for timeout
            'category': 'timeout'
        })
    elif 'network' in str(error).lower() or 'connection' in str(error).lower():
        error_info.update({
            'should_retry': True,
            'retry_delay': 10,  # Wait 10 seconds for network issues
            'category': 'network'
        })
    else:
        error_info.update({
            'category': 'unknown'
        })
    
    return error_info


def should_retry_opencage_request(error: Exception, attempt_number: int, max_retries: int) -> bool:
    """
    Determine if a failed request should be retried.
    
    Args:
        error: Exception that occurred
        attempt_number: Current attempt number (1-based)
        max_retries: Maximum number of retries allowed
        
    Returns:
        True if request should be retried
    """
    if attempt_number >= max_retries:
        return False
    
    error_info = handle_opencage_error(error)
    return error_info['should_retry']


def get_opencage_retry_delay(error: Exception, attempt_number: int) -> float:
    """
    Calculate appropriate retry delay based on error type.
    
    Args:
        error: Exception that occurred
        attempt_number: Current attempt number (1-based)
        
    Returns:
        Delay in seconds before retry
    """
    error_info = handle_opencage_error(error)
    base_delay = error_info['retry_delay']
    
    # Exponential backoff for some error types
    if error_info['category'] in ['network', 'timeout']:
        return base_delay * (2 ** (attempt_number - 1))
    else:
        return base_delay


# =============================================================================
# Configuration Utilities
# =============================================================================

def get_opencage_config() -> Dict[str, Any]:
    """
    Centralized configuration retrieval with validation.
    
    Returns:
        OpenCage configuration dictionary
    """
    config = {
        'api_key': getattr(settings, 'OPENCAGE_API_KEY', None),
        # Note: base_url not supported by official OpenCage client
        'request_interval': getattr(settings, 'OPENCAGE_REQUEST_INTERVAL', 1.0),
        'language': getattr(settings, 'OPENCAGE_LANGUAGE', 'en'),
        'region_bias': getattr(settings, 'OPENCAGE_REGION_BIAS', None),
        'health_check_enabled': getattr(settings, 'OPENCAGE_HEALTH_CHECK_ENABLED', False),
        'timeout': getattr(settings, 'GEOCODING_REQUEST_TIMEOUT', 10),
        'max_retries': getattr(settings, 'GEOCODING_MAX_RETRIES', 3)
    }
    
    return config


def validate_opencage_settings() -> List[str]:
    """
    Comprehensive settings validation.
    
    Returns:
        List of validation error messages (empty if all valid)
    """
    errors = []
    config = get_opencage_config()
    
    # API key validation
    if not config['api_key']:
        errors.append("OPENCAGE_API_KEY is not configured")
    elif len(config['api_key']) < 20:
        errors.append("OPENCAGE_API_KEY appears to be invalid (too short)")
    
    # Note: base_url validation removed as it's not supported by official client
    
    # Numeric validations
    if config['request_interval'] <= 0:
        errors.append("OPENCAGE_REQUEST_INTERVAL must be positive")
    
    if config['timeout'] <= 0:
        errors.append("GEOCODING_REQUEST_TIMEOUT must be positive")
    
    if config['max_retries'] < 0:
        errors.append("GEOCODING_MAX_RETRIES must be non-negative")
    
    # Language validation - use same regex as settings.py
    if config['language']:
        import re
        if not re.match(r'^[a-z]{2}(-[A-Z]{2})?$', config['language']):
            errors.append("OPENCAGE_LANGUAGE must be a language code like 'en', 'en-GB', or 'pt-BR'")
    
    return errors


def log_opencage_usage(query: str, result: Any, response_time: float):
    """
    Usage logging for monitoring and debugging.
    
    Args:
        query: Original query string
        result: Geocoding result or None
        response_time: Response time in seconds
    """
    if result:
        logger.info(
            f"OpenCage geocoding success: '{query}' -> "
            f"{result.display_name} (confidence: {result.confidence_score:.3f}, "
            f"time: {response_time:.3f}s)"
        )
    else:
        logger.warning(
            f"OpenCage geocoding failed: '{query}' (time: {response_time:.3f}s)"
        )


# =============================================================================
# Testing Utilities
# =============================================================================

def create_test_geocode_result(lat: float = 51.5074, lon: float = -0.1278) -> Dict[str, Any]:
    """
    Create mock GeocodeResult for testing.
    
    Args:
        lat: Latitude (default: London)
        lon: Longitude (default: London)
        
    Returns:
        Mock geocoding result dictionary
    """
    return {
        'lat': lat,
        'lon': lon,
        'display_name': 'London, England, United Kingdom',
        'place_type': 'city',
        'place_class': 'place',
        'confidence_score': 0.95,
        'provider_name': 'opencage',
        'importance': 0.8,
        'buffer_km': 20.0,
        'country_code': 'GB',
        'country_name': 'United Kingdom',
        'admin_hierarchy': {
            'level_1': 'England',
            'level_3': 'London'
        },
        'external_id': 'Q84'
    }


def opencage_test_queries() -> List[Dict[str, Any]]:
    """
    Predefined test queries for different scenarios.
    
    Returns:
        List of test query dictionaries
    """
    return [
        {
            'query': 'London, UK',
            'country_code': 'GB',
            'expected_type': 'city',
            'description': 'Basic city search with country'
        },
        {
            'query': '10 Downing Street, London',
            'country_code': 'GB',
            'expected_type': 'address',
            'description': 'Full address search'
        },
        {
            'query': 'SW1A 1AA',
            'country_code': 'GB',
            'expected_type': 'postcode',
            'description': 'UK postcode search'
        },
        {
            'query': 'Springfield',
            'country_code': 'US',
            'expected_type': 'city',
            'description': 'Ambiguous location (multiple matches)'
        },
        {
            'query': 'XYZ123INVALID',
            'country_code': None,
            'expected_type': None,
            'description': 'Invalid location (should fail)'
        }
    ]


def compare_provider_results(query: str, country_code: Optional[str] = None) -> Dict[str, Any]:
    """
    Compare OpenCage vs Nominatim results for analysis.
    
    Args:
        query: Search query
        country_code: Optional country code filter
        
    Returns:
        Comparison results dictionary
    """
    results = {}
    
    try:
        from search.geocoding import OpenCageProvider, NominatimProvider
        
        # Test OpenCage
        start_time = time.time()
        opencage_provider = OpenCageProvider()
        opencage_result = opencage_provider.geocode(query, country_code=country_code)
        opencage_time = time.time() - start_time
        
        results['opencage'] = {
            'result': opencage_result,
            'response_time': opencage_time,
            'success': opencage_result is not None
        }
        
        # Test Nominatim
        start_time = time.time()
        nominatim_provider = NominatimProvider()
        nominatim_result = nominatim_provider.geocode(query, country_code=country_code)
        nominatim_time = time.time() - start_time
        
        results['nominatim'] = {
            'result': nominatim_result,
            'response_time': nominatim_time,
            'success': nominatim_result is not None
        }
        
        # Compare results
        if opencage_result and nominatim_result:
            # Calculate distance between results
            from math import radians, cos, sin, asin, sqrt
            
            def haversine_distance(lat1, lon1, lat2, lon2):
                """Calculate distance between two points in kilometers"""
                R = 6371  # Earth's radius in kilometers
                
                lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
                dlat = lat2 - lat1
                dlon = lon2 - lon1
                
                a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
                c = 2 * asin(sqrt(a))
                return R * c
            
            distance = haversine_distance(
                opencage_result.lat, opencage_result.lon,
                nominatim_result.lat, nominatim_result.lon
            )
            
            results['comparison'] = {
                'distance_km': round(distance, 3),
                'confidence_diff': abs(opencage_result.confidence_score - nominatim_result.confidence_score),
                'same_country': opencage_result.country_code == nominatim_result.country_code,
                'performance_winner': 'opencage' if opencage_time < nominatim_time else 'nominatim'
            }
    
    except Exception as e:
        results['error'] = str(e)
    
    return results


# =============================================================================
# Performance Utilities
# =============================================================================

def measure_opencage_performance(queries: List[str], iterations: int = 3) -> Dict[str, Any]:
    """
    Benchmark OpenCage response times.
    
    Args:
        queries: List of test queries
        iterations: Number of iterations per query
        
    Returns:
        Performance metrics dictionary
    """
    if not is_opencage_available():
        return {'error': 'OpenCage not available'}
    
    try:
        from search.geocoding import OpenCageProvider
        provider = OpenCageProvider()
        
        results = []
        
        for query in queries:
            query_times = []
            
            for _ in range(iterations):
                start_time = time.time()
                result = provider.geocode(query)
                end_time = time.time()
                
                response_time = end_time - start_time
                query_times.append(response_time)
                
                # Small delay between iterations
                time.sleep(0.1)
            
            avg_time = sum(query_times) / len(query_times)
            min_time = min(query_times)
            max_time = max(query_times)
            
            results.append({
                'query': query,
                'avg_time': avg_time,
                'min_time': min_time,
                'max_time': max_time,
                'iterations': iterations
            })
        
        # Overall statistics
        all_times = [r['avg_time'] for r in results]
        overall_avg = sum(all_times) / len(all_times) if all_times else 0
        
        return {
            'queries': results,
            'overall_avg_time': overall_avg,
            'total_queries': len(queries),
            'total_iterations': len(queries) * iterations
        }
        
    except Exception as e:
        return {'error': str(e)}


def opencage_health_check() -> Dict[str, Any]:
    """
    Comprehensive health check with metrics.
    
    Returns:
        Health check results dictionary
    """
    health_info = {
        'timestamp': time.time(),
        'overall_status': 'unknown'
    }
    
    # Configuration check
    config_errors = validate_opencage_settings()
    health_info['configuration'] = {
        'valid': len(config_errors) == 0,
        'errors': config_errors
    }
    
    # API availability check
    health_info['api_availability'] = {
        'available': is_opencage_available()
    }
    
    # Quota check
    quota_info = get_opencage_quota_info()
    health_info['quota'] = quota_info
    
    # Performance check
    test_queries = ['London', 'New York', 'Tokyo']
    perf_info = measure_opencage_performance(test_queries, iterations=1)
    health_info['performance'] = perf_info
    
    # Determine overall status
    if (health_info['configuration']['valid'] and 
        health_info['api_availability']['available'] and
        quota_info.get('success', False)):
        health_info['overall_status'] = 'healthy'
    elif health_info['api_availability']['available']:
        health_info['overall_status'] = 'degraded'
    else:
        health_info['overall_status'] = 'unhealthy'
    
    return health_info


def optimize_opencage_requests() -> List[str]:
    """
    Request optimization suggestions.
    
    Returns:
        List of optimization suggestions
    """
    suggestions = []
    config = get_opencage_config()
    
    # Rate limiting suggestions
    if config['request_interval'] > 0.2:
        suggestions.append(
            f"Consider reducing OPENCAGE_REQUEST_INTERVAL from {config['request_interval']} "
            f"to 0.1 for better throughput (if your plan allows it)"
        )
    elif config['request_interval'] < 0.05:
        suggestions.append(
            f"OPENCAGE_REQUEST_INTERVAL ({config['request_interval']}) is very aggressive. "
            f"Monitor for rate limit errors."
        )
    
    # Caching suggestions
    cache_ttl = getattr(settings, 'GEOCODING_CACHE_TTL_DAYS', 30)
    if cache_ttl < 7:
        suggestions.append(
            f"Consider increasing GEOCODING_CACHE_TTL_DAYS from {cache_ttl} "
            f"to reduce API usage"
        )
    
    # Health check suggestions
    if not config['health_check_enabled']:
        suggestions.append(
            "Consider enabling OPENCAGE_HEALTH_CHECK_ENABLED for production monitoring"
        )
    
    # Provider order suggestions
    providers = getattr(settings, 'GEOCODING_PROVIDERS', ['nominatim'])
    if 'opencage' not in providers:
        suggestions.append(
            "Add 'opencage' to GEOCODING_PROVIDERS to enable OpenCage geocoding"
        )
    elif providers.index('opencage') > 0:
        suggestions.append(
            "Consider putting 'opencage' first in GEOCODING_PROVIDERS "
            "for better quality results"
        )
    
    return suggestions