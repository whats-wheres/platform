# Harvester Configuration Guide

> **⚠️ IMPORTANT UPDATE**: Container-based harvesting is now deprecated. 
> 
> **NEW APPROACH**: Use the [Regional Harvesting System](regional-harvesting-system.md) for all harvesting operations. The new system eliminates container dependencies and provides superior flexibility, monitoring, and UN M49 standards compliance.
>
> **Migration Timeline**: Container-based harvesting will be removed in the next major release. Please migrate to the `harvest_by_region` management command.

## Overview

The harvester configuration system provides comprehensive control over geographic filtering, performance tuning, and data source management for the GIS Data Platform. This hierarchical configuration system supports both default settings and harvester-specific overrides, enabling fine-grained control over worldwide coverage operations.

**Note**: This configuration system is still used by the [Regional Harvesting System](regional-harvesting-system.md), which is the recommended approach for all harvesting operations.

## Configuration Architecture

### Hierarchical Configuration System

The configuration system follows a three-tier hierarchy:

```
1. Default Configuration (HARVESTER_CONFIGS['default'])
   ↓ (inherited by)
2. Harvester-Specific Configuration (HARVESTER_CONFIGS['usgs'], etc.)
   ↓ (overridden by)  
3. Runtime Environment Variables (HARVESTER_USGS_GEO_MODE, etc.)
```

### BaseHarvester Configuration Loading

The `BaseHarvester` class loads configuration using the following precedence:

```python
class BaseHarvester:
    def __init__(self, config_name='default'):
        # 1. Load default configuration
        self.config = HARVESTER_CONFIGS['default'].copy()
        
        # 2. Apply harvester-specific overrides
        if config_name in HARVESTER_CONFIGS and config_name != 'default':
            harvester_config = HARVESTER_CONFIGS[config_name]
            self.config.update({k: v for k, v in harvester_config.items() if v is not None})
        
        # 3. Apply runtime environment overrides
        self._apply_environment_overrides(config_name)
```

### Configuration Schema

```python
CONFIGURATION_SCHEMA = {
    'geo_mode': {
        'type': 'string',
        'allowed_values': ['uk_only', 'regional_europe', 'global'],
        'default': 'uk_only',
        'description': 'Geographic coverage mode'
    },
    'allowed_countries': {
        'type': 'list[string]',
        'format': 'ISO-3 country codes',
        'default': ['GBR'],
        'description': 'List of allowed country codes for dataset filtering'
    },
    'allowed_bbox': {
        'type': 'list[float]',
        'format': '[west, south, east, north]',
        'coordinate_system': 'WGS84 (EPSG:4326)',
        'default': [-8.0, 49.5, 2.0, 61.0],
        'description': 'Geographic bounding box for dataset filtering'
    }
}
```

## Configuration Settings Reference

### Primary Configuration (HARVESTER_CONFIGS)

#### Default Configuration

```python
HARVESTER_CONFIGS = {
    'default': {
        # Geographic filtering
        'geo_mode': env('HARVESTER_DEFAULT_GEO_MODE', default='uk_only'),
        'allowed_countries': env.list('HARVESTER_DEFAULT_ALLOWED_COUNTRIES', default=['GBR']),
        'allowed_bbox': env.list('HARVESTER_DEFAULT_ALLOWED_BBOX', 
                               default=[-8.74, 49.84, 1.96, 60.9], cast=float),
        
        # Performance settings
        'batch_size': env.int('HARVESTER_DEFAULT_BATCH_SIZE', default=1000),
        'max_concurrent_requests': env.int('HARVESTER_DEFAULT_MAX_CONCURRENT', default=5),
        'request_timeout': env.int('HARVESTER_DEFAULT_TIMEOUT', default=30),
        
        # Quality filtering
        'min_quality_score': env.float('HARVESTER_DEFAULT_MIN_QUALITY', default=0.0),
        'require_bbox': env.bool('HARVESTER_DEFAULT_REQUIRE_BBOX', default=False),
        'require_temporal_info': env.bool('HARVESTER_DEFAULT_REQUIRE_TEMPORAL', default=False)
    }
}
```

#### Harvester-Specific Configurations

**USGS Harvester Configuration:**

```python
HARVESTER_CONFIGS['usgs'] = {
    # Geographic overrides
    'geo_mode': env('HARVESTER_USGS_GEO_MODE', default=None),
    'allowed_countries': env.list('HARVESTER_USGS_ALLOWED_COUNTRIES', default=None),
    'allowed_bbox': env.list('HARVESTER_USGS_ALLOWED_BBOX', default=None, cast=float),
    
    # USGS-specific settings
    'api_endpoint': env('USGS_API_ENDPOINT', default='https://earthexplorer.usgs.gov/inventory/json'),
    'search_collections': env.list('USGS_SEARCH_COLLECTIONS', 
                                 default=['LANDSAT_8', 'LANDSAT_9', 'SENTINEL_2']),
    'max_results_per_query': env.int('USGS_MAX_RESULTS_PER_QUERY', default=10000),
    'cloud_cover_threshold': env.float('USGS_CLOUD_COVER_THRESHOLD', default=20.0),
    
    # Performance tuning for USGS
    'batch_size': env.int('HARVESTER_USGS_BATCH_SIZE', default=500),
    'max_concurrent_requests': env.int('HARVESTER_USGS_MAX_CONCURRENT', default=3),
    'request_timeout': env.int('HARVESTER_USGS_TIMEOUT', default=60)
}
```

**CMR Harvester Configuration:**

```python
HARVESTER_CONFIGS['cmr'] = {
    # Geographic overrides
    'geo_mode': env('HARVESTER_CMR_GEO_MODE', default=None),
    'allowed_countries': env.list('HARVESTER_CMR_ALLOWED_COUNTRIES', default=None),
    'allowed_bbox': env.list('HARVESTER_CMR_ALLOWED_BBOX', default=None, cast=float),
    
    # CMR-specific settings
    'cmr_endpoint': env('CMR_ENDPOINT', default='https://cmr.earthdata.nasa.gov/search'),
    'preferred_providers': env.list('CMR_PREFERRED_PROVIDERS', 
                                   default=['LAADS', 'LPDAAC_ECS', 'PODAAC']),
    'temporal_range_days': env.int('CMR_TEMPORAL_RANGE_DAYS', default=30),
    'include_granules': env.bool('CMR_INCLUDE_GRANULES', default=False),
    
    # Performance tuning for CMR
    'batch_size': env.int('HARVESTER_CMR_BATCH_SIZE', default=2000),
    'max_concurrent_requests': env.int('HARVESTER_CMR_MAX_CONCURRENT', default=8),
    'request_timeout': env.int('HARVESTER_CMR_TIMEOUT', default=45)
}
```

### Performance Configuration (HARVESTER_PERFORMANCE)

```python
HARVESTER_PERFORMANCE = {
    # HTTP session configuration
    'retry_backoff_factor': float(env('HARVESTER_RETRY_BACKOFF_FACTOR', default='0.5')),
    'max_retries': int(env('HARVESTER_MAX_RETRIES', default='5')),
    'timeout_seconds': int(env('HARVESTER_TIMEOUT_SECONDS', default='30')),
    'status_forcelist': env.list('HARVESTER_STATUS_FORCELIST', 
                               default=[429, 500, 502, 503, 504], cast=int),
    'allowed_methods': env.list('HARVESTER_ALLOWED_METHODS', 
                              default=['GET', 'HEAD']),
    
    # Connection pooling
    'pool_connections': int(env('HARVESTER_POOL_CONNECTIONS', default='10')),
    'pool_maxsize': int(env('HARVESTER_POOL_MAXSIZE', default='20')),
    'pool_block': env.bool('HARVESTER_POOL_BLOCK', default=False),
    
    # Rate limiting
    'requests_per_second': float(env('HARVESTER_REQUESTS_PER_SECOND', default='2.0')),
    'burst_requests': int(env('HARVESTER_BURST_REQUESTS', default='10')),
    'backoff_when_limited': env.bool('HARVESTER_BACKOFF_WHEN_LIMITED', default=True)
}
```

## Geographic Filtering Configuration

### Geographic Mode Settings

#### UK-Only Mode Configuration

```python
UK_ONLY_CONFIG = {
    'geo_mode': 'uk_only',
    'allowed_countries': ['GBR'],
    'allowed_bbox': [-8.0, 49.5, 2.0, 61.0]  # UK mainland and Northern Ireland
}

# Environment variable setup
export HARVESTER_ROLLOUT_STAGE=uk_only
export HARVESTER_DEFAULT_GEO_MODE=uk_only
export HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR
export HARVESTER_DEFAULT_ALLOWED_BBOX=-8.0,49.5,2.0,61.0
```

#### Regional Europe Mode Configuration

```python
REGIONAL_EUROPE_CONFIG = {
    'geo_mode': 'regional_europe',
    'allowed_countries': [
        # Western Europe
        'GBR', 'IRL', 'FRA', 'ESP', 'PRT', 'AND', 'MCO',
        # Central Europe  
        'DEU', 'AUT', 'CHE', 'LIE', 'NLD', 'BEL', 'LUX',
        # Northern Europe
        'DNK', 'SWE', 'NOR', 'FIN', 'ISL',
        # Eastern Europe
        'POL', 'CZE', 'SVK', 'HUN', 'SVN', 'HRV', 'BIH', 
        'SRB', 'MNE', 'MKD', 'ALB', 'BGR', 'ROU', 'MDA',
        # Baltic States
        'EST', 'LVA', 'LTU',
        # Southern Europe
        'ITA', 'SMR', 'VAT', 'MLT', 'GRC', 'CYP'
    ],
    'allowed_bbox': [-25.0, 34.0, 45.0, 72.0]  # Europe extent
}

# Environment variable setup
export HARVESTER_ROLLOUT_STAGE=regional_europe
export HARVESTER_DEFAULT_GEO_MODE=regional_europe
export HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR,IRL,FRA,DEU,ESP,ITA,NLD,BEL,CHE,AUT,PRT,DNK,SWE,NOR,FIN,POL,CZE,SVK,HUN,SVN,HRV,BGR,ROU,GRC,CYP,MLT,EST,LVA,LTU
export HARVESTER_DEFAULT_ALLOWED_BBOX=-25.0,34.0,45.0,72.0
```

#### Global Mode Configuration

```python
GLOBAL_CONFIG = {
    'geo_mode': 'global',
    'allowed_countries': None,  # No country restrictions
    'allowed_bbox': None        # No bounding box restrictions
}

# Environment variable setup
export HARVESTER_ROLLOUT_STAGE=global
export HARVESTER_DEFAULT_GEO_MODE=global
# No allowed_countries or allowed_bbox restrictions for global mode
```

### Custom Geographic Filters

You can define custom geographic filters for specific use cases:

```python
# Arctic Region Configuration
ARCTIC_CONFIG = {
    'geo_mode': 'custom_arctic',
    'allowed_countries': ['GRL', 'ISL', 'NOR', 'SWE', 'FIN', 'RUS', 'USA', 'CAN'],
    'allowed_bbox': [-180.0, 60.0, 180.0, 90.0]  # Arctic Circle and above
}

# Mediterranean Configuration  
MEDITERRANEAN_CONFIG = {
    'geo_mode': 'custom_mediterranean',
    'allowed_countries': ['ESP', 'FRA', 'MCO', 'ITA', 'SMR', 'VAT', 'SVN', 'HRV', 'BIH', 
                         'MNE', 'ALB', 'GRC', 'MKD', 'BGR', 'TUR', 'CYP', 'SYR', 'LBN', 
                         'ISR', 'EGY', 'LBY', 'TUN', 'DZA', 'MAR'],
    'allowed_bbox': [-6.0, 30.0, 42.0, 47.0]  # Mediterranean Basin
}
```

## Environment Variable Reference

### Core Configuration Variables

```bash
# Primary rollout configuration
HARVESTER_ROLLOUT_STAGE=uk_only                    # Current rollout stage
HARVESTER_EMERGENCY_LOCKDOWN=false                 # Emergency UK-only override

# Default harvester configuration
HARVESTER_DEFAULT_GEO_MODE=uk_only                 # Default geographic mode
HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR            # Default countries (comma-separated)
HARVESTER_DEFAULT_ALLOWED_BBOX=-8.0,49.5,2.0,61.0 # Default bounding box

# Performance configuration
HARVESTER_DEFAULT_BATCH_SIZE=1000                  # Default batch size
HARVESTER_DEFAULT_MAX_CONCURRENT=5                 # Default concurrent requests
HARVESTER_DEFAULT_TIMEOUT=30                       # Default timeout (seconds)
```

### USGS Harvester Variables

```bash
# USGS geographic overrides
HARVESTER_USGS_GEO_MODE=global                     # USGS-specific geographic mode
HARVESTER_USGS_ALLOWED_COUNTRIES=USA,CAN,MEX       # USGS-specific countries
HARVESTER_USGS_ALLOWED_BBOX=-180,-90,180,90        # USGS-specific bbox (global)

# USGS API configuration
USGS_API_ENDPOINT=https://earthexplorer.usgs.gov/inventory/json
USGS_SEARCH_COLLECTIONS=LANDSAT_8,LANDSAT_9,SENTINEL_2
USGS_MAX_RESULTS_PER_QUERY=10000
USGS_CLOUD_COVER_THRESHOLD=20.0

# USGS performance tuning
HARVESTER_USGS_BATCH_SIZE=500                      # USGS batch size
HARVESTER_USGS_MAX_CONCURRENT=3                    # USGS concurrent requests
HARVESTER_USGS_TIMEOUT=60                          # USGS timeout (seconds)
```

### CMR Harvester Variables

```bash
# CMR geographic overrides
HARVESTER_CMR_GEO_MODE=global                      # CMR-specific geographic mode
HARVESTER_CMR_ALLOWED_COUNTRIES=                   # No country restrictions for CMR
HARVESTER_CMR_ALLOWED_BBOX=                        # No bbox restrictions for CMR

# CMR API configuration
CMR_ENDPOINT=https://cmr.earthdata.nasa.gov/search
CMR_PREFERRED_PROVIDERS=LAADS,LPDAAC_ECS,PODAAC
CMR_TEMPORAL_RANGE_DAYS=30
CMR_INCLUDE_GRANULES=false

# CMR performance tuning
HARVESTER_CMR_BATCH_SIZE=2000                      # CMR batch size
HARVESTER_CMR_MAX_CONCURRENT=8                     # CMR concurrent requests
HARVESTER_CMR_TIMEOUT=45                           # CMR timeout (seconds)
```

### Performance Variables

```bash
# HTTP session configuration
HARVESTER_RETRY_BACKOFF_FACTOR=0.5                 # Retry backoff multiplier
HARVESTER_MAX_RETRIES=5                            # Maximum retry attempts
HARVESTER_TIMEOUT_SECONDS=30                       # Default request timeout
HARVESTER_STATUS_FORCELIST=429,500,502,503,504     # HTTP statuses to retry
HARVESTER_ALLOWED_METHODS=GET,HEAD                 # Allowed HTTP methods

# Connection pooling
HARVESTER_POOL_CONNECTIONS=10                      # Connection pool size
HARVESTER_POOL_MAXSIZE=20                          # Maximum pool size
HARVESTER_POOL_BLOCK=false                         # Block when pool exhausted

# Rate limiting
HARVESTER_REQUESTS_PER_SECOND=2.0                  # Requests per second limit
HARVESTER_BURST_REQUESTS=10                        # Burst request allowance
HARVESTER_BACKOFF_WHEN_LIMITED=true                # Backoff when rate limited
```

## Configuration Examples

### Development Environment

```bash
# development.env
HARVESTER_ROLLOUT_STAGE=uk_only
HARVESTER_DEFAULT_GEO_MODE=uk_only
HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR
HARVESTER_DEFAULT_ALLOWED_BBOX=-8.0,49.5,2.0,61.0
HARVESTER_DEFAULT_BATCH_SIZE=100
HARVESTER_DEFAULT_MAX_CONCURRENT=2
HARVESTER_DEFAULT_TIMEOUT=15
HARVESTER_REQUESTS_PER_SECOND=1.0
```

### Staging Environment

```bash
# staging.env
HARVESTER_ROLLOUT_STAGE=regional_europe
HARVESTER_DEFAULT_GEO_MODE=regional_europe
HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR,IRL,FRA,DEU,ESP,ITA,NLD,BEL,CHE,AUT,PRT,DNK,SWE,NOR,FIN,POL,CZE,SVK,HUN,SVN,HRV,BGR,ROU,GRC,CYP,MLT,EST,LVA,LTU
HARVESTER_DEFAULT_ALLOWED_BBOX=-25.0,34.0,45.0,72.0
HARVESTER_DEFAULT_BATCH_SIZE=500
HARVESTER_DEFAULT_MAX_CONCURRENT=4
HARVESTER_DEFAULT_TIMEOUT=30
HARVESTER_REQUESTS_PER_SECOND=1.5
```

### Production Environment

```bash
# production.env
HARVESTER_ROLLOUT_STAGE=global
HARVESTER_EMERGENCY_LOCKDOWN=false
HARVESTER_DEFAULT_GEO_MODE=global
# No country or bbox restrictions for global mode
HARVESTER_DEFAULT_BATCH_SIZE=1000
HARVESTER_DEFAULT_MAX_CONCURRENT=8
HARVESTER_DEFAULT_TIMEOUT=45
HARVESTER_REQUESTS_PER_SECOND=2.0

# Production-specific overrides
HARVESTER_USGS_GEO_MODE=global
HARVESTER_USGS_BATCH_SIZE=500
HARVESTER_USGS_MAX_CONCURRENT=3
HARVESTER_USGS_TIMEOUT=60

HARVESTER_CMR_GEO_MODE=global
HARVESTER_CMR_BATCH_SIZE=2000
HARVESTER_CMR_MAX_CONCURRENT=8
HARVESTER_CMR_TIMEOUT=45
```

## Testing and Validation

### Configuration Testing Command

The platform provides comprehensive configuration testing:

```bash
# Test harvester configuration
python manage.py test_harvester_configuration --mode=regional_europe

# Output example:
# ✓ Configuration loaded successfully
# ✓ Geographic filtering: regional_europe mode
# ✓ Allowed countries: 30 European countries
# ✓ Bounding box: [-25.0, 34.0, 45.0, 72.0]
# ✓ Performance settings validated
# ✓ HTTP session configuration valid
# ✓ Rate limiting configured properly
```

### Configuration Validation Procedures

```python
def validate_harvester_configuration(config_name='default'):
    """Comprehensive configuration validation."""
    
    # 1. Load configuration
    try:
        harvester = BaseHarvester(config_name)
        config = harvester.config
    except Exception as e:
        return {'valid': False, 'error': f'Configuration load failed: {e}'}
    
    # 2. Validate geographic settings
    geo_mode = config.get('geo_mode')
    if geo_mode not in ['uk_only', 'regional_europe', 'global']:
        return {'valid': False, 'error': f'Invalid geo_mode: {geo_mode}'}
    
    # 3. Validate country codes
    allowed_countries = config.get('allowed_countries')
    if allowed_countries:
        for country in allowed_countries:
            if len(country) != 3 or not country.isupper():
                return {'valid': False, 'error': f'Invalid country code: {country}'}
    
    # 4. Validate bounding box
    allowed_bbox = config.get('allowed_bbox')
    if allowed_bbox:
        if len(allowed_bbox) != 4:
            return {'valid': False, 'error': 'Bounding box must have 4 coordinates'}
        
        west, south, east, north = allowed_bbox
        if not (-180 <= west <= 180 and -180 <= east <= 180):
            return {'valid': False, 'error': 'Invalid longitude values in bbox'}
        if not (-90 <= south <= 90 and -90 <= north <= 90):
            return {'valid': False, 'error': 'Invalid latitude values in bbox'}
        if not (west < east and south < north):
            return {'valid': False, 'error': 'Invalid bbox: west>=east or south>=north'}
    
    # 5. Validate performance settings
    batch_size = config.get('batch_size', 1000)
    if not (1 <= batch_size <= 10000):
        return {'valid': False, 'error': f'Invalid batch_size: {batch_size}'}
    
    return {'valid': True, 'message': 'Configuration validation successful'}
```

### Testing Different Scenarios

```bash
# Test UK-only configuration
python manage.py test_harvester_configuration --mode=uk_only --validate-filtering

# Test Regional Europe configuration
python manage.py test_harvester_configuration --mode=regional_europe --test-countries=FRA,DEU,ITA

# Test Global configuration
python manage.py test_harvester_configuration --mode=global --performance-test

# Test custom configuration
python manage.py test_harvester_configuration --config-file=custom_arctic.json

# Test configuration inheritance
python manage.py test_harvester_configuration --harvester=usgs --show-inheritance
```

## Migration from Legacy Configuration

### Legacy Configuration Issues

The original system used hardcoded UK bounds and limited configuration options:

```python
# Legacy hardcoded configuration (DEPRECATED)
UK_BBOX = [-8.0, 49.0, 2.0, 61.0]  # Hardcoded UK bounding box
ALLOWED_COUNTRIES = ['GB']          # Hardcoded GB country code (ISO-2)

# Problems with legacy approach:
# 1. No support for other geographic regions
# 2. Hardcoded values not configurable via environment
# 3. ISO-2 country codes instead of ISO-3
# 4. No performance tuning options
# 5. No harvester-specific overrides
```

### Migration Steps

#### Step 1: Update Environment Variables

```bash
# OLD: Legacy environment variables (remove these)
unset UK_ONLY_MODE
unset HARDCODED_UK_BBOX
unset GB_COUNTRY_CODE

# NEW: Modern configuration variables
export HARVESTER_ROLLOUT_STAGE=uk_only
export HARVESTER_DEFAULT_GEO_MODE=uk_only
export HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR  # Note: ISO-3, not ISO-2
export HARVESTER_DEFAULT_ALLOWED_BBOX=-8.0,49.5,2.0,61.0
```

#### Step 2: Update Code References

```python
# OLD: Direct hardcoded values (replace these)
if bbox_intersects(dataset_bbox, [-8.0, 49.0, 2.0, 61.0]):
    process_dataset(dataset)

# NEW: Configuration-driven approach
harvester = BaseHarvester()
if harvester.passes_bbox_filter(*dataset_bbox):
    process_dataset(dataset)
```

#### Step 3: Validate Migration

```bash
# Validate migrated configuration
python manage.py validate_configuration_migration --from-legacy

# Test backward compatibility
python manage.py test_backward_compatibility --validate-all

# Performance comparison
python manage.py compare_performance --legacy-vs-new
```

### Backward Compatibility

The system maintains backward compatibility with legacy configuration:

```python
def ensure_backward_compatibility():
    """Maintain compatibility with legacy configuration patterns."""
    
    # Support legacy environment variables
    if 'UK_ONLY_MODE' in os.environ:
        warnings.warn('UK_ONLY_MODE is deprecated. Use HARVESTER_ROLLOUT_STAGE=uk_only', 
                     DeprecationWarning)
        os.environ['HARVESTER_ROLLOUT_STAGE'] = 'uk_only'
    
    # Convert ISO-2 to ISO-3 country codes
    if 'GB_COUNTRY_CODE' in os.environ:
        warnings.warn('GB country code deprecated. Use GBR (ISO-3)', DeprecationWarning)
        os.environ['HARVESTER_DEFAULT_ALLOWED_COUNTRIES'] = 'GBR'
```

## Troubleshooting Configuration Issues

### Common Configuration Problems

#### Invalid Geographic Mode
```bash
# Error: Invalid geo_mode value
# Symptom: ValueError: Unknown rollout stage: invalid_mode
# Solution: Use valid geo_mode values
export HARVESTER_DEFAULT_GEO_MODE=uk_only  # Valid: uk_only, regional_europe, global
```

#### Country Code Format Issues
```bash
# Error: Invalid country code format
# Symptom: Invalid country code: GB (should be GBR)
# Solution: Use ISO-3 country codes
export HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR,IRL,FRA  # Use ISO-3, not ISO-2
```

#### Bounding Box Validation Errors
```bash
# Error: Invalid bounding box coordinates
# Symptom: ValueError: west>=east or south>=north in bbox
# Solution: Ensure correct coordinate order and values
export HARVESTER_DEFAULT_ALLOWED_BBOX=-8.0,49.5,2.0,61.0  # west,south,east,north
```

#### Configuration Inheritance Issues
```bash
# Error: Harvester-specific config not applied
# Symptom: USGS harvester using default instead of specific config
# Solution: Ensure harvester-specific variables are set correctly
export HARVESTER_USGS_GEO_MODE=global  # Override for USGS harvester
```

### Diagnostic Commands

```bash
# Show current configuration
python manage.py show_harvester_configuration --harvester=default --detailed

# Validate all configurations
python manage.py validate_all_configurations --fix-issues

# Debug configuration inheritance
python manage.py debug_configuration_inheritance --harvester=usgs --verbose

# Test configuration changes
python manage.py test_configuration_change \
    --from-config=uk_only \
    --to-config=regional_europe \
    --simulate-load
```

### Configuration Health Checks

```python
def perform_configuration_health_check():
    """Comprehensive configuration health check."""
    
    health_report = {
        'overall_status': 'healthy',
        'checks': []
    }
    
    # Check 1: All harvesters have valid configuration
    for harvester_name in ['default', 'usgs', 'cmr']:
        try:
            harvester = BaseHarvester(harvester_name)
            validation_result = validate_harvester_configuration(harvester_name)
            health_report['checks'].append({
                'check': f'{harvester_name}_configuration',
                'status': 'pass' if validation_result['valid'] else 'fail',
                'message': validation_result.get('message', validation_result.get('error'))
            })
        except Exception as e:
            health_report['checks'].append({
                'check': f'{harvester_name}_configuration',
                'status': 'fail',
                'message': f'Configuration load failed: {e}'
            })
    
    # Check 2: Geographic consistency
    try:
        default_mode = HARVESTER_CONFIGS['default']['geo_mode']
        rollout_stage = env('HARVESTER_ROLLOUT_STAGE', default='uk_only')
        
        if default_mode != rollout_stage:
            health_report['checks'].append({
                'check': 'geographic_consistency',
                'status': 'warning',
                'message': f'Geo mode ({default_mode}) differs from rollout stage ({rollout_stage})'
            })
    except Exception as e:
        health_report['checks'].append({
            'check': 'geographic_consistency',
            'status': 'fail',
            'message': f'Geographic consistency check failed: {e}'
        })
    
    # Check 3: Performance settings
    performance_issues = []
    for harvester_name, config in HARVESTER_CONFIGS.items():
        batch_size = config.get('batch_size', 1000)
        timeout = config.get('request_timeout', 30)
        
        if batch_size > 5000:
            performance_issues.append(f'{harvester_name}: batch_size too large ({batch_size})')
        if timeout > 120:
            performance_issues.append(f'{harvester_name}: timeout too long ({timeout}s)')
    
    if performance_issues:
        health_report['checks'].append({
            'check': 'performance_settings',
            'status': 'warning',
            'message': '; '.join(performance_issues)
        })
    
    # Update overall status based on failures
    failed_checks = [check for check in health_report['checks'] if check['status'] == 'fail']
    if failed_checks:
        health_report['overall_status'] = 'unhealthy'
    
    return health_report
```

This comprehensive harvester configuration guide provides detailed information for configuring, testing, and troubleshooting the geographic filtering and performance settings of the GIS Data Platform. For operational procedures using these configurations, refer to the [Worldwide Coverage Rollout Guide](../deployment/worldwide-coverage-rollout.md).