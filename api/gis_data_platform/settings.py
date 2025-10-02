"""
Django settings for gis_data_platform project.

This file contains configuration settings for the GIS Data Platform API,
including geocoding service configuration.
"""

import os
from urllib.parse import urlparse

# Geocoding Service Configuration
# ===============================

# Nominatim Configuration
# -----------------------
# Base URL for Nominatim geocoding service
# Default: OpenStreetMap's public Nominatim instance
# Example: 'https://nominatim.openstreetmap.org' or 'https://your-nominatim-instance.com'
# Impact: Determines which Nominatim server to use for geocoding requests
NOMINATIM_BASE_URL = os.getenv('NOMINATIM_BASE_URL', 'https://nominatim.openstreetmap.org')

# OpenCage Configuration
# ----------------------
# API key for OpenCage geocoding service (optional)
# Default: None (OpenCage provider will be disabled)
# Example: 'your-opencage-api-key-here'
# Impact: Enables OpenCage as an alternative geocoding provider
OPENCAGE_API_KEY = os.getenv('OPENCAGE_API_KEY', None)

# Request interval for OpenCage API in seconds
# Default: 1.0 second (allows 1 request per second for free tier)
# Valid range: 0.02-10.0 seconds (depends on API plan)
# Impact: Controls rate limiting - shorter intervals for premium plans
OPENCAGE_REQUEST_INTERVAL = float(os.getenv('OPENCAGE_REQUEST_INTERVAL', '1.0'))

# Cache Configuration
# -------------------
# Time-to-live for geocoding cache entries in days
# Default: 30 days
# Valid range: 1-365 days
# Impact: Longer TTL reduces API calls but may serve stale data
GEOCODING_CACHE_TTL_DAYS = int(os.getenv('GEOCODING_CACHE_TTL_DAYS', '30'))

# Quality and Accuracy Settings
# ------------------------------
# Minimum confidence score for accepting geocoding results
# Default: 0.7 (70% confidence)
# Valid range: 0.0-1.0
# Impact: Higher values improve accuracy but may reject valid results
GEOCODING_MIN_CONFIDENCE = float(os.getenv('GEOCODING_MIN_CONFIDENCE', '0.7'))

# Minimum confidence score for autocomplete suggestions
# Default: 0.5 (50% confidence, lower than main geocoding)
# Valid range: 0.0-1.0
# Impact: Lower threshold allows more suggestions for autocomplete user experience
GEOCODING_MIN_CONFIDENCE_SUGGESTIONS = float(os.getenv('GEOCODING_MIN_CONFIDENCE_SUGGESTIONS', '0.5'))

# Request Configuration
# ---------------------
# Timeout for geocoding requests in seconds
# Default: 10 seconds
# Valid range: 1-60 seconds
# Impact: Longer timeouts allow for slower responses but may block the application
GEOCODING_REQUEST_TIMEOUT = int(os.getenv('GEOCODING_REQUEST_TIMEOUT', '10'))

# Rate Limiting Configuration
# ---------------------------
# Minimum interval between Nominatim requests in seconds
# Default: 1.0 second (respects Nominatim usage policy)
# Valid range: 0.1-10.0 seconds
# Impact: Shorter intervals increase throughput but may violate rate limits
NOMINATIM_REQUEST_INTERVAL = float(os.getenv('NOMINATIM_REQUEST_INTERVAL', '1.0'))

# Maximum number of retry attempts for failed geocoding requests
# Default: 3 retries
# Valid range: 0-10 retries
# Impact: More retries improve reliability but increase response time
GEOCODING_MAX_RETRIES = int(os.getenv('GEOCODING_MAX_RETRIES', '3'))

# Provider Configuration
# ----------------------
# List of geocoding providers to initialize (order determines priority)
# Default: ['nominatim']
# Available providers: nominatim, opencage (future)
# Impact: Controls which providers are loaded and their fallback order
GEOCODING_PROVIDERS = os.getenv('GEOCODING_PROVIDERS', 'nominatim').split(',')

# Regional Harvesting System
# ===========================
# All harvesting now uses the Regional Harvesting System via harvest_by_region command
# Configuration is database-driven through HarvestRegion models
# No legacy HARVESTER_CONFIGS needed

# Global Geocoding Configuration
# ===============================
# Default country for geocoding bias (optional)
# Default: None (no country bias)
# Example: 'GB' for UK bias, 'US' for USA bias
# Impact: Results will be biased towards this country when provided
GEOCODING_DEFAULT_COUNTRY = os.getenv('GEOCODING_DEFAULT_COUNTRY', None)

# Enable global fallback when country-specific results are insufficient
# Default: True
# Impact: When enabled, searches without country restriction after country-specific search
GEOCODING_ENABLE_GLOBAL_FALLBACK = os.getenv('GEOCODING_ENABLE_GLOBAL_FALLBACK', 'true').lower() in ('true', '1', 'yes')

# Minimum confidence threshold for autocomplete suggestions
# Default: 0.5 (already defined above, keeping for consistency)
# Impact: Controls quality vs quantity of autocomplete suggestions
GEOCODING_MIN_CONFIDENCE_AUTOCOMPLETE = float(os.getenv('GEOCODING_MIN_CONFIDENCE_AUTOCOMPLETE', '0.5'))

# Nominatim Global Configuration
# -------------------------------
# Default language preference for Nominatim requests
# Default: 'en' (English)
# Examples: 'fr' (French), 'de' (German), 'ja' (Japanese)
# Impact: Controls the language of returned place names when available
NOMINATIM_LANGUAGE_PREFERENCE = os.getenv('NOMINATIM_LANGUAGE_PREFERENCE', 'en')

# Enable bounding box filtering support in Nominatim
# Default: True
# Impact: Allows geographic filtering of results to specific areas
NOMINATIM_ENABLE_BBOX_FILTERING = os.getenv('NOMINATIM_ENABLE_BBOX_FILTERING', 'true').lower() in ('true', '1', 'yes')

# Maximum number of results to request from Nominatim
# Default: 5
# Valid range: 1-50
# Impact: More results provide better options but increase response time
NOMINATIM_MAX_RESULTS = int(os.getenv('NOMINATIM_MAX_RESULTS', '5'))

# Enable health check monitoring for Nominatim
# Default: False (disabled to avoid unnecessary requests)
# Impact: When enabled, monitors Nominatim service availability
NOMINATIM_HEALTH_CHECK_ENABLED = os.getenv('NOMINATIM_HEALTH_CHECK_ENABLED', 'false').lower() in ('true', '1', 'yes')

# Path for Nominatim health check endpoint (configurable)
# Default: '/search?q=test&limit=1&format=json' (lightweight search)
# Alternative: '/status' (if your instance supports it)
# Impact: Configures which endpoint to use for health checks
NOMINATIM_HEALTH_CHECK_PATH = os.getenv('NOMINATIM_HEALTH_CHECK_PATH', '/search?q=test&limit=1&format=json')

# Result Quality Configuration
# ----------------------------
# Enable comprehensive result validation
# Default: True
# Impact: Validates coordinates, display names, and other result quality metrics
GEOCODING_RESULT_VALIDATION_ENABLED = os.getenv('GEOCODING_RESULT_VALIDATION_ENABLED', 'true').lower() in ('true', '1', 'yes')

# Nominatim-specific quality settings
# Multiplier for generic place types (yes, unclassified, unknown) to reduce confidence
# Default: 0.7 (70% of original confidence)
# Valid range: 0.0-1.0
# Impact: Lower values make generic results less likely to be selected
NOMINATIM_GENERIC_TYPE_MULTIPLIER = float(os.getenv('NOMINATIM_GENERIC_TYPE_MULTIPLIER', '0.7'))


# Tiered Search Configuration
# ---------------------------
# Cache TTL for Tier 1 searches (major cities, fastest queries)
# Default: 3600 seconds (1 hour)
# Impact: Longer TTL reduces database load for popular searches
GAZETTEER_TIER1_CACHE_TTL = int(os.getenv('GAZETTEER_TIER1_CACHE_TTL', '3600'))

# Cache TTL for Tier 2 searches (populated places, medium speed)
# Default: 1800 seconds (30 minutes)
# Impact: Balances performance with data freshness
GAZETTEER_TIER2_CACHE_TTL = int(os.getenv('GAZETTEER_TIER2_CACHE_TTL', '1800'))

# Cache TTL for Tier 3 searches (all features, comprehensive)
# Default: 900 seconds (15 minutes)
# Impact: Shorter TTL for comprehensive searches with more diverse results
GAZETTEER_TIER3_CACHE_TTL = int(os.getenv('GAZETTEER_TIER3_CACHE_TTL', '900'))

# Default search tier for queries when not specified
# Default: 2 (populated places)
# Valid values: 1, 2, 3
# Impact: Controls default search scope and performance
GAZETTEER_DEFAULT_SEARCH_TIER = int(os.getenv('GAZETTEER_DEFAULT_SEARCH_TIER', '2'))

# Enable comprehensive search across all tiers
# Default: True
# Impact: Allows fallback to all features when tier-specific searches fail
GAZETTEER_ENABLE_COMPREHENSIVE_SEARCH = os.getenv('GAZETTEER_ENABLE_COMPREHENSIVE_SEARCH', 'true').lower() in ('true', '1', 'yes')

# Performance and Resource Management
# -----------------------------------
# Maximum number of results per search tier
# Default: 10 results
# Valid range: 1-50
# Impact: Controls result set size and response time
GAZETTEER_MAX_RESULTS_PER_TIER = int(os.getenv('GAZETTEER_MAX_RESULTS_PER_TIER', '10'))

# API pagination settings
GAZETTEER_API_DEFAULT_LIMIT = int(os.getenv('GAZETTEER_API_DEFAULT_LIMIT', '15'))
GAZETTEER_API_MAX_LIMIT = int(os.getenv('GAZETTEER_API_MAX_LIMIT', '100'))
GAZETTEER_FACET_DEFAULT_LIMIT = int(os.getenv('GAZETTEER_FACET_DEFAULT_LIMIT', '20'))

# Proximity detection parameters
GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M = int(os.getenv('GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M', '200'))
GAZETTEER_REVERSE_GEOCODE_MAX_DISTANCE_KM = int(os.getenv('GAZETTEER_REVERSE_GEOCODE_MAX_DISTANCE_KM', '50'))

# Fuzzy search guards and limits
GAZETTEER_FUZZY_SEARCH_ENABLED = os.getenv('GAZETTEER_FUZZY_SEARCH_ENABLED', 'true').lower() in ('true', '1', 'yes')
GAZETTEER_FUZZY_SEARCH_MIN_QUERY_LENGTH = int(os.getenv('GAZETTEER_FUZZY_SEARCH_MIN_QUERY_LENGTH', '3'))
GAZETTEER_FUZZY_SEARCH_MAX_RESULTS = int(os.getenv('GAZETTEER_FUZZY_SEARCH_MAX_RESULTS', '50'))
GAZETTEER_FUZZY_SEARCH_TIMEOUT_MS = int(os.getenv('GAZETTEER_FUZZY_SEARCH_TIMEOUT_MS', '2000'))

# Query timeout in seconds
# Default: 5 seconds
# Valid range: 1-30
# Impact: Prevents long-running queries from blocking the system
GAZETTEER_QUERY_TIMEOUT_SECONDS = int(os.getenv('GAZETTEER_QUERY_TIMEOUT_SECONDS', '5'))

# Enable query performance monitoring
# Default: True
# Impact: Tracks slow queries and search patterns for optimization
GAZETTEER_ENABLE_QUERY_MONITORING = os.getenv('GAZETTEER_ENABLE_QUERY_MONITORING', 'true').lower() in ('true', '1', 'yes')

# Slow query threshold in milliseconds
# Default: 100 ms
# Valid range: 10-5000 ms
# Impact: Defines what constitutes a slow query for monitoring
GAZETTEER_SLOW_QUERY_THRESHOLD_MS = int(os.getenv('GAZETTEER_SLOW_QUERY_THRESHOLD_MS', '100'))

# Feature Type Configuration
# --------------------------
# Enable natural feature searches (mountains, lakes, rivers)
# Default: True
# Impact: Includes natural features in comprehensive searches
GAZETTEER_ENABLE_NATURAL_FEATURES = os.getenv('GAZETTEER_ENABLE_NATURAL_FEATURES', 'true').lower() in ('true', '1', 'yes')

# Enable infrastructure feature searches (airports, stations, schools)
# Default: True
# Impact: Includes infrastructure in comprehensive searches
GAZETTEER_ENABLE_INFRASTRUCTURE = os.getenv('GAZETTEER_ENABLE_INFRASTRUCTURE', 'true').lower() in ('true', '1', 'yes')

# Enable administrative boundary searches
# Default: True
# Impact: Includes administrative divisions in searches
GAZETTEER_ENABLE_ADMINISTRATIVE = os.getenv('GAZETTEER_ENABLE_ADMINISTRATIVE', 'true').lower() in ('true', '1', 'yes')

# Feature classes to include in imports and searches
# Default: All classes (P,A,H,T,V,L,R,S)
# P=Populated, A=Administrative, H=Hydrographic, T=Topographic, V=Vegetation, L=Localities, R=Roads, S=Spots
# Impact: Controls which feature types are available
GAZETTEER_FEATURE_CLASSES = os.getenv('GAZETTEER_FEATURE_CLASSES', 'P,A,H,T,V,L,R,S').split(',')

# Database Optimization Settings
# -------------------------------
# Enable materialized views for common queries
# Default: True
# Impact: Pre-computed views improve query performance but require maintenance
GAZETTEER_ENABLE_MATERIALIZED_VIEWS = os.getenv('GAZETTEER_ENABLE_MATERIALIZED_VIEWS', 'true').lower() in ('true', '1', 'yes')

# Hours between materialized view refreshes
# Default: 24 hours
# Valid range: 1-168 hours (1 week)
# Impact: More frequent refreshes keep views current but use system resources
GAZETTEER_MATERIALIZED_VIEW_REFRESH_HOURS = int(os.getenv('GAZETTEER_MATERIALIZED_VIEW_REFRESH_HOURS', '24'))

# Enable query plan caching
# Default: True
# Impact: Improves query performance by caching execution plans
GAZETTEER_ENABLE_QUERY_PLAN_CACHE = os.getenv('GAZETTEER_ENABLE_QUERY_PLAN_CACHE', 'true').lower() in ('true', '1', 'yes')

# Configuration Validation
# -------------------------
# Validate configuration settings on startup
def validate_globalgazetteer_config():
    """Validate global gazetteer configuration settings."""
    import logging
    logger = logging.getLogger('globalgazetteer_config')
    
    # Validate batch size
    if not (100 <= GLOBALGAZETTEER_IMPORT_BATCH_SIZE <= 10000):
        logger.warning(f"GLOBALGAZETTEER_IMPORT_BATCH_SIZE ({GLOBALGAZETTEER_IMPORT_BATCH_SIZE}) should be between 100 and 10000")
    
    # Validate memory setting
    if GLOBALGAZETTEER_MAX_MEMORY_MB < 1024:
        logger.warning(f"GLOBALGAZETTEER_MAX_MEMORY_MB ({GLOBALGAZETTEER_MAX_MEMORY_MB}) should be at least 1024 MB")
    
    # Validate file handling settings
    if GLOBALGAZETTEER_DOWNLOAD_CHUNK_SIZE < 1024:
        logger.warning(f"GLOBALGAZETTEER_DOWNLOAD_CHUNK_SIZE ({GLOBALGAZETTEER_DOWNLOAD_CHUNK_SIZE}) should be at least 1024 bytes")
    elif GLOBALGAZETTEER_DOWNLOAD_CHUNK_SIZE > 1048576:  # 1MB
        logger.warning(f"GLOBALGAZETTEER_DOWNLOAD_CHUNK_SIZE ({GLOBALGAZETTEER_DOWNLOAD_CHUNK_SIZE}) should not exceed 1048576 bytes")
    
    # Validate search tier
    if GAZETTEER_DEFAULT_SEARCH_TIER not in (1, 2, 3):
        logger.warning(f"GAZETTEER_DEFAULT_SEARCH_TIER ({GAZETTEER_DEFAULT_SEARCH_TIER}) must be 1, 2, or 3")
    
    # Validate cache TTL bounds (Comment 10)
    cache_ttl_settings = [
        ('GAZETTEER_TIER1_CACHE_TTL', GAZETTEER_TIER1_CACHE_TTL, 60, 86400),  # 1 min to 24 hours
        ('GAZETTEER_TIER2_CACHE_TTL', GAZETTEER_TIER2_CACHE_TTL, 60, 86400),  # 1 min to 24 hours
        ('GAZETTEER_TIER3_CACHE_TTL', GAZETTEER_TIER3_CACHE_TTL, 60, 86400),  # 1 min to 24 hours
    ]
    
    for setting_name, value, min_val, max_val in cache_ttl_settings:
        if not (min_val <= value <= max_val):
            logger.warning(f"{setting_name} ({value}) should be between {min_val} and {max_val} seconds")
        
        # Ensure TTL values make sense relative to each other (Tier1 >= Tier2 >= Tier3)
        if setting_name == 'GAZETTEER_TIER1_CACHE_TTL' and value < GAZETTEER_TIER2_CACHE_TTL:
            logger.warning(f"GAZETTEER_TIER1_CACHE_TTL ({value}) should be >= GAZETTEER_TIER2_CACHE_TTL ({GAZETTEER_TIER2_CACHE_TTL})")
        elif setting_name == 'GAZETTEER_TIER2_CACHE_TTL' and value < GAZETTEER_TIER3_CACHE_TTL:
            logger.warning(f"GAZETTEER_TIER2_CACHE_TTL ({value}) should be >= GAZETTEER_TIER3_CACHE_TTL ({GAZETTEER_TIER3_CACHE_TTL})")
    
    # Validate timeout settings
    timeout_settings = [
        ('GAZETTEER_QUERY_TIMEOUT_SECONDS', GAZETTEER_QUERY_TIMEOUT_SECONDS, 1, 30),
        ('GAZETTEER_SLOW_QUERY_THRESHOLD_MS', GAZETTEER_SLOW_QUERY_THRESHOLD_MS, 10, 5000),
    ]
    
    for setting_name, value, min_val, max_val in timeout_settings:
        if not (min_val <= value <= max_val):
            logger.warning(f"{setting_name} ({value}) should be between {min_val} and {max_val}")
    
    # Validate materialized view refresh interval
    if not (1 <= GAZETTEER_MATERIALIZED_VIEW_REFRESH_HOURS <= 168):  # 1 hour to 1 week
        logger.warning(f"GAZETTEER_MATERIALIZED_VIEW_REFRESH_HOURS ({GAZETTEER_MATERIALIZED_VIEW_REFRESH_HOURS}) should be between 1 and 168 hours")
    
    # Validate duplicate detection memory settings
    if GLOBALGAZETTEER_PROXIMITY_SEARCH_CAP < 100:
        logger.warning(f"GLOBALGAZETTEER_PROXIMITY_SEARCH_CAP ({GLOBALGAZETTEER_PROXIMITY_SEARCH_CAP}) should be at least 100")
    elif GLOBALGAZETTEER_PROXIMITY_SEARCH_CAP > 10000:
        logger.warning(f"GLOBALGAZETTEER_PROXIMITY_SEARCH_CAP ({GLOBALGAZETTEER_PROXIMITY_SEARCH_CAP}) should not exceed 10000")
    
    if GLOBALGAZETTEER_MEMORY_THRESHOLD_MB < 128:
        logger.warning(f"GLOBALGAZETTEER_MEMORY_THRESHOLD_MB ({GLOBALGAZETTEER_MEMORY_THRESHOLD_MB}) should be at least 128 MB")
    elif GLOBALGAZETTEER_MEMORY_THRESHOLD_MB > 2048:
        logger.warning(f"GLOBALGAZETTEER_MEMORY_THRESHOLD_MB ({GLOBALGAZETTEER_MEMORY_THRESHOLD_MB}) should not exceed 2048 MB")
    
    if GLOBALGAZETTEER_PROXIMITY_DISTANCE_M < 100:
        logger.warning(f"GLOBALGAZETTEER_PROXIMITY_DISTANCE_M ({GLOBALGAZETTEER_PROXIMITY_DISTANCE_M}) should be at least 100 meters")
    elif GLOBALGAZETTEER_PROXIMITY_DISTANCE_M > 5000:
        logger.warning(f"GLOBALGAZETTEER_PROXIMITY_DISTANCE_M ({GLOBALGAZETTEER_PROXIMITY_DISTANCE_M}) should not exceed 5000 meters")
    
    if not (0.5 <= GLOBALGAZETTEER_NAME_SIMILARITY_THRESHOLD <= 1.0):
        logger.warning(f"GLOBALGAZETTEER_NAME_SIMILARITY_THRESHOLD ({GLOBALGAZETTEER_NAME_SIMILARITY_THRESHOLD}) should be between 0.5 and 1.0")
    
    # Validate API pagination settings
    if GAZETTEER_API_DEFAULT_LIMIT < 1:
        logger.warning(f"GAZETTEER_API_DEFAULT_LIMIT ({GAZETTEER_API_DEFAULT_LIMIT}) should be at least 1")
    elif GAZETTEER_API_DEFAULT_LIMIT > 50:
        logger.warning(f"GAZETTEER_API_DEFAULT_LIMIT ({GAZETTEER_API_DEFAULT_LIMIT}) should not exceed 50")
    
    if GAZETTEER_API_MAX_LIMIT < 10:
        logger.warning(f"GAZETTEER_API_MAX_LIMIT ({GAZETTEER_API_MAX_LIMIT}) should be at least 10")
    elif GAZETTEER_API_MAX_LIMIT > 1000:
        logger.warning(f"GAZETTEER_API_MAX_LIMIT ({GAZETTEER_API_MAX_LIMIT}) should not exceed 1000")
    
    if GAZETTEER_FACET_DEFAULT_LIMIT < 5:
        logger.warning(f"GAZETTEER_FACET_DEFAULT_LIMIT ({GAZETTEER_FACET_DEFAULT_LIMIT}) should be at least 5")
    elif GAZETTEER_FACET_DEFAULT_LIMIT > 100:
        logger.warning(f"GAZETTEER_FACET_DEFAULT_LIMIT ({GAZETTEER_FACET_DEFAULT_LIMIT}) should not exceed 100")
    
    # Validate proximity detection parameters
    if GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M < 50:
        logger.warning(f"GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M ({GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M}) should be at least 50 meters")
    elif GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M > 1000:
        logger.warning(f"GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M ({GAZETTEER_PROXIMITY_VALIDATION_DISTANCE_M}) should not exceed 1000 meters")
    
    if GAZETTEER_REVERSE_GEOCODE_MAX_DISTANCE_KM < 1:
        logger.warning(f"GAZETTEER_REVERSE_GEOCODE_MAX_DISTANCE_KM ({GAZETTEER_REVERSE_GEOCODE_MAX_DISTANCE_KM}) should be at least 1 km")
    elif GAZETTEER_REVERSE_GEOCODE_MAX_DISTANCE_KM > 500:
        logger.warning(f"GAZETTEER_REVERSE_GEOCODE_MAX_DISTANCE_KM ({GAZETTEER_REVERSE_GEOCODE_MAX_DISTANCE_KM}) should not exceed 500 km")
    
    # Validate fuzzy search settings
    if GAZETTEER_FUZZY_SEARCH_MIN_QUERY_LENGTH < 2:
        logger.warning(f"GAZETTEER_FUZZY_SEARCH_MIN_QUERY_LENGTH ({GAZETTEER_FUZZY_SEARCH_MIN_QUERY_LENGTH}) should be at least 2")
    elif GAZETTEER_FUZZY_SEARCH_MIN_QUERY_LENGTH > 10:
        logger.warning(f"GAZETTEER_FUZZY_SEARCH_MIN_QUERY_LENGTH ({GAZETTEER_FUZZY_SEARCH_MIN_QUERY_LENGTH}) should not exceed 10")
    
    if GAZETTEER_FUZZY_SEARCH_MAX_RESULTS < 1:
        logger.warning(f"GAZETTEER_FUZZY_SEARCH_MAX_RESULTS ({GAZETTEER_FUZZY_SEARCH_MAX_RESULTS}) should be at least 1")
    elif GAZETTEER_FUZZY_SEARCH_MAX_RESULTS > 500:
        logger.warning(f"GAZETTEER_FUZZY_SEARCH_MAX_RESULTS ({GAZETTEER_FUZZY_SEARCH_MAX_RESULTS}) should not exceed 500")
    
    if GAZETTEER_FUZZY_SEARCH_TIMEOUT_MS < 100:
        logger.warning(f"GAZETTEER_FUZZY_SEARCH_TIMEOUT_MS ({GAZETTEER_FUZZY_SEARCH_TIMEOUT_MS}) should be at least 100ms")
    elif GAZETTEER_FUZZY_SEARCH_TIMEOUT_MS > 10000:
        logger.warning(f"GAZETTEER_FUZZY_SEARCH_TIMEOUT_MS ({GAZETTEER_FUZZY_SEARCH_TIMEOUT_MS}) should not exceed 10000ms")
    
    # Log configuration summary
    logger.info(f"Global Gazetteer configuration loaded:")
    logger.info(f"- Import batch size: {GLOBALGAZETTEER_IMPORT_BATCH_SIZE}")
    logger.info(f"- Max memory: {GLOBALGAZETTEER_MAX_MEMORY_MB} MB")
    logger.info(f"- Default search tier: {GAZETTEER_DEFAULT_SEARCH_TIER}")
    logger.info(f"- Feature classes: {', '.join(GAZETTEER_FEATURE_CLASSES)}")
    logger.info(f"- Cache TTL: Tier1={GAZETTEER_TIER1_CACHE_TTL}s, Tier2={GAZETTEER_TIER2_CACHE_TTL}s, Tier3={GAZETTEER_TIER3_CACHE_TTL}s")
    logger.info(f"- Duplicate detection: enabled={GLOBALGAZETTEER_DUPLICATE_DETECTION_ENABLED}, threshold={GLOBALGAZETTEER_MEMORY_THRESHOLD_MB}MB, proximity={GLOBALGAZETTEER_PROXIMITY_DISTANCE_M}m")


# Reject results with coordinates at (0,0) unless specifically searching for that location
# Default: True
# Impact: Prevents obviously invalid geocoding results from being returned
GEOCODING_ZERO_ZERO_REJECT = os.getenv('GEOCODING_ZERO_ZERO_REJECT', 'true').lower() in ('true', '1', 'yes')

# Enable coordinate validation (lat/lon range checking)
# Default: True  
# Impact: Rejects results with invalid coordinate ranges
GEOCODING_COORDINATE_VALIDATION_ENABLED = os.getenv('GEOCODING_COORDINATE_VALIDATION_ENABLED', 'true').lower() in ('true', '1', 'yes')

# Encryption Configuration
# ========================
# Enable strict detection of encrypted values by attempting decryption
# Default: False (use heuristic detection only)
# Impact: More accurate detection but slower performance for ambiguous values
ENABLE_STRICT_ENCRYPTED_DETECTION = os.getenv('ENABLE_STRICT_ENCRYPTED_DETECTION', 'false').lower() in ('true', '1', 'yes')

# Confidence boost for exact name matches
# Default: 0.1 (10% boost)
# Valid range: 0.0-0.2 (capped to prevent confidence exceeding 1.0)
# Impact: Increases confidence when query exactly matches result name
GEOCODING_CONFIDENCE_BOOST_EXACT_MATCH = min(float(os.getenv('GEOCODING_CONFIDENCE_BOOST_EXACT_MATCH', '0.1')), 0.2)

# Performance and Caching Configuration
# -------------------------------------
# Enable caching of negative results (failed geocoding attempts)
# Default: True
# Impact: Prevents repeated API calls for queries that consistently fail
GEOCODING_CACHE_NEGATIVE_RESULTS = os.getenv('GEOCODING_CACHE_NEGATIVE_RESULTS', 'true').lower() in ('true', '1', 'yes')

# Time-to-live for negative result cache in hours
# Default: 24 hours
# Valid range: 1-168 hours (1 week max)
# Impact: How long to remember failed geocoding attempts
GEOCODING_NEGATIVE_CACHE_TTL_HOURS = int(os.getenv('GEOCODING_NEGATIVE_CACHE_TTL_HOURS', '24'))

# Timeout for autocomplete geocoding requests in seconds
# Default: 5 seconds
# Valid range: 1-30 seconds
# Impact: Faster timeout for autocomplete to avoid blocking UI
GEOCODING_TIMEOUT_AUTOCOMPLETE = int(os.getenv('GEOCODING_TIMEOUT_AUTOCOMPLETE', '5'))

# Autocomplete debounce delay in milliseconds
# Default: 300ms
# Valid range: 100-1000ms
# Impact: Prevents excessive API calls during rapid typing in autocomplete
GEOCODING_AUTOCOMPLETE_DEBOUNCE_MS = int(os.getenv('GEOCODING_AUTOCOMPLETE_DEBOUNCE_MS', '300'))

# Short patterns for 2-character queries (configurable list)
# Default: Common geographic abbreviations
# Impact: Allows 2-character queries that match these patterns when geographic context is provided
GEOCODING_SHORT_PATTERNS = os.getenv('GEOCODING_SHORT_PATTERNS', 'uk,us,eu,ny,ca,tx,fl').lower().split(',')

# Contact URL or email for User-Agent compliance with OSM usage policy
# Default: Generic GitHub URL (should be changed to real contact)
# Impact: Required by Nominatim usage policy for proper User-Agent headers
GEOCODING_CONTACT = os.getenv('GEOCODING_CONTACT', 'https://github.com/your-org/gis-data-platform')

# Global Gazetteer Full Dataset Configuration
# ===========================================

# Global Gazetteer Data Source
GLOBALGAZETTEER_DATA_URL = os.getenv('GLOBALGAZETTEER_DATA_URL', 'http://download.geonames.org/export/dump/allCountries.zip')

# Import Configuration
GLOBALGAZETTEER_IMPORT_BATCH_SIZE = int(os.getenv('GLOBALGAZETTEER_IMPORT_BATCH_SIZE', '2000'))
GLOBALGAZETTEER_MAX_MEMORY_MB = int(os.getenv('GLOBALGAZETTEER_MAX_MEMORY_MB', '4096'))
GLOBALGAZETTEER_PROGRESS_INTERVAL = int(os.getenv('GLOBALGAZETTEER_PROGRESS_INTERVAL', '10000'))

# Performance optimization settings
GAZETTEER_PERFORMANCE_MONITORING_ENABLED = os.getenv('GAZETTEER_PERFORMANCE_MONITORING_ENABLED', 'true').lower() in ('true', '1', 'yes')

# Search tier selection thresholds (query length-based)
GAZETTEER_TIER1_MAX_QUERY_LENGTH = int(os.getenv('GAZETTEER_TIER1_MAX_QUERY_LENGTH', '3'))
GAZETTEER_TIER2_MAX_QUERY_LENGTH = int(os.getenv('GAZETTEER_TIER2_MAX_QUERY_LENGTH', '5'))

# Memory management for large dataset operations
GLOBALGAZETTEER_STREAM_PROCESSING_ENABLED = os.getenv('GLOBALGAZETTEER_STREAM_PROCESSING_ENABLED', 'true').lower() in ('true', '1', 'yes')
GLOBALGAZETTEER_GARBAGE_COLLECTION_INTERVAL = int(os.getenv('GLOBALGAZETTEER_GARBAGE_COLLECTION_INTERVAL', '50000'))

# Duplicate detection configuration
GLOBALGAZETTEER_DUPLICATE_DETECTION_ENABLED = os.getenv('GLOBALGAZETTEER_DUPLICATE_DETECTION_ENABLED', 'true').lower() in ('true', '1', 'yes')
GLOBALGAZETTEER_COORDINATE_TOLERANCE = float(os.getenv('GLOBALGAZETTEER_COORDINATE_TOLERANCE', '0.001'))  # degrees

# Memory settings for duplicate detection
GLOBALGAZETTEER_PROXIMITY_SEARCH_CAP = int(os.getenv('GLOBALGAZETTEER_PROXIMITY_SEARCH_CAP', '1000'))
GLOBALGAZETTEER_MEMORY_THRESHOLD_MB = int(os.getenv('GLOBALGAZETTEER_MEMORY_THRESHOLD_MB', '512'))
GLOBALGAZETTEER_PROXIMITY_DISTANCE_M = int(os.getenv('GLOBALGAZETTEER_PROXIMITY_DISTANCE_M', '500'))
GLOBALGAZETTEER_NAME_SIMILARITY_THRESHOLD = float(os.getenv('GLOBALGAZETTEER_NAME_SIMILARITY_THRESHOLD', '0.85'))

# File handling configuration
GLOBALGAZETTEER_DOWNLOAD_CHUNK_SIZE = int(os.getenv('GLOBALGAZETTEER_DOWNLOAD_CHUNK_SIZE', '8192'))  # bytes
GLOBALGAZETTEER_ZIP_FILENAME = os.getenv('GLOBALGAZETTEER_ZIP_FILENAME', 'allCountries.zip')
GLOBALGAZETTEER_TXT_FILENAME = os.getenv('GLOBALGAZETTEER_TXT_FILENAME', 'allCountries.txt')
GLOBALGAZETTEER_DEFAULT_DOWNLOAD_DIR = os.getenv('GLOBALGAZETTEER_DEFAULT_DOWNLOAD_DIR', '.')

# Run validation after all GLOBALGAZETTEER_ settings are defined
try:
    validate_globalgazetteer_config()
except Exception as e:
    # Don't fail on validation errors, just log them
    import logging
    logging.getLogger('globalgazetteer_config').error(f"Configuration validation error: {e}")

# Log warning if still using default contact
if GEOCODING_CONTACT == 'https://github.com/your-org/gis-data-platform':
    import logging
    logger = logging.getLogger(__name__)
    logger.warning("GEOCODING_CONTACT still using default value. Please set a real contact URL or email for OSM compliance.")

# Settings Validation
# ===================

def validate_geocoding_settings():
    """
    DEPRECATED: Settings validation moved to SearchConfig.ready() to avoid import-time execution.
    
    This function is kept for backward compatibility but should not be used.
    Settings validation now occurs in search.apps.SearchConfig.ready() using
    shared validation utilities from search.utils.validation.
    
    Raises:
        ValueError: If any setting is invalid (deprecated behavior)
    """
    import warnings
    warnings.warn(
        "validate_geocoding_settings() is deprecated. "
        "Settings validation now occurs automatically in SearchConfig.ready()",
        DeprecationWarning,
        stacklevel=2
    )
    
    # Enhanced validation for global geocoding configuration values
    # Validate that confidence thresholds are between 0.0 and 1.0
    confidence_settings = [
        ('GEOCODING_MIN_CONFIDENCE', GEOCODING_MIN_CONFIDENCE),
        ('GEOCODING_MIN_CONFIDENCE_SUGGESTIONS', GEOCODING_MIN_CONFIDENCE_SUGGESTIONS),
        ('GEOCODING_MIN_CONFIDENCE_AUTOCOMPLETE', GEOCODING_MIN_CONFIDENCE_AUTOCOMPLETE),
        ('GEOCODING_CONFIDENCE_BOOST_EXACT_MATCH', GEOCODING_CONFIDENCE_BOOST_EXACT_MATCH)
    ]
    
    for setting_name, setting_value in confidence_settings:
        if not (0.0 <= setting_value <= 1.0):
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Invalid {setting_name}: {setting_value} (should be 0.0-1.0)")
    
    # Validate that cache TTL values are positive
    cache_settings = [
        ('GEOCODING_CACHE_TTL_DAYS', GEOCODING_CACHE_TTL_DAYS),
        ('GEOCODING_NEGATIVE_CACHE_TTL_HOURS', GEOCODING_NEGATIVE_CACHE_TTL_HOURS),
        ('GEOCODING_AUTOCOMPLETE_DEBOUNCE_MS', GEOCODING_AUTOCOMPLETE_DEBOUNCE_MS)
    ]
    
    for setting_name, setting_value in cache_settings:
        if setting_value <= 0:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Invalid {setting_name}: {setting_value} (should be positive)")
    
    # Validate that default country code is valid ISO format if provided
    if GEOCODING_DEFAULT_COUNTRY:
        if not (len(GEOCODING_DEFAULT_COUNTRY) in [2, 3] and GEOCODING_DEFAULT_COUNTRY.isalpha()):
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Invalid GEOCODING_DEFAULT_COUNTRY: {GEOCODING_DEFAULT_COUNTRY} (should be ISO 2 or 3 letter code)")
    
    # For backward compatibility, perform validation using shared utilities if available
    try:
        import sys
        from search.utils.validation import validate_geocoding_settings_from_module
        
        # Get current module to validate its own settings
        current_module = sys.modules[__name__]
        validate_geocoding_settings_from_module(current_module)
    except ImportError:
        # Shared validation utilities not available, skip advanced validation
        pass

# Validation is now performed in search.apps.SearchConfig.ready() to avoid import-time execution

# Additional Django Settings
# ==========================
# (Add other Django settings as needed for the project)

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY') or os.getenv('SECRET_KEY', 'django-insecure-change-me-in-production')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.gis',
    'rest_framework',
    'corsheaders',
    'search',
    'datasets',
    'users',
    'billing',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'gis_data_platform.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'gis_data_platform.wsgi.application'

# Multi-Database Configuration
# ============================
# Two-database architecture for security, performance, and compliance:
# - default (platform): Main GIS data, datasets, search functionality, and user data (PostGIS required)
# - billing: Subscriptions, payments, financial data (PCI-DSS considerations) - PostGIS by default
#
# Note: User data is now stored in the default database pending Supabase migration.
# All databases use PostGIS by default for consistency with tests and migration compatibility.
# Set BILLING_DB_ENGINE to 'django.db.backends.postgresql' to reduce
# GIS library dependencies if spatial features are not needed for billing database.

DATABASES = {
    'default': {
        'ENGINE': 'django.contrib.gis.db.backends.postgis',
        'NAME': os.getenv('PLATFORM_DB_NAME', os.getenv('DB_NAME', 'gis_platform')),
        'USER': os.getenv('PLATFORM_DB_USER', os.getenv('DB_USER', 'postgres')),
        'PASSWORD': os.getenv('PLATFORM_DB_PASSWORD', os.getenv('DB_PASSWORD', 'postgres')),
        'HOST': os.getenv('PLATFORM_DB_HOST', os.getenv('DB_HOST', 'localhost')),
        'PORT': os.getenv('PLATFORM_DB_PORT', os.getenv('DB_PORT', '5432')),
    },
    'billing': {
        'ENGINE': os.getenv('BILLING_DB_ENGINE', 'django.contrib.gis.db.backends.postgis'),
        'NAME': os.getenv('BILLING_DB_NAME', 'gis_billing'),
        'USER': os.getenv('BILLING_DB_USER', 'postgres'),
        'PASSWORD': os.getenv('BILLING_DB_PASSWORD', 'postgres'),
        'HOST': os.getenv('BILLING_DB_HOST', 'localhost'),
        'PORT': os.getenv('BILLING_DB_PORT', '5434'),
    }
}

# Database Routing Configuration
# ==============================
# Route models to appropriate databases based on app labels
DATABASE_ROUTERS = ['api.core.db_routers.MultiDBRouter']

# PII Encryption Configuration
# ============================
# Encryption keys for protecting personally identifiable information
# 
# Key Rotation Support:
# - Single key: 'key_base64_string'
# - Multiple keys for rotation: 'new_key_base64, old_key_base64, older_key_base64'
# - First key is used for encryption, all keys tried for decryption
# - Example: 'abc123...==, def456...==, ghi789...=='
ENCRYPTION_KEYS = {
    'PII': os.getenv('PII_ENCRYPTION_KEY', 'dev-insecure-key-change-in-production')
}

# Encryption failure handling strategy
# Options: 'raise' (throw exception), 'return_cipher' (return as-is), 'return_none' (return None)
ENCRYPTION_FAIL_STRATEGY = os.getenv('ENCRYPTION_FAIL_STRATEGY', 'return_cipher')

# Enforce safer default in production to prevent ciphertext leakage
if not DEBUG and ENCRYPTION_FAIL_STRATEGY == 'return_cipher':
    ENCRYPTION_FAIL_STRATEGY = 'return_none'

# Enable strict encrypted value detection (attempt decryption for validation)
ENABLE_STRICT_ENCRYPTED_DETECTION = os.getenv('ENABLE_STRICT_ENCRYPTED_DETECTION', 'false').lower() == 'true'

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# REST Framework configuration
REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PARSER_CLASSES': [
        'rest_framework.parsers.JSONParser',
    ],
}

# CORS settings
CORS_ALLOWED_ORIGINS = os.getenv('CORS_ALLOWED_ORIGINS', 'http://localhost:3000').split(',')
CORS_ALLOW_CREDENTIALS = True

# Logging configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'unified': {
            'format': '[{asctime}] [{levelname}] {name}: {message}',
            'style': '{',
            'datefmt': '%H:%M:%S.%f',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'unified' if os.getenv('UNIFIED_LOGGING', 'false').lower() == 'true' else 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
    },
    'loggers': {
        'search.geocoding': {
            'handlers': ['console'],
            'level': os.getenv('GEOCODING_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
        'globalgazetteer_config': {
            'handlers': ['console'],
            'level': os.getenv('GLOBALGAZETTEER_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
        'django': {
            'handlers': ['console'],
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': True,
        },
        'django.request': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'django.db.backends': {
            'handlers': ['console'],
            'level': os.getenv('SQL_LOG_LEVEL', 'WARNING'),
            'propagate': False,
        },
        'api.core.db_routers': {
            'handlers': ['console'],
            'level': os.getenv('ROUTER_LOG_LEVEL', 'DEBUG' if DEBUG else 'INFO'),
            'propagate': False,
        },
        'api.core.encryption': {
            'handlers': ['console'],
            'level': os.getenv('ROUTER_LOG_LEVEL', 'DEBUG' if DEBUG else 'INFO'),
            'propagate': False,
        },
    },
}