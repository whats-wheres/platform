"""
Utilities for maintaining API backward compatibility with global gazetteer enhancements.
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger('globalgazetteer.api_compatibility')


def ensure_geocoding_response_compatibility(response_data: Dict[str, Any], 
                                          api_version: str = '1.0') -> Dict[str, Any]:
    """
    Ensure geocoding response maintains backward compatibility while supporting new fields.
    
    Args:
        response_data: Raw geocoding response data
        api_version: Client API version (affects field inclusion)
        
    Returns:
        Compatibility-ensured response dictionary
    """
    if not response_data:
        return response_data
    
    # Core fields required for backward compatibility
    core_fields = {
        'lat': response_data.get('lat'),
        'lon': response_data.get('lon'),
        'display_name': response_data.get('display_name', ''),
        'buffer_km': response_data.get('buffer_km', 5.0),
        'type': response_data.get('type', 'unknown'),
        'importance': response_data.get('importance', 0.5),
        'source': response_data.get('source', 'unknown'),
        'provider': response_data.get('provider', 'local_gazetteer')
    }
    
    # Ensure 'class' field for backward compatibility (maps to feature_class)
    feature_class = response_data.get('feature_class') or response_data.get('class')
    if feature_class:
        core_fields['class'] = feature_class
    
    # Add optional fields with validation
    optional_fields = {}
    
    # Country information - always include if available
    if response_data.get('country_code'):
        optional_fields['country_code'] = response_data['country_code']
    if response_data.get('country_name'):
        optional_fields['country_name'] = response_data['country_name']
    
    # Admin hierarchy - always include if available
    admin_hierarchy = response_data.get('admin_hierarchy', {})
    if admin_hierarchy and isinstance(admin_hierarchy, dict) and admin_hierarchy:
        optional_fields['admin_hierarchy'] = admin_hierarchy
    
    # Confidence score - always include if available
    confidence_score = response_data.get('confidence_score')
    if confidence_score is not None and 0 <= confidence_score <= 1:
        optional_fields['confidence_score'] = confidence_score
    
    # Search tier - always include if available
    search_tier = response_data.get('search_tier')
    if search_tier is not None and 1 <= search_tier <= 3:
        optional_fields['search_tier'] = search_tier
    
    # Enhanced fields - only for API v2.0+ or explicit request
    enhanced_fields = {}
    include_enhanced = (
        float(api_version.split('.')[0]) >= 2.0 if api_version else False
    ) or response_data.get('_include_all_fields', False)
    
    if include_enhanced:
        # Alternate names
        alternate_names = response_data.get('alternate_names')
        if alternate_names and isinstance(alternate_names, list) and alternate_names:
            enhanced_fields['alternate_names'] = alternate_names
        
        # Language codes
        language_codes = response_data.get('language_codes')
        if language_codes and isinstance(language_codes, list) and language_codes:
            enhanced_fields['language_codes'] = language_codes
        
        # Feature code
        feature_code = response_data.get('feature_code')
        if feature_code:
            enhanced_fields['feature_code'] = feature_code
        
        # Physical attributes
        elevation = response_data.get('elevation')
        if elevation is not None:
            enhanced_fields['elevation'] = elevation
        
        timezone = response_data.get('timezone')
        if timezone:
            enhanced_fields['timezone'] = timezone
        
        modification_date = response_data.get('modification_date')
        if modification_date:
            enhanced_fields['modification_date'] = modification_date
        
        external_id = response_data.get('external_id')
        if external_id:
            enhanced_fields['external_id'] = external_id
    
    # Log compatibility decisions for debugging
    if enhanced_fields:
        logger.debug(f"Including {len(enhanced_fields)} enhanced fields for API v{api_version}")
    
    # Combine all fields
    result = {**core_fields, **optional_fields, **enhanced_fields}
    
    # Remove None values to maintain clean API responses
    return {k: v for k, v in result.items() if v is not None}


def validate_gazetteer_fields_presence(gazetteer_obj, required_fields: Optional[list] = None) -> Dict[str, bool]:
    """
    Validate presence of gazetteer fields and return availability status.
    
    Args:
        gazetteer_obj: GlobalGazetteer model instance
        required_fields: Optional list of fields to check specifically
        
    Returns:
        Dictionary mapping field names to availability (True/False)
    """
    if required_fields is None:
        required_fields = [
            'country_code', 'country_name', 'admin_level_1', 'admin_level_2', 'admin_level_3',
            'alternate_names', 'language_codes', 'feature_class', 'feature_code',
            'search_tier', 'elevation', 'timezone', 'modification_date', 'external_id', 
            'confidence_score'
        ]
    
    field_status = {}
    for field in required_fields:
        value = getattr(gazetteer_obj, field, None)
        # Consider field present if not None, empty string, or empty list
        field_status[field] = (
            value is not None and 
            value != '' and 
            value != [] and
            value != {}
        )
    
    # Log missing fields for monitoring
    missing_fields = [field for field, present in field_status.items() if not present]
    if missing_fields:
        logger.debug(f"Gazetteer entry {gazetteer_obj.id} missing fields: {missing_fields}")
    
    return field_status


def get_api_version_from_request(request) -> str:
    """
    Extract API version from request headers or query parameters.
    
    Args:
        request: Django request object
        
    Returns:
        API version string (defaults to '1.0' for backward compatibility)
    """
    # Check X-API-Version header first
    api_version = getattr(request, 'META', {}).get('HTTP_X_API_VERSION')
    
    # Fallback to query parameter
    if not api_version and hasattr(request, 'query_params'):
        api_version = request.query_params.get('api_version')
    elif not api_version and hasattr(request, 'GET'):
        api_version = request.GET.get('api_version')
    
    # Default to 1.0 for backward compatibility
    return api_version or '1.0'


def build_enhanced_geocoding_response(gazetteer_result, 
                                    source: str = 'local_gazetteer',
                                    provider: str = 'local_gazetteer',
                                    api_version: str = '1.0') -> Dict[str, Any]:
    """
    Build enhanced geocoding response with optional global fields.
    
    Args:
        gazetteer_result: GlobalGazetteer model instance or similar object
        source: Data source identifier
        provider: Provider identifier  
        api_version: Client API version
        
    Returns:
        Enhanced geocoding response dictionary
    """
    # Build base response
    base_response = {
        'lat': gazetteer_result.lat if hasattr(gazetteer_result, 'lat') else gazetteer_result.coordinates.y,
        'lon': gazetteer_result.lon if hasattr(gazetteer_result, 'lon') else gazetteer_result.coordinates.x,
        'display_name': gazetteer_result.display_name,
        'buffer_km': getattr(gazetteer_result, 'buffer_km', 5.0),
        'type': gazetteer_result.place_type,
        'class': getattr(gazetteer_result, 'feature_class', gazetteer_result.place_class),
        'importance': getattr(gazetteer_result, 'importance', 0.5),
        'source': source,
        'provider': provider
    }
    
    # Add optional fields based on availability and API version
    enhanced_data = {}
    
    # Country information
    if hasattr(gazetteer_result, 'country_code') and gazetteer_result.country_code:
        enhanced_data['country_code'] = gazetteer_result.country_code
    if hasattr(gazetteer_result, 'country_name') and gazetteer_result.country_name:
        enhanced_data['country_name'] = gazetteer_result.country_name
    
    # Admin hierarchy
    if hasattr(gazetteer_result, 'get_admin_hierarchy'):
        admin_hierarchy = gazetteer_result.get_admin_hierarchy()
        if admin_hierarchy:
            enhanced_data['admin_hierarchy'] = admin_hierarchy
    
    # Confidence and tier
    if hasattr(gazetteer_result, 'confidence_score') and gazetteer_result.confidence_score is not None:
        enhanced_data['confidence_score'] = gazetteer_result.confidence_score
    if hasattr(gazetteer_result, 'search_tier') and gazetteer_result.search_tier:
        enhanced_data['search_tier'] = gazetteer_result.search_tier
    
    # Enhanced fields for v2.0+
    if float(api_version.split('.')[0]) >= 2.0:
        # Multilingual support
        if hasattr(gazetteer_result, 'alternate_names') and gazetteer_result.alternate_names:
            enhanced_data['alternate_names'] = gazetteer_result.alternate_names
        if hasattr(gazetteer_result, 'language_codes') and gazetteer_result.language_codes:
            enhanced_data['language_codes'] = gazetteer_result.language_codes
        
        # Feature information
        if hasattr(gazetteer_result, 'feature_code') and gazetteer_result.feature_code:
            enhanced_data['feature_code'] = gazetteer_result.feature_code
        
        # Physical attributes
        if hasattr(gazetteer_result, 'elevation') and gazetteer_result.elevation is not None:
            enhanced_data['elevation'] = gazetteer_result.elevation
        if hasattr(gazetteer_result, 'timezone') and gazetteer_result.timezone:
            enhanced_data['timezone'] = gazetteer_result.timezone
        if hasattr(gazetteer_result, 'modification_date') and gazetteer_result.modification_date:
            enhanced_data['modification_date'] = gazetteer_result.modification_date.isoformat()
        if hasattr(gazetteer_result, 'external_id') and gazetteer_result.external_id:
            enhanced_data['external_id'] = gazetteer_result.external_id
    
    # Merge base and enhanced data
    final_response = {**base_response, **enhanced_data}
    
    # Apply compatibility filtering
    return ensure_geocoding_response_compatibility(final_response, api_version)