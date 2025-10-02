"""
Shared utility functions for search functionality
"""
import logging
import unicodedata

logger = logging.getLogger(__name__)


def normalize_admin_string(admin_string: str) -> str:
    """
    Normalize administrative strings for comparison by lowercasing and removing diacritics.
    
    Args:
        admin_string: Administrative name string
        
    Returns:
        Normalized string for comparison
    """
    if not admin_string:
        return ""
    # Lowercase and remove diacritics using Unicode NFKD normalisation
    normalised = unicodedata.normalize('NFKD', admin_string.lower())
    # Remove diacritical marks (combining characters)
    return ''.join(c for c in normalised if not unicodedata.combining(c))


def is_duplicate_suggestion(new_suggestion, existing_suggestions, coordinate_tolerance=0.001, text_similarity_threshold=0.8):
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