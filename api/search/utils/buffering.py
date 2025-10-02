"""
Shared utility functions for location-based buffer calculations.

This module provides consistent buffer calculation logic across different
components that need to determine appropriate search radiuses based on 
location types, classes, and query patterns.
"""

import re
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


def _validate_country_names_in_address(query_text: str) -> bool:
    """
    Validate that country names in the address text are legitimate country names.
    This tightens international address detection to prevent false positives.
    
    Args:
        query_text: The address query text to validate
        
    Returns:
        True if address contains valid country names or no country names, False otherwise
    """
    # Known country names and variants for validation
    valid_countries = {
        # Major English-speaking countries
        'united kingdom', 'uk', 'britain', 'england', 'scotland', 'wales', 'northern ireland',
        'united states', 'usa', 'us', 'america', 
        'canada', 'australia', 'new zealand', 'ireland', 'south africa',
        
        # Major European countries
        'germany', 'deutschland', 'france', 'spain', 'españa', 'italy', 'italia',
        'netherlands', 'holland', 'belgium', 'switzerland', 'austria', 'portugal',
        'sweden', 'norway', 'denmark', 'finland', 'poland', 'czech republic',
        
        # Major Asian countries
        'japan', 'china', 'india', 'south korea', 'thailand', 'singapore', 
        'malaysia', 'indonesia', 'philippines', 'vietnam',
        
        # Other major countries
        'brazil', 'mexico', 'argentina', 'russia', 'turkey', 'israel', 'egypt',
        'south africa', 'nigeria', 'kenya', 'morocco'
    }
    
    # Extract potential country names from the end of the address
    # Look for patterns like "Street Name, City, Country" or "Street Name, Country"
    if ',' in query_text:
        parts = [part.strip().lower() for part in query_text.split(',')]
        # Check the last 2 parts for country names
        potential_countries = parts[-2:] if len(parts) >= 2 else parts[-1:]
        
        for potential_country in potential_countries:
            # Skip empty or very short parts
            if not potential_country or len(potential_country) < 2:
                continue
                
            # Check if it's a known country (exact match or contains country name)
            is_valid_country = False
            for valid_country in valid_countries:
                if (potential_country == valid_country or 
                    valid_country in potential_country or 
                    potential_country in valid_country):
                    is_valid_country = True
                    break
            
            # If we found a potential country name that's invalid, reject
            if not is_valid_country and len(potential_country) > 4:
                # Only reject if it looks like it could be a country name
                # (longer than 4 chars and doesn't contain obvious street indicators)
                street_indicators = ['street', 'road', 'avenue', 'lane', 'drive', 'way', 'place']
                if not any(indicator in potential_country for indicator in street_indicators):
                    logger.debug(f"Invalid country name detected in address: {potential_country}")
                    return False
    
    # If no country names found or all found names are valid
    return True

def get_location_buffer(location_type: str, location_class: str, query_text: str) -> Dict[str, Any]:
    """
    Determine intelligent buffer size based on location type and search context.
    Enhanced version with comprehensive international support and improved pattern detection.
    
    Args:
        location_type: The primary type of location (e.g., 'place', 'administrative')
        location_class: The specific class of location (e.g., 'city', 'town')
        query_text: The original search query text for pattern analysis
        
    Returns:
        Dictionary containing:
        - buffer_km: Recommended buffer radius in kilometers
        - precision: Quality level ('very_high', 'high', 'medium', 'low', 'very_low')
        - context: Context identifier for the buffer decision
        - description: Human-readable description of the buffer choice
    """
    
    # Enhanced postcode patterns for multiple countries
    postcode_patterns = {
        # UK postcodes
        'uk_full': r'^[A-Z]{1,2}[0-9][A-Z0-9]?\s?[0-9][A-Z]{2}$',
        'uk_partial': r'^[A-Z]{1,2}[0-9][A-Z0-9]?$',
        # US ZIP codes
        'us_zip': r'^\d{5}(-\d{4})?$',
        # Canadian postal codes
        'ca_postal': r'^[A-Z]\d[A-Z]\s?\d[A-Z]\d$',
        # German postal codes
        'de_postal': r'^\d{5}$',
        # French postal codes
        'fr_postal': r'^\d{5}$',
        # Dutch postal codes
        'nl_postal': r'^\d{4}\s?[A-Z]{2}$',
        # Australian postal codes
        'au_postal': r'^\d{4}$',
        # Japanese postal codes
        'jp_postal': r'^\d{3}-\d{4}$'
    }
    
    # Check for postcode patterns with country-specific handling
    query_upper = query_text.upper().replace(' ', '')
    for pattern_name, pattern in postcode_patterns.items():
        if re.match(pattern, query_upper):
            if 'full' in pattern_name or pattern_name in ['us_zip', 'ca_postal', 'jp_postal']:
                logger.debug(f"Detected full postcode ({pattern_name}): {query_text}, using precision buffer")
                return {
                    'buffer_km': 2.0,
                    'context': f'postcode_full_{pattern_name}',
                    'precision': 'very_high',
                    'description': f'Full postcode ({pattern_name}) - building level detail'
                }
            else:
                logger.debug(f"Detected area postcode ({pattern_name}): {query_text}, using area buffer")
                return {
                    'buffer_km': 5.0,
                    'context': f'postcode_area_{pattern_name}',
                    'precision': 'high',
                    'description': f'Postcode area ({pattern_name}) - neighborhood level detail'
                }
    
    # Enhanced international address pattern detection
    address_patterns = [
        # English-speaking countries (UK, US, AU, CA, IE, NZ)
        r'\d+[A-Z]?\s+[A-Za-z\s]+\s+(Street|Road|Avenue|Lane|Drive|Close|Way|Place|Court|Crescent|Gardens|Park|Square|Terrace|Grove|Hill|View|Walk|Rise|Green|Common|Boulevard|Circle|Trail)',
        r'\d+[A-Z]?\s+[A-Za-z\s]+\s+(St|Rd|Ave|Ln|Dr|Cl|Ct|Cres|Gdns|Pk|Sq|Ter|Gr|Hl|Vw|Wk|Rs|Blvd|Cir|Trl)',
        r'\d+[A-Z]?\s+[A-Za-z\s]+\s+(Mews|Yard|Wharf|Gate|Bridge|Cross|End|Side|Row|Fields|Alley|Plaza|Loop)',
        
        # German address patterns
        r'\d+[A-Z]?\s+[A-Za-z\s]+\s+(Straße|Strasse|Str\.|Gasse|Platz|Weg|Allee|Ring|Damm)',
        
        # French address patterns
        r'\d+[A-Z]?\s+[A-Za-z\s]+\s+(Rue|Avenue|Boulevard|Place|Chemin|Allée|Impasse|Quai|Cours)',
        
        # Spanish address patterns
        r'\d+[A-Z]?\s+[A-Za-z\s]+\s+(Calle|Avenida|Plaza|Paseo|Carrera|Ronda|Travesía)',
        
        # Italian address patterns
        r'\d+[A-Z]?\s+[A-Za-z\s]+\s+(Via|Viale|Piazza|Corso|Largo|Vicolo|Strada)',
        
        # Dutch address patterns
        r'\d+[A-Z]?\s+[A-Za-z\s]+\s+(Straat|Laan|Plein|Weg|Gracht|Kade|Singel)',
        
        # General international pattern
        r'\d+[A-Z]?\s+[A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?',
    ]
    
    for pattern in address_patterns:
        if re.search(pattern, query_text, re.IGNORECASE):
            # Validate country names in the address for tightened detection
            if _validate_country_names_in_address(query_text):
                logger.debug(f"Detected validated international address pattern: {query_text}, using precision buffer")
                return {
                    'buffer_km': 1.0,
                    'context': 'street_address',
                    'precision': 'very_high',
                    'description': 'Street address - building level detail'
                }
            else:
                logger.debug(f"Detected address pattern but failed country validation: {query_text}, using fallback buffer")
                return {
                    'buffer_km': 2.0,
                    'context': 'unvalidated_address',
                    'precision': 'high',
                    'description': 'Address pattern (unvalidated country) - neighbourhood level detail'
                }
    
    # Comprehensive location type-based buffers with international context
    buffer_map = {
        # Large administrative areas
        'administrative': {
            'city': {'buffer_km': 25.0, 'precision': 'medium', 'context': 'city'},
            'town': {'buffer_km': 12.0, 'precision': 'high', 'context': 'town'},
            'village': {'buffer_km': 8.0, 'precision': 'high', 'context': 'village'},
            'hamlet': {'buffer_km': 4.0, 'precision': 'very_high', 'context': 'hamlet'},
            'suburb': {'buffer_km': 6.0, 'precision': 'high', 'context': 'suburb'},
            'county': {'buffer_km': 50.0, 'precision': 'low', 'context': 'county'},
            'state_district': {'buffer_km': 40.0, 'precision': 'low', 'context': 'district'},
            'state': {'buffer_km': 80.0, 'precision': 'very_low', 'context': 'region'},
            'province': {'buffer_km': 70.0, 'precision': 'very_low', 'context': 'province'},
            'region': {'buffer_km': 60.0, 'precision': 'low', 'context': 'region'},
            'department': {'buffer_km': 45.0, 'precision': 'low', 'context': 'department'},
            'prefecture': {'buffer_km': 35.0, 'precision': 'low', 'context': 'prefecture'},
            'default': {'buffer_km': 25.0, 'precision': 'medium', 'context': 'administrative'}
        },
        # Specific places
        'place': {
            'city': {'buffer_km': 25.0, 'precision': 'medium', 'context': 'city'},
            'town': {'buffer_km': 12.0, 'precision': 'high', 'context': 'town'},
            'village': {'buffer_km': 8.0, 'precision': 'high', 'context': 'village'},
            'hamlet': {'buffer_km': 4.0, 'precision': 'very_high', 'context': 'hamlet'},
            'suburb': {'buffer_km': 6.0, 'precision': 'high', 'context': 'suburb'},
            'neighbourhood': {'buffer_km': 3.0, 'precision': 'very_high', 'context': 'neighborhood'},
            'neighborhood': {'buffer_km': 3.0, 'precision': 'very_high', 'context': 'neighborhood'},
            'locality': {'buffer_km': 4.0, 'precision': 'very_high', 'context': 'locality'},
            'quarter': {'buffer_km': 2.5, 'precision': 'very_high', 'context': 'quarter'},
            'district': {'buffer_km': 8.0, 'precision': 'high', 'context': 'district'},
            'borough': {'buffer_km': 15.0, 'precision': 'medium', 'context': 'borough'},
            'default': {'buffer_km': 10.0, 'precision': 'medium', 'context': 'place'}
        },
        # Natural features
        'natural': {
            'mountain': {'buffer_km': 20.0, 'precision': 'medium', 'context': 'mountain'},
            'lake': {'buffer_km': 15.0, 'precision': 'medium', 'context': 'lake'},
            'forest': {'buffer_km': 25.0, 'precision': 'low', 'context': 'forest'},
            'beach': {'buffer_km': 5.0, 'precision': 'high', 'context': 'beach'},
            'island': {'buffer_km': 10.0, 'precision': 'medium', 'context': 'island'},
            'default': {'buffer_km': 15.0, 'precision': 'medium', 'context': 'natural_feature'}
        },
        'waterway': {
            'river': {'buffer_km': 20.0, 'precision': 'medium', 'context': 'river'},
            'stream': {'buffer_km': 8.0, 'precision': 'high', 'context': 'stream'},
            'canal': {'buffer_km': 12.0, 'precision': 'high', 'context': 'canal'},
            'default': {'buffer_km': 12.0, 'precision': 'high', 'context': 'waterway'}
        },
        'landuse': {
            'residential': {'buffer_km': 5.0, 'precision': 'high', 'context': 'residential'},
            'commercial': {'buffer_km': 3.0, 'precision': 'very_high', 'context': 'commercial'},
            'industrial': {'buffer_km': 8.0, 'precision': 'high', 'context': 'industrial'},
            'forest': {'buffer_km': 25.0, 'precision': 'low', 'context': 'forest'},
            'farmland': {'buffer_km': 15.0, 'precision': 'medium', 'context': 'farmland'},
            'default': {'buffer_km': 8.0, 'precision': 'high', 'context': 'landuse'}
        },
        
        # Buildings and amenities - high precision
        'amenity': {
            'school': {'buffer_km': 2.0, 'precision': 'very_high', 'context': 'school'},
            'hospital': {'buffer_km': 3.0, 'precision': 'very_high', 'context': 'hospital'},
            'restaurant': {'buffer_km': 1.0, 'precision': 'very_high', 'context': 'restaurant'},
            'bank': {'buffer_km': 1.5, 'precision': 'very_high', 'context': 'bank'},
            'post_office': {'buffer_km': 2.0, 'precision': 'very_high', 'context': 'post_office'},
            'library': {'buffer_km': 2.0, 'precision': 'very_high', 'context': 'library'},
            'default': {'buffer_km': 2.0, 'precision': 'very_high', 'context': 'amenity'}
        },
        'building': {'buffer_km': 1.0, 'precision': 'very_high', 'context': 'building'},
        'shop': {
            'supermarket': {'buffer_km': 2.0, 'precision': 'very_high', 'context': 'supermarket'},
            'mall': {'buffer_km': 3.0, 'precision': 'very_high', 'context': 'mall'},
            'default': {'buffer_km': 1.5, 'precision': 'very_high', 'context': 'shop'}
        },
        'tourism': {
            'attraction': {'buffer_km': 5.0, 'precision': 'high', 'context': 'attraction'},
            'museum': {'buffer_km': 2.0, 'precision': 'very_high', 'context': 'museum'},
            'hotel': {'buffer_km': 1.5, 'precision': 'very_high', 'context': 'hotel'},
            'default': {'buffer_km': 3.0, 'precision': 'very_high', 'context': 'tourism'}
        },
        
        # Infrastructure
        'railway': {
            'station': {'buffer_km': 2.0, 'precision': 'very_high', 'context': 'railway_station'},
            'subway_entrance': {'buffer_km': 1.0, 'precision': 'very_high', 'context': 'subway'},
            'default': {'buffer_km': 4.0, 'precision': 'high', 'context': 'railway'}
        },
        'highway': {
            'motorway': {'buffer_km': 8.0, 'precision': 'medium', 'context': 'motorway'},
            'primary': {'buffer_km': 5.0, 'precision': 'high', 'context': 'primary_road'},
            'secondary': {'buffer_km': 3.0, 'precision': 'high', 'context': 'secondary_road'},
            'default': {'buffer_km': 4.0, 'precision': 'high', 'context': 'highway'}
        },
        'aeroway': {
            'aerodrome': {'buffer_km': 15.0, 'precision': 'medium', 'context': 'airport'},
            'helipad': {'buffer_km': 2.0, 'precision': 'very_high', 'context': 'helipad'},
            'default': {'buffer_km': 8.0, 'precision': 'medium', 'context': 'aeroway'}
        }
    }
    
    # Get buffer based on type with enhanced context
    buffer_info = None
    
    if location_type in buffer_map:
        if isinstance(buffer_map[location_type], dict) and 'buffer_km' not in buffer_map[location_type]:
            # Complex type with subtypes
            for subtype, info in buffer_map[location_type].items():
                if subtype == 'default':
                    continue
                if subtype in (location_class or '').lower() or subtype in (location_type or '').lower():
                    buffer_info = info.copy()
                    buffer_info['description'] = f"{subtype.replace('_', ' ').title()} - {info['precision'].replace('_', ' ')} precision"
                    break
            
            # Use default if no specific match
            if not buffer_info and 'default' in buffer_map[location_type]:
                buffer_info = buffer_map[location_type]['default'].copy()
                buffer_info['description'] = f"{location_type.replace('_', ' ').title()} - {buffer_info['precision'].replace('_', ' ')} precision"
        else:
            # Simple type
            buffer_info = buffer_map[location_type].copy() if isinstance(buffer_map[location_type], dict) else {
                'buffer_km': buffer_map[location_type],
                'precision': 'medium',
                'context': location_type
            }
            buffer_info['description'] = f"{location_type.replace('_', ' ').title()} - {buffer_info.get('precision', 'medium').replace('_', ' ')} precision"
    
    # Default fallback with enhanced context detection
    if not buffer_info:
        # Try to infer from query text patterns
        query_lower = query_text.lower()
        
        # Check for city/town indicators
        if any(indicator in query_lower for indicator in ['city', 'town', 'municipality']):
            buffer_info = {
                'buffer_km': 15.0,
                'precision': 'medium',
                'context': 'inferred_city',
                'description': 'Inferred city/town - medium precision'
            }
        # Check for neighborhood indicators
        elif any(indicator in query_lower for indicator in ['neighborhood', 'neighbourhood', 'district', 'area']):
            buffer_info = {
                'buffer_km': 5.0,
                'precision': 'high',
                'context': 'inferred_neighborhood',
                'description': 'Inferred neighborhood - high precision'
            }
        # Check for building/venue indicators
        elif any(indicator in query_lower for indicator in ['building', 'center', 'centre', 'hall', 'tower']):
            buffer_info = {
                'buffer_km': 2.0,
                'precision': 'very_high',
                'context': 'inferred_building',
                'description': 'Inferred building/venue - very high precision'
            }
        else:
            # Ultimate fallback
            buffer_info = {
                'buffer_km': 10.0,
                'precision': 'medium',
                'context': 'unknown',
                'description': 'General search - medium precision'
            }
        
    logger.debug(f"Location '{query_text}' ({location_type}/{location_class}) -> {buffer_info['buffer_km']}km ({buffer_info['precision']} precision)")
    return buffer_info