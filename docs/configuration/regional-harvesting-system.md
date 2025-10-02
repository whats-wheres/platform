# Regional Harvesting System Guide

## Overview

The Regional Harvesting System provides a flexible, database-driven approach to geographical data harvesting that eliminates container dependencies while supporting UN M49 regional standards, country-specific operations, and comprehensive audit logging.

This system replaces the previous container-dependent harvesting approach with a management command-based system that operates independently of container environments.

## Key Features

### 🌍 Comprehensive Regional Support
- **UN M49 Regional Standards**: Full support for continental and sub-regional codes
- **Flexible Country Resolution**: Support for country names, ISO codes, and common aliases
- **Custom Regional Definitions**: Database-driven regional configuration
- **Global Operations**: Support for worldwide harvesting operations

### 🔧 Container Independence
- **Management Command Based**: Direct Django management commands
- **No Container Restarts**: Configuration changes without infrastructure changes
- **Database-Driven Configuration**: Regional definitions stored in database
- **Runtime Flexibility**: Change target regions without deployment

### 📊 Comprehensive Logging
- **Operation Tracking**: Detailed logs for every harvest operation
- **Performance Metrics**: Timing, success rates, and resource usage
- **Audit Trail**: Complete history of regional operations
- **Django Admin Integration**: Web-based operation monitoring

## Architecture Components

### Database Models

#### HarvestRegion Model
```python
class HarvestRegion(models.Model):
    """
    Regional definitions using UN M49 standards with hierarchical support.
    """
    code = models.CharField(max_length=10, choices=REGIONAL_CODES)
    name = models.CharField(max_length=100)
    region_type = models.CharField(max_length=20, choices=REGION_TYPES)
    parent = models.ForeignKey('self', null=True, blank=True)
    country_codes = models.JSONField(default=list)  # ISO 3166-1 alpha-3 codes
    
    # Geographic boundaries (optional)
    bbox_north/south/east/west = models.DecimalField(...)
    geometry = gis_models.MultiPolygonField(null=True, blank=True)
    
    # Configuration flags
    is_active = models.BooleanField(default=True)
    enable_harvesting = models.BooleanField(default=True)
```

#### RegionalHarvestLog Model
```python
class RegionalHarvestLog(models.Model):
    """
    Comprehensive logging for harvest operations with performance metrics.
    """
    region = models.ForeignKey(HarvestRegion, on_delete=models.CASCADE)
    harvester_type = models.CharField(max_length=50)
    operation_type = models.CharField(max_length=30, choices=OPERATION_TYPES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    
    # Performance metrics
    datasets_discovered = models.PositiveIntegerField(default=0)
    datasets_updated = models.PositiveIntegerField(default=0) 
    datasets_failed = models.PositiveIntegerField(default=0)
    duration_seconds = models.FloatField(null=True, blank=True)
    
    # Detailed logging
    countries_processed = models.JSONField(default=list)
    harvest_config = models.JSONField(default=dict)
    log_messages = models.JSONField(default=list)
```

### Enhanced CountryMapper

The CountryMapper has been enhanced with comprehensive country name resolution:

```python
class CountryMapper:
    # Comprehensive alias mapping
    COUNTRY_NAME_ALIASES = {
        'uk': 'GBR', 'britain': 'GBR', 'united kingdom': 'GBR',
        'usa': 'USA', 'united states': 'USA', 'america': 'USA',
        'russia': 'RUS', 'russian federation': 'RUS',
        # ... over 100 common aliases and variations
    }
    
    def resolve_country_identifier(self, identifier: str) -> Optional[str]:
        """Resolve any country identifier to alpha-3 code."""
        # Handles names, aliases, alpha-2, alpha-3 codes
```

### Regional Harvesting Command

The `harvest_by_region` management command provides comprehensive regional harvesting:

```python
# Regional harvesting examples
python manage.py harvest_by_region --region EU --harvesters usgs os
python manage.py harvest_by_region --countries "UK,USA,Germany" --harvesters usgs
python manage.py harvest_by_region --region GLOBAL --harvesters usgs --dry-run
```

## UN M49 Regional Standards Support

### Continental Regions

| Code | Region Name | Countries |
|------|-------------|-----------|
| EU   | Europe      | 47 countries |
| AS   | Asia        | 50 countries |
| AF   | Africa      | 54 countries |
| NA   | North America | 23 countries |
| SA   | South America | 14 countries |
| OC   | Oceania     | 27 countries |
| AN   | Antarctica  | Research territories |

### Sub-Regional Support

**Europe Sub-regions:**
- WE (Western Europe): GBR, FRA, DEU, NLD, BEL, LUX, CHE, AUT, IRL
- EE (Eastern Europe): POL, CZE, SVK, HUN, BGR, ROU, SRB, HRV, SVN
- NE (Northern Europe): DNK, SWE, NOR, FIN, ISL, EST, LVA, LTU
- SE (Southern Europe): ITA, ESP, PRT, GRC, MLT, CYP, SMR, VAT, AND, MCO

**Asia Sub-regions:**
- EA (Eastern Asia): CHN, JPN, KOR, PRK, MNG, HKG, MAC, TWN
- SA_AS (Southern Asia): IND, PAK, BGD, LKA, NPL, BTN, MDV, AFG
- SEA (South-Eastern Asia): IDN, THA, VNM, PHL, MYS, SGP, MMR, KHM, LAO, BRN
- WA (Western Asia): TUR, SAU, IRN, IRQ, ISR, JOR, LBN, SYR, YEM, OMN
- CA (Central Asia): KAZ, UZB, TKM, KGZ, TJK

## Usage Guide

### Basic Regional Harvesting

#### Harvest by Continental Region
```bash
# Harvest European datasets
python manage.py harvest_by_region --region EU --harvesters usgs os

# Harvest Asian datasets with USGS only
python manage.py harvest_by_region --region AS --harvesters usgs

# Global harvest with all harvesters
python manage.py harvest_by_region --region GLOBAL --harvesters usgs os osm
```

#### Harvest by Country List
```bash
# Using country names
python manage.py harvest_by_region --countries "United Kingdom,Germany,France" --harvesters usgs

# Using ISO codes (alpha-2 or alpha-3)
python manage.py harvest_by_region --countries "GBR,DEU,FRA" --harvesters usgs os

# Using common aliases
python manage.py harvest_by_region --countries "UK,USA,Russia" --harvesters usgs
```

### Advanced Operations

#### Dry Run Mode
```bash
# Preview what would be harvested
python manage.py harvest_by_region --region EU --harvesters usgs --dry-run

# Output shows:
# Target countries: GBR, DEU, FRA, ITA, ESP, ...
# Harvesters: usgs
# Operation type: full_harvest
# Estimated datasets: 50-500 (varies by harvester)
```

#### Operation Types
```bash
# Full harvest (default)
python manage.py harvest_by_region --region NA --operation-type full_harvest

# Incremental harvest (updates only)
python manage.py harvest_by_region --region EU --operation-type incremental_harvest

# Metadata refresh (no new downloads)
python manage.py harvest_by_region --region AS --operation-type metadata_refresh
```

#### Performance Tuning
```bash
# Limit results per harvester
python manage.py harvest_by_region --region EU --max-results 500

# Set timeout (seconds)
python manage.py harvest_by_region --region EU --timeout 1800

# Enable verbose logging
python manage.py harvest_by_region --region EU --verbose

# Log performance metrics
python manage.py harvest_by_region --region EU --log-performance
```

### Country Name Resolution

The system supports multiple country identifier formats:

#### Direct ISO Codes
```bash
# Alpha-3 codes (recommended)
--countries "GBR,USA,DEU,FRA,JPN"

# Alpha-2 codes (auto-converted)
--countries "GB,US,DE,FR,JP"
```

#### Country Names
```bash
# Official names
--countries "United Kingdom,United States,Germany,France,Japan"

# Common names
--countries "Britain,America,Deutschland,République française,日本"
```

#### Common Aliases
```bash
# Popular aliases
--countries "UK,USA,Russia,South Korea,Czech Republic"

# Alternative names
--countries "Britain,America,USSR,ROK,Czechia"

# Historical names (where applicable)
--countries "Great Britain,Soviet Union,East Germany,Yugoslavia"
```

## Django Admin Integration

### Regional Management

Access the Django Admin at `http://localhost/admin/` with credentials:
- **Username**: admin
- **Password**: admin123

#### HarvestRegion Administration

**List View Features:**
- Filter by region type, active status, harvesting enabled
- Search by region name, code, or description  
- Sort by creation date, country count
- Bulk enable/disable harvesting

**Detail View Features:**
- Hierarchical region relationships
- Geographic boundary configuration
- Country code management (JSON field)
- Harvest operation history (inline)

#### RegionalHarvestLog Monitoring

**Operation Tracking:**
- Real-time status monitoring
- Performance metrics dashboard
- Success rate calculations
- Duration and timing information

**Filtering and Search:**
- Filter by status, harvester type, operation type
- Search by region, harvester, error details
- Date-based filtering with hierarchy

**Performance Analysis:**
- API request counts
- Data processing volumes
- Error rate tracking
- Duration analysis

### Admin Interface Examples

#### Creating a Custom Region
```python
# Via Django Admin or management command
region = HarvestRegion.objects.create(
    code='CUSTOM_NORDIC',
    name='Nordic Countries',
    region_type='custom',
    country_codes=['DNK', 'SWE', 'NOR', 'FIN', 'ISL'],
    description='Custom Nordic region for specialized harvesting',
    is_active=True,
    enable_harvesting=True
)
```

#### Monitoring Harvest Operations
```python
# Recent harvest operations
recent_logs = RegionalHarvestLog.objects.filter(
    started_at__gte=timezone.now() - timedelta(days=7)
).select_related('region').order_by('-started_at')

for log in recent_logs:
    print(f"{log.region.name}: {log.harvester_type} - {log.status}")
    print(f"  Duration: {log.get_duration_display()}")
    print(f"  Success rate: {log.success_rate}%")
    print(f"  Countries: {', '.join(log.countries_processed[:5])}")
```

## Configuration Integration

### Settings Configuration

The regional system integrates with existing harvester configuration:

```python
# settings.py additions
HARVESTER_CONFIGS = {
    'usgs': {
        'rate_limit_requests_per_minute': 60,
        'request_timeout_seconds': 30,
        'supports_geographic_filtering': True,
        # ... existing config
    }
}

HARVESTER_PERFORMANCE = {
    'enable_monitoring': True,
    'log_slow_requests_threshold_seconds': 5.0,
    'enable_request_metrics': True,
    # ... performance settings
}

# Regional harvesting specific settings
HARVESTER_ENABLE_REGIONAL_HARVESTING = True
HARVESTER_DEFAULT_REGION = 'global'
HARVESTER_MAX_CONCURRENT_REGIONAL_OPERATIONS = 3
HARVESTER_REGIONAL_OPERATION_TIMEOUT_MINUTES = 120
```

### Environment Variables

Regional harvesting supports environment-based configuration:

```bash
# Enable regional harvesting
export HARVESTER_ENABLE_REGIONAL_HARVESTING=true

# Default region for operations
export HARVESTER_DEFAULT_REGION=EU

# Performance limits
export HARVESTER_MAX_CONCURRENT_REGIONAL_OPERATIONS=3
export HARVESTER_REGIONAL_OPERATION_TIMEOUT_MINUTES=120
```

## Migration from Container-Based System

### Legacy System Issues

The previous container-dependent system had several limitations:

❌ **Container Coupling**: Required container restarts for configuration changes
❌ **Limited Flexibility**: Fixed geographic boundaries per container
❌ **Poor Monitoring**: Limited visibility into harvest operations
❌ **Scalability Issues**: Container resource constraints
❌ **Complex Deployment**: Multiple containers for different regions

### New System Advantages

✅ **Container Independence**: No container restarts required
✅ **Dynamic Configuration**: Database-driven regional definitions
✅ **Comprehensive Logging**: Full audit trail and performance metrics
✅ **Flexible Targeting**: Support for any regional combination
✅ **Admin Interface**: Web-based monitoring and management
✅ **UN Standards Compliance**: Proper regional code standards

### Migration Steps

#### 1. Database Migration
```bash
# Apply new model migrations
python manage.py migrate datasets

# Verify models are available
python manage.py shell -c "from datasets.models import HarvestRegion, RegionalHarvestLog; print('Models loaded successfully')"
```

#### 2. Populate Regional Data
```bash
# Create initial regional definitions (management command to be created)
python manage.py populate_harvest_regions --standards=un_m49

# Verify regional data
python manage.py shell -c "
from datasets.models import HarvestRegion
print(f'Loaded {HarvestRegion.objects.count()} regions')
for region in HarvestRegion.objects.filter(region_type='continent'):
    print(f'- {region.name} ({region.code}): {region.get_country_count()} countries')
"
```

#### 3. Update Harvesting Scripts
```bash
# OLD: Container-based harvesting (remove these)
# docker-compose run harvester-eu python manage.py harvest_usgs
# docker-compose run harvester-us python manage.py harvest_usgs --country=USA

# NEW: Regional harvesting commands
python manage.py harvest_by_region --region EU --harvesters usgs
python manage.py harvest_by_region --countries USA --harvesters usgs
```

#### 4. Configuration Updates
```bash
# Remove container-specific environment files
rm -f docker/harvester-eu.env
rm -f docker/harvester-us.env
rm -f docker/harvester-asia.env

# Update main configuration
# Use existing HARVESTER_CONFIGS in settings.py
# Add regional-specific settings as needed
```

### Backwards Compatibility

The system maintains compatibility with existing harvester interfaces:

```python
# Existing harvesters work with new regional configuration
regional_config = {
    'geo_mode': 'regional',
    'allowed_countries': ['GBR', 'DEU', 'FRA'],
    'enable_regional_filtering': True,
}

harvester = USGSHarvester(config=regional_config)
results = harvester.harvest()
```

## Performance and Monitoring

### Performance Metrics

The system tracks comprehensive performance metrics:

```python
class RegionalHarvestLog:
    # Timing metrics
    duration_seconds: float
    started_at: datetime
    completed_at: datetime
    
    # Volume metrics  
    datasets_discovered: int
    datasets_updated: int
    datasets_failed: int
    api_requests_made: int
    data_processed_mb: Decimal
    
    # Success metrics
    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage."""
        total = self.datasets_discovered
        if total == 0:
            return 0
        return round((self.datasets_updated / total) * 100, 1)
```

### Monitoring Dashboard

Access monitoring through Django Admin:

1. **Regional Harvest Logs** - View all harvest operations
2. **Filter by Status** - Monitor failed/running operations
3. **Performance Analysis** - Duration and success rate trends
4. **Country Coverage** - Which countries were processed

### Alerting and Health Checks

```python
# Example health check script
def check_regional_harvest_health():
    """Monitor regional harvest system health."""
    recent_failures = RegionalHarvestLog.objects.filter(
        status='failed',
        started_at__gte=timezone.now() - timedelta(hours=24)
    ).count()
    
    long_running = RegionalHarvestLog.objects.filter(
        status='running',
        started_at__lte=timezone.now() - timedelta(hours=4)
    ).count()
    
    if recent_failures > 5:
        send_alert(f"High failure rate: {recent_failures} failures in 24h")
    
    if long_running > 0:
        send_alert(f"Long-running operations detected: {long_running}")
```

## Troubleshooting Guide

### Common Issues

#### Country Resolution Failures
```bash
# Problem: "Could not resolve country: XYZ"
# Solution: Check country name/code format

# Debug country resolution
python manage.py shell -c "
from datasets.harvesters.country_mapper import CountryMapper
mapper = CountryMapper()
print(mapper.resolve_country_identifier('XYZ'))
"
```

#### Region Not Found
```bash
# Problem: "Region ABC not found in database"
# Solution: Check available regions or create custom region

# List available regions
python manage.py shell -c "
from datasets.models import HarvestRegion
for region in HarvestRegion.objects.all():
    print(f'{region.code}: {region.name}')
"
```

#### Harvester Initialization Failures
```bash
# Problem: "Failed to initialize harvester"
# Solution: Check harvester configuration and dependencies

# Test harvester configuration
python manage.py test_harvester_configuration --harvester=usgs --verbose
```

### Debug Commands

```bash
# Show resolved countries for region
python manage.py harvest_by_region --region EU --dry-run --verbose

# Test country name resolution
python manage.py shell -c "
from datasets.harvesters.country_mapper import CountryMapper
mapper = CountryMapper()
test_names = ['UK', 'Germany', 'People\\'s Republic of China', 'USA']
for name in test_names:
    result = mapper.resolve_country_identifier(name)
    print(f'{name} -> {result}')
"

# Monitor active harvest operations
python manage.py shell -c "
from datasets.models import RegionalHarvestLog
active = RegionalHarvestLog.objects.filter(status='running')
print(f'{active.count()} active operations')
for op in active:
    print(f'- {op.region.name}: {op.harvester_type} ({op.started_at})')
"
```

### Performance Tuning

#### Optimize for Large Regions
```bash
# For global or large regional harvests
python manage.py harvest_by_region \
    --region GLOBAL \
    --harvesters usgs \
    --max-results 2000 \
    --timeout 7200 \
    --log-performance
```

#### Batch Processing
```bash
# Process regions sequentially to avoid resource conflicts
for region in EU AS NA SA AF OC; do
    python manage.py harvest_by_region --region $region --harvesters usgs
    sleep 300  # 5 minute delay between regions
done
```

## Security Considerations

### Access Control

- Regional harvesting requires Django admin or management command access
- Production deployments should restrict management command execution
- Audit logs track all harvest operations with user context

### Data Privacy

- Regional logs contain country lists but no personal data
- Harvest configurations are stored securely in database
- API credentials managed through existing harvester configuration

### Rate Limiting

Regional harvesting respects existing rate limiting:

```python
# Existing rate limiting applies to regional operations
HARVESTER_PERFORMANCE = {
    'requests_per_second': 2.0,
    'burst_requests': 10,
    'backoff_when_limited': True
}
```

## Future Enhancements

### Planned Features

1. **Automated Regional Updates**
   - Scheduled regional harvesting via Django-Q or Celery
   - Smart region detection based on data source availability

2. **Enhanced Monitoring**
   - Grafana dashboard integration
   - Real-time operation monitoring
   - Performance trend analysis

3. **Geographic Optimization**
   - Spatial indexing for region boundaries
   - Automated country detection from coordinates
   - Regional load balancing

4. **API Integration**
   - REST API for regional harvest operations
   - Webhook notifications for operation completion
   - External system integration

### Extension Points

The system is designed for extensibility:

```python
# Custom region types
class CustomRegionType(HarvestRegion):
    class Meta:
        proxy = True
    
    def get_custom_countries(self):
        # Custom logic for country resolution
        pass

# Custom harvest strategies
class CustomHarvestStrategy:
    def should_harvest_country(self, country_code, harvester_type):
        # Custom harvesting logic
        pass
```

---

This regional harvesting system provides a robust, flexible foundation for geographical data harvesting that eliminates container dependencies while providing comprehensive monitoring and UN standards compliance. The system is designed to scale from single-country operations to global harvesting with full audit capabilities.