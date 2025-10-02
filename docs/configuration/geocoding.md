# Geocoding Configuration

## Overview

The WhatsWhere platform uses an intelligent geocoding system with provider cascading, comprehensive caching, and configurable settings for optimal performance and reliability. The system supports multiple geocoding providers including **self-hosted Nominatim** (high-performance, no rate limits) and OpenCage (commercial/premium) with automatic fallback and confidence-based result selection.

**🆕 Self-Hosted Nominatim**: The platform now includes a containerised self-hosted Nominatim service providing unlimited geocoding with global coverage, eliminating external API dependencies and rate limitations.

## Environment Variables

### Core Settings

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `GEOCODING_PROVIDERS` | string | `nominatim,opencage` | Comma-separated list of providers in priority order |
| `GEOCODING_CACHE_TTL_DAYS` | integer | `30` | Cache expiry time in days (1-365) |
| `GEOCODING_MIN_CONFIDENCE` | float | `0.7` | Minimum confidence threshold (0.0-1.0) |
| `GEOCODING_MIN_CONFIDENCE_SUGGESTIONS` | float | `0.5` | Minimum confidence for autocomplete suggestions |
| `GEOCODING_MIN_CONFIDENCE_AUTOCOMPLETE` | float | `0.5` | Minimum confidence for autocomplete fallback |
| `GEOCODING_REQUEST_TIMEOUT` | integer | `10` | Request timeout in seconds |
| `GEOCODING_TIMEOUT_AUTOCOMPLETE` | integer | `5` | Timeout for autocomplete geocoding requests |
| `GEOCODING_MAX_RETRIES` | integer | `3` | Maximum retry attempts |
| `GEOCODING_LOG_LEVEL` | string | `INFO` | Log level for geocoding operations |
| `GEOCODING_USER_AGENT` | string | `WhatsWhere-GISDataPlatform/1.0` | User-Agent string for geocoding requests |
| `GEOCODING_CONTACT` | string | `https://github.com/your-org/gis-data-platform` | Contact URL for API compliance |
| `GEOCODING_DEFAULT_COUNTRY` | string | None | Default country bias (2-letter ISO code) |
| `GEOCODING_ENABLE_GLOBAL_FALLBACK` | boolean | `true` | Enable global search fallback |
| `GEOCODING_ZERO_ZERO_REJECT` | boolean | `true` | Reject suspicious (0,0) coordinates |
| `GEOCODING_CONFIDENCE_BOOST_EXACT_MATCH` | float | `0.1` | Confidence boost for exact name matches |
| `GEOCODING_CACHE_NEGATIVE_RESULTS` | boolean | `true` | Enable caching of failed geocoding attempts |
| `GEOCODING_NEGATIVE_CACHE_TTL_HOURS` | integer | `24` | TTL for negative cache entries in hours |
| `GEOCODING_AUTOCOMPLETE_DEBOUNCE_MS` | integer | `300` | Debounce delay for autocomplete requests |
| `GEOCODING_RESULT_VALIDATION_ENABLED` | boolean | `true` | Enable comprehensive result validation |
| `GEOCODING_COORDINATE_VALIDATION_ENABLED` | boolean | `true` | Enable coordinate range validation |
| `GEOCODING_SHORT_PATTERNS` | string | `uk,us,eu,ny,ca,tx,fl` | Comma-separated patterns for 2-character query validation |

### Self-Hosted Nominatim Provider Settings

#### Core Service Configuration
| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `NOMINATIM_BASE_URL` | string | `http://nominatim:8080` | **Self-hosted Nominatim service URL** |
| `NOMINATIM_PORT` | integer | `8080` | External port for Nominatim container |
| `NOMINATIM_REQUEST_INTERVAL` | float | `0.1` | **No rate limits for self-hosted service** |
| `NOMINATIM_MEMORY_LIMIT` | string | `20G` | Container memory allocation |
| `NOMINATIM_CPU_LIMIT` | string | `12.0` | Container CPU cores allocation |
| `NOMINATIM_SHM_SIZE` | string | `8gb` | Shared memory size (half available RAM) |

#### Data Import Configuration
| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `NOMINATIM_PBF_URL` | string | `planet-latest.osm.pbf` | OSM data source URL for import |
| `NOMINATIM_UPDATE_MODE` | string | `continuous` | Update strategy (continuous/once/none) |
| `NOMINATIM_IMPORT_STYLE` | string | `address` | Import completeness (admin/street/address/full) |
| `NOMINATIM_THREADS` | integer | `8` | Parallel import processing threads |
| `NOMINATIM_GUNICORN_WORKERS` | integer | `4` | API request handling capacity |

#### PostgreSQL Performance Tuning
| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `NOMINATIM_POSTGRES_SHARED_BUFFERS` | string | `4GB` | PostgreSQL shared buffer memory |
| `NOMINATIM_POSTGRES_MAINTENANCE_WORK_MEM` | string | `8GB` | Memory for maintenance operations |
| `NOMINATIM_POSTGRES_EFFECTIVE_CACHE_SIZE` | string | `16GB` | Expected system cache size |

#### Legacy Compatibility Settings
| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `NOMINATIM_HEALTH_CHECK_ENABLED` | boolean | `false` | Enable base URL health checks |
| `NOMINATIM_LANGUAGE_PREFERENCE` | string | `en` | Default language for result names |
| `NOMINATIM_ENABLE_BBOX_FILTERING` | boolean | `true` | Enable bounding box filtering support |
| `NOMINATIM_MAX_RESULTS` | integer | `5` | Maximum results per request |
| `NOMINATIM_GENERIC_TYPE_MULTIPLIER` | float | `0.7` | Confidence multiplier for generic place types |

### OpenCage Provider Settings

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `OPENCAGE_API_KEY` | string | None | **Required** OpenCage API key |
| `OPENCAGE_REQUEST_INTERVAL` | float | `1.0` | Minimum seconds between requests (configured in settings.py) |
| `OPENCAGE_LANGUAGE` | string | `en` | Default language for results (supports locale variants like `en-GB`, `pt-BR`; case-insensitive with auto-normalization) |
| `OPENCAGE_REGION_BIAS` | string | None | Region bias bounds (sw_lat,sw_lng,ne_lat,ne_lng) |
| `OPENCAGE_HEALTH_CHECK_ENABLED` | boolean | `false` | Enable API health checks on startup |

## Configuration Examples

### Development Environment
```env
# Self-hosted Nominatim development configuration
GEOCODING_PROVIDERS=nominatim,opencage
GEOCODING_CACHE_TTL_DAYS=7
GEOCODING_MIN_CONFIDENCE=0.5
GEOCODING_REQUEST_TIMEOUT=15
GEOCODING_LOG_LEVEL=DEBUG

# Self-hosted Nominatim (regional data for faster setup)
NOMINATIM_BASE_URL=http://nominatim:8080
NOMINATIM_REQUEST_INTERVAL=0.1
NOMINATIM_MEMORY_LIMIT=8G
NOMINATIM_CPU_LIMIT=4.0
NOMINATIM_SHM_SIZE=4gb
NOMINATIM_PBF_URL=https://download.geofabrik.de/europe/united-kingdom-latest.osm.pbf
NOMINATIM_IMPORT_STYLE=address
NOMINATIM_THREADS=4

# OpenCage fallback
OPENCAGE_API_KEY=your_development_key_here
OPENCAGE_HEALTH_CHECK_ENABLED=true
```

### Production Environment
```env
# High-performance self-hosted Nominatim production configuration
GEOCODING_PROVIDERS=nominatim,opencage
GEOCODING_CACHE_TTL_DAYS=60
GEOCODING_MIN_CONFIDENCE=0.8
GEOCODING_REQUEST_TIMEOUT=30
GEOCODING_MAX_RETRIES=3
GEOCODING_LOG_LEVEL=INFO

# High-performance self-hosted Nominatim (global data)
NOMINATIM_BASE_URL=http://nominatim:8080
NOMINATIM_REQUEST_INTERVAL=0.05  # No external rate limits
NOMINATIM_MEMORY_LIMIT=32G
NOMINATIM_CPU_LIMIT=16.0
NOMINATIM_SHM_SIZE=16gb
NOMINATIM_PBF_URL=https://planet.openstreetmap.org/pbf/planet-latest.osm.pbf
NOMINATIM_UPDATE_MODE=continuous
NOMINATIM_IMPORT_STYLE=address
NOMINATIM_THREADS=16
NOMINATIM_GUNICORN_WORKERS=8

# PostgreSQL optimisation
NOMINATIM_POSTGRES_SHARED_BUFFERS=8GB
NOMINATIM_POSTGRES_MAINTENANCE_WORK_MEM=16GB
NOMINATIM_POSTGRES_EFFECTIVE_CACHE_SIZE=32GB

# OpenCage backup (optional)
OPENCAGE_API_KEY=your_production_key_here
OPENCAGE_REQUEST_INTERVAL=0.05
OPENCAGE_HEALTH_CHECK_ENABLED=true
```

### High-Volume Environment
```env
# Maximum performance with self-hosted Nominatim only
GEOCODING_PROVIDERS=nominatim
GEOCODING_CACHE_TTL_DAYS=90
GEOCODING_MIN_CONFIDENCE=0.8
GEOCODING_REQUEST_TIMEOUT=10
GEOCODING_MAX_RETRIES=2
GEOCODING_LOG_LEVEL=WARNING
OPENCAGE_API_KEY=your_premium_key_here
OPENCAGE_REQUEST_INTERVAL=0.02
OPENCAGE_REGION_BIAS=49.189,-10.592,61.331,1.686  # UK bias example
```

## Provider Cascading

The geocoding system supports multiple providers with intelligent fallback:

### Provider Order
Providers are tried in the order specified in `GEOCODING_PROVIDERS`. The system uses the first provider that returns a result meeting the confidence threshold.

**Recommended configurations:**
- **Development**: `nominatim,opencage` (free provider first for testing)
- **Production**: `opencage,nominatim` (premium provider first for quality)
- **High-volume**: `opencage` (single premium provider for consistency)

### Confidence Thresholds
Each provider has its own minimum confidence threshold:
- **Nominatim**: 0.5 (lower threshold due to free service limitations)
- **OpenCage**: 0.8 (higher threshold for commercial quality)

The effective threshold is the maximum of the global `GEOCODING_MIN_CONFIDENCE` and the provider's threshold.

## Bounding Box Support

The geocoding system supports geographic bounding boxes to limit search results to specific regions:

### Bounding Box Format
All bounding box parameters use the standard API format: `[west, south, east, north]` (W,S,E,N coordinate order).

**Example**: `[-0.5, 51.0, 0.5, 52.0]` represents a box around London, UK.

### Provider-Specific Handling
- **Nominatim**: Automatically converts to viewbox format (`west,north,east,south`) for the Nominatim API
- **OpenCage**: Converts to region_bounds tuple format (`(west,south,east,north)`) for the OpenCage API
- **Validation**: All bbox coordinates are validated for proper ranges and logical ordering before use

### Cache Key Enhancement
Bounding box parameters are included in cache keys with coordinate rounding (3 decimal places ≈ 100m precision) to reduce cache fragmentation while maintaining accuracy. Bbox cache entries are namespaced with `bbox:` prefix to avoid collisions with provider IDs.

### Autocomplete Integration
Autocomplete requests now support bbox parameters via the `bbox` query parameter, automatically propagating geographic restrictions to geocoding fallback calls.

## Performance Optimizations

### Caching Strategy
- **TTL Management**: Longer cache TTL reduces API calls but may serve stale data
- **Country Normalization**: Consistent handling of country codes prevents duplicate cache entries
- **Hit Analytics**: Usage tracking helps identify popular locations for cache warming
- **Cache Flag Tracking**: Results are marked with `_from_cache` for performance monitoring

### Provider Configuration
- **Health Check Memoization**: 5-minute TTL using Django cache for thread safety
- **Singleton Pattern**: Thread-safe singleton service instances for efficient reuse
- **Request Rate Limiting**: Thread-safe rate limiting with configurable intervals and X-RateLimit-Reset header support (parses seconds-until-reset for values < 24 hours)
- **Retry Semantics**: OpenCage provider uses `max_retries + 1` total attempts (initial + retries) with exponential backoff
- **Confidence Calibration**: Reduced quality bonuses (capped at 0.1) to prevent score inflation

### Logging Controls
- **Debug Logging**: Comprehensive parameter and response logging at DEBUG level
- **Enhanced Error Diagnostics**: InvalidInputError logging includes provider-specific parameters (language, countrycode, bounds)
- **Hot Path Optimization**: Frequent operations optimized with conditional logging
- **Provider-Specific Logging**: Separate log paths for different providers

## Recent Enhancements (v3.5)

### Cache Model Improvements
- **External ID Support**: Added `external_id` field to both `GeocodingCache` and `NegativeGeocodingCache` models for bbox-aware caching with backward compatibility guards
- **Migration Required**: Run migrations to add the new fields: `python manage.py migrate search`

### Confidence Calculation Fixes
- **Overflow Prevention**: Fixed NominatimProvider confidence formula to use additive approach instead of multiplicative to prevent scores exceeding 1.0
- **Capped Bonuses**: `GEOCODING_CONFIDENCE_BOOST_EXACT_MATCH` now automatically capped at 0.2 to prevent confidence inflation

### Polar Coordinate Safety
- **Buffer Calculations**: Added guards against poles (±90°) and very small cos(lat) values in global buffer calculations
- **Coordinate Clamping**: All generated bounding boxes are now clamped to valid longitude (-180°, 180°) and latitude (-90°, 90°) ranges

### Autocomplete Enhancements
- **2-Character Query Restrictions**: Enhanced validation requiring both geographic context (country_code OR bbox) AND pattern signals (non-ASCII OR known patterns)
- **Configurable Patterns**: Added `GEOCODING_SHORT_PATTERNS` setting for customizable 2-character query validation
- **Timeout Configuration**: Added `GEOCODING_TIMEOUT_AUTOCOMPLETE` for faster autocomplete responses

### Code Consolidation
- **Country Normalization**: Removed duplicate `normalize_country_code` functions, consolidated to `search.utils.countries`
- **Deprecated Function**: Refactored `_geocode_nominatim` to use `NominatimProvider` for consistency while maintaining backward compatibility

### Health Check Improvements
- **Nominatim Flexibility**: Health checks now use configurable endpoint (`NOMINATIM_HEALTH_CHECK_PATH`) with lightweight search fallback
- **OpenCage Configuration**: Added proper `OPENCAGE_REQUEST_INTERVAL` setting with documentation

### Management Command Enhancements
- **Bbox Validation**: Added format validation and coordinate inversion detection to `test_global_geocoding` command
- **Encoding Safety**: Added `--no-emoji` flag and automatic emoji stripping for non-UTF-8 terminals
- **Better Error Handling**: Improved bbox parsing with normalization attempts and verbose logging

### Recent Stability Fixes (v3.6)
- **Defensive Programming**: Added None-check guards for `normalize_country_code` calls to prevent exceptions with invalid country inputs
- **Early Bbox Validation**: Added bbox format validation at geocode method entry point with automatic correction to None for invalid formats
- **Field Introspection**: Replaced hasattr checks with proper Django field introspection (`_meta.get_fields()`) for more reliable external_id field detection
- **Autocomplete Negative Cache**: Fixed bbox parameter propagation to negative cache checks in AutocompleteView for consistent caching behavior
- **Confidence Documentation**: Enhanced docstring documentation of confidence threshold behavior in GeoCodingService
- **Type-Safe Sorting**: Added explicit type casting for sort keys in autocomplete to ensure stable, deterministic results
- **Settings Validation**: Confirmed proper validation implementation in SearchConfig.ready() for geocoding configuration

## Testing and Management Commands

### OpenCage Testing Command
Test OpenCage geocoding functionality with comprehensive metrics:

```bash
# Test single query
python manage.py test_opencage_geocoding --query "London, UK" --verbose

# Test with country filter  
python manage.py test_opencage_geocoding --query "Springfield" --country US

# Run comprehensive test suite
python manage.py test_opencage_geocoding --test-suite

# Test without cache
python manage.py test_opencage_geocoding --test-suite --no-cache
```

The test command provides:
- **Success rates** and confidence score analysis
- **Performance metrics** (response times, cache hit rates)
- **Provider usage** statistics
- **Error handling** verification

## Monitoring and Maintenance

### Cache Management
```bash
# Clean expired cache entries
python manage.py cleanup_geocoding_cache --dry-run

# Clean unused entries older than 90 days
python manage.py cleanup_geocoding_cache --days 90

# Clean low confidence entries
python manage.py cleanup_geocoding_cache --min-confidence 0.5
```

### Health Monitoring
- **Cache Metrics**: Monitor hit rates and response times through Django admin
- **Provider Health**: Use `opencage_helpers.opencage_health_check()` for comprehensive status
- **Performance Tracking**: Review test command outputs for optimization opportunities
- **Log Analysis**: Monitor DEBUG logs for parameter validation and response metadata

### Database Maintenance
- Regular cleanup of expired cache entries
- Monitor cache table size and performance with `_from_cache` flag analysis
- Consider partitioning for very large datasets

## Troubleshooting

### Common Issues

**OpenCage API Key Issues**
- Verify API key is correctly set in environment variables
- Check API key format (should be 20+ character string)  
- Test with management command: `python manage.py test_opencage_geocoding --query "London"`

**High Cache Miss Rate**
- Check TTL settings - too short may cause frequent invalidation
- Verify country code normalization is working
- Review query patterns for consistency using `_from_cache` flag analysis

**Slow Geocoding Performance** 
- Increase request timeout for slow networks
- Optimize provider order (put faster providers first)
- Adjust rate limiting intervals based on your API plan
- Enable health check caching in production

**Provider Fallback Issues**
- Check confidence thresholds - may be too restrictive
- Review provider order in `GEOCODING_PROVIDERS`
- Monitor logs for provider-specific errors
- Test individual providers with management commands

**OpenCage Provider Issues**
- If provider never initializes: Verify `OPENCAGE_API_KEY` is set correctly
- If getting "TypeError" on initialization: Update to latest version (unsupported kwargs removed)
- If country filters not working: Check country codes are 2-letter ISO format (accepts lowercase)
- If confidence scores seem low: Verify roadinfo is enabled and distance keys are processed
- If getting InvalidInputError with min_confidence: Provider automatically retries without parameter
- If OPENCAGE_BASE_URL setting has no effect: Setting not supported by official client (ignored)

**Thread Safety Concerns**
- Rate limiting is thread-safe with locks
- Singleton pattern ensures proper instance management
- Health check caching prevents race conditions

### Settings Validation
Settings are validated at application startup through `SearchConfig.ready()`. Invalid configurations will log warnings but won't prevent startup. Additional validation occurs in provider initialization.

## Security Considerations

- **API Key Protection**: Store OpenCage API keys securely using environment variables
- **HTTPS Only**: Use HTTPS URLs for all geocoding providers (enforced by default)
- **Rate Limiting**: Thread-safe rate limiting prevents API abuse and plan overage
- **Input Validation**: Bounds parameters and queries are validated before API calls
- **Error Handling**: Sensitive information is not logged in error messages
- **Dependency Security**: Regular security audits of `opencage==2.2.0` and other dependencies
- **Configuration Validation**: Enhanced validation for OPENCAGE_LANGUAGE (supports locale variants) and OPENCAGE_REGION_BIAS parameters

## Migration Notes

When migrating from older versions:

### Upgrading to OpenCage Support
1. **Install Dependencies**: Add `opencage==2.2.0` to requirements.txt
2. **Update Environment**: Add OpenCage configuration variables (see examples above)
3. **Database Migration**: Run migrations to support new cache fields
4. **Test Integration**: Use management command to verify OpenCage functionality
5. **Monitor Performance**: Review provider order and confidence thresholds

### Breaking Changes
- `GEOCODING_PROVIDERS` setting now required (defaults to `nominatim` only)
- Provider confidence thresholds are now enforced individually
- Thread-safe rate limiting may affect concurrent request timing
- Health check behavior changed (now cached with Django cache for thread safety)
- **OPENCAGE_BASE_URL removed**: Not supported by official OpenCage client (setting ignored)
- Country code parameters now use lowercase format (API convention)
- Retry counting semantics changed: `max_retries=3` now means 4 total attempts (0,1,2,3)
- X-RateLimit-Reset parsing enhanced to support both UNIX timestamps and seconds-until-reset
- Confidence scoring recalibrated with reduced bonuses to prevent inflation
- Language codes auto-normalize case (e.g., `en-gb` → `en-GB`)
- **OpenCage client construction**: Removed unsupported kwargs, moved timeout to geocode() call
- **Country code validation**: Now normalizes case before validation (accepts lowercase input)
- **Road distance confidence**: Enhanced to check both `distance` and `distance_m` keys
- **Min-confidence mapping**: Fixed rounding bias when converting 0.0-1.0 to 0-10 scale
- **Min-confidence fallback**: Automatically retries without min_confidence on InvalidInputError
- **Admin hierarchy extraction**: Consolidated logic to prevent drift between provider and utilities

### Recommended Migration Steps
1. Update environment configuration files
2. Test with development API keys first  
3. Run comprehensive test suite: `python manage.py test_opencage_geocoding --test-suite`
4. Monitor performance and adjust provider order as needed
5. Update monitoring dashboards to track new cache flags and provider metrics

---

**Last Updated**: January 2025  
**Configuration Version**: 3.6