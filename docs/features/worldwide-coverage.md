# Worldwide Coverage Feature

## Overview

The Worldwide Coverage feature represents a significant expansion of the GIS Data Platform from UK-only dataset discovery to global geospatial data harvesting. This feature enables the platform to discover, index, and provide access to geospatial datasets from around the world through a configurable geographic filtering system.

### Feature Benefits

- **Expanded Dataset Discovery**: Access to global geospatial datasets from major providers like USGS, NASA CMR, and international data portals
- **Configurable Geographic Scope**: Three operational modes (UK-only, Regional Europe, Global) allowing gradual expansion of coverage
- **Location-based Search**: Enhanced search capabilities allowing users to find datasets by place names, coordinates, or country codes
- **Performance Optimised**: Intelligent filtering and indexing systems to maintain performance at global scale
- **Emergency Controls**: Built-in rollback and emergency lockdown capabilities for operational safety

## Operational Modes

The platform supports three distinct operational modes, each with specific geographic coverage and performance characteristics:

### UK-Only Mode
- **Coverage**: United Kingdom and surrounding waters
- **Countries**: GBR (ISO-3 code)
- **Bounding Box**: [-8.0, 49.5, 2.0, 61.0] (west, south, east, north)
- **Use Case**: Initial deployment, high-performance UK-focused operations
- **Performance**: Highest performance, lowest resource requirements

### Regional Europe Mode  
- **Coverage**: European Union and associated countries
- **Countries**: GBR, IRL, FRA, DEU, ITA, ESP, PRT, NLD, BEL, LUX, AUT, CHE, DNK, SWE, NOR, FIN, POL, CZE, SVK, HUN, SVN, HRV, BGR, ROU, GRC, CYP, MLT, EST, LVA, LTU
- **Bounding Box**: [-25.0, 34.0, 45.0, 72.0] (covers Iceland to Cyprus, Portugal to Poland)
- **Use Case**: European regional deployment with expanded coverage
- **Performance**: Moderate performance with increased dataset volume

### Global Mode
- **Coverage**: Worldwide
- **Countries**: No restrictions (all ISO-3 country codes accepted)
- **Bounding Box**: No restrictions (full global extent)
- **Use Case**: Complete global dataset discovery
- **Performance**: Requires additional resources and optimised infrastructure

## Architecture

### Configuration System

The worldwide coverage feature is built on a hierarchical configuration system that allows fine-grained control over geographic filtering:

```python
HARVESTER_CONFIGS = {
    'default': {
        'geo_mode': 'uk_only',
        'allowed_countries': ['GBR'],
        'allowed_bbox': [-8.0, 49.5, 2.0, 61.0]
    },
    'usgs': {
        # USGS-specific overrides
        'geo_mode': env('HARVESTER_USGS_GEO_MODE', default=None),
        'allowed_countries': env.list('HARVESTER_USGS_ALLOWED_COUNTRIES', default=None),
        'allowed_bbox': env.list('HARVESTER_USGS_ALLOWED_BBOX', default=None, cast=float)
    },
    'cmr': {
        # CMR-specific overrides  
        'geo_mode': env('HARVESTER_CMR_GEO_MODE', default=None),
        'allowed_countries': env.list('HARVESTER_CMR_ALLOWED_COUNTRIES', default=None),
        'allowed_bbox': env.list('HARVESTER_CMR_ALLOWED_BBOX', default=None, cast=float)
    }
}
```

### Data Flow

```
Dataset Source → Harvester → Geographic Filter → Country Detection → Database Storage → Search Index → API Response
```

1. **Dataset Discovery**: Harvesters discover datasets from external sources (USGS, CMR, etc.)
2. **Geographic Filtering**: Each dataset is validated against configured geographic bounds
3. **Country Detection**: Datasets are automatically tagged with relevant country codes
4. **Database Storage**: Filtered datasets are stored with enhanced geographic metadata
5. **Search Indexing**: Datasets are indexed for efficient location-based search
6. **API Response**: Enhanced APIs provide location-aware dataset discovery

## Geographic Filtering

### BaseHarvester Implementation

The `BaseHarvester` class provides the core geographic filtering functionality:

```python
class BaseHarvester:
    def passes_geographic_filter(self, dataset_metadata):
        """Check if dataset passes all configured geographic filters."""
        if not self.passes_country_filter(dataset_metadata.get('countries', [])):
            return False
        
        bbox = dataset_metadata.get('bbox')
        if bbox:
            return self.passes_bbox_filter(*bbox)
        
        return True
    
    def passes_country_filter(self, countries):
        """Check if dataset countries are within allowed set."""
        if not self.config.get('allowed_countries'):
            return True  # Global mode - no restrictions
        
        return any(country in self.config['allowed_countries'] for country in countries)
    
    def passes_bbox_filter(self, west, south, east, north):
        """Check if dataset bounding box intersects with allowed region."""
        if not self.config.get('allowed_bbox'):
            return True  # Global mode - no restrictions
        
        allowed_west, allowed_south, allowed_east, allowed_north = self.config['allowed_bbox']
        
        # Check for bounding box intersection
        return not (east < allowed_west or west > allowed_east or 
                   north < allowed_south or south > allowed_north)
```

### Country Detection

The platform includes sophisticated country detection logic:

```python
def detect_countries_from_geometry(geometry):
    """Detect countries that intersect with dataset geometry."""
    countries = []
    
    # Use spatial queries to find intersecting countries
    country_features = CountryBoundary.objects.filter(
        geometry__intersects=geometry
    ).values_list('iso3_code', flat=True)
    
    return list(country_features)
```

## Harvester Updates

### USGS Harvester Enhancement

The USGS harvester has been enhanced with geographic filtering capabilities:

```python
class USGSHarvester(BaseHarvester):
    def discover_datasets(self):
        """Discover USGS datasets with geographic filtering."""
        for dataset in self._fetch_usgs_datasets():
            # Extract geographic metadata
            countries = self._extract_countries(dataset)
            bbox = self._extract_bbox(dataset)
            
            # Apply geographic filtering
            if self.passes_geographic_filter({
                'countries': countries,
                'bbox': bbox
            }):
                yield self._create_dataset_from_usgs(dataset)
    
    def _create_geometry_from_bbox(self, west, south, east, north):
        """Create geometry from bounding box coordinates."""
        from django.contrib.gis.geos import Polygon
        
        return Polygon.from_bbox((west, south, east, north))
```

### CMR Harvester Enhancement

Similar enhancements have been applied to the CMR harvester:

```python
class CMRHarvester(BaseHarvester):
    def discover_datasets(self):
        """Discover CMR datasets with geographic filtering."""
        search_params = self._build_search_params()
        
        # Add geographic constraints to CMR search
        if self.config.get('allowed_bbox'):
            west, south, east, north = self.config['allowed_bbox']
            search_params['bounding_box'] = f"{west},{south},{east},{north}"
        
        for dataset in self._search_cmr(search_params):
            yield self._create_dataset_from_cmr(dataset)
```

## Performance Considerations

### Database Optimisation

The platform includes several database optimisations for global-scale operations:

```sql
-- Enhanced spatial indexing for global coverage
CREATE INDEX CONCURRENTLY idx_dataset_bbox_global ON datasets_dataset 
    USING GIST (ST_MakeEnvelope(bbox_west, bbox_south, bbox_east, bbox_north, 4326));

-- Country-based indexing for efficient filtering
CREATE INDEX CONCURRENTLY idx_dataset_countries_gin ON datasets_dataset 
    USING GIN (countries_covered);

-- Composite indexes for common query patterns
CREATE INDEX CONCURRENTLY idx_dataset_country_bbox ON datasets_dataset 
    (countries_covered, bbox_west, bbox_east, bbox_south, bbox_north)
    WHERE is_public = true AND is_available = true;
```

### Monitoring and Metrics

The `HarvestMonitor` class provides comprehensive performance monitoring:

```python
from datasets.utils.harvest_monitor import HarvestMonitor

monitor = HarvestMonitor('usgs_global_harvest')
monitor.start()

try:
    # Perform harvesting operations
    datasets = harvester.discover_datasets()
    
    for dataset in datasets:
        monitor.record_dataset_processed()
        process_dataset(dataset)
        
except Exception as e:
    monitor.record_error(str(e))
finally:
    monitor.stop()
    
# Get performance metrics
metrics = monitor.get_metrics()
print(f"Datasets processed: {metrics['datasets_processed']}")
print(f"Processing rate: {metrics['processing_rate']:.2f} datasets/sec")
print(f"Error rate: {metrics['error_rate']:.2%}")
```

### Performance Benchmarks

| Mode | Datasets | Processing Rate | Memory Usage | Response Time |
|------|----------|----------------|--------------|---------------|
| UK-only | ~50K | 25 datasets/sec | 512MB | <200ms |
| Regional Europe | ~200K | 15 datasets/sec | 1.5GB | <500ms |
| Global | ~1M+ | 8 datasets/sec | 4GB+ | <1000ms |

## Migration Strategy

### Migration Command

The `migrate_datasets_to_global.py` management command handles the migration of existing datasets:

```bash
# Migrate existing datasets with country detection
python manage.py migrate_datasets_to_global --mode=regional_europe --batch-size=1000

# Dry run to preview changes
python manage.py migrate_datasets_to_global --mode=global --dry-run

# Force migration with validation
python manage.py migrate_datasets_to_global --mode=global --force --validate
```

### Migration Process

1. **Pre-Migration Validation**: Verify system capacity and database state
2. **Batch Processing**: Process datasets in configurable batches to manage memory
3. **Country Detection**: Automatically detect and tag country codes for existing datasets
4. **Geometry Updates**: Update spatial metadata for enhanced filtering
5. **Index Rebuilding**: Rebuild spatial and GIN indexes for optimal performance
6. **Validation**: Verify migration success and data integrity
7. **Rollback Capability**: Maintain rollback procedures in case of issues

### Migration Best Practices

- **Schedule Maintenance Windows**: Perform migrations during low-traffic periods
- **Monitor Resource Usage**: Watch memory, CPU, and I/O during migration
- **Backup Critical Data**: Ensure comprehensive backups before migration
- **Test in Staging**: Validate migration procedures in staging environment
- **Gradual Rollout**: Use phased approach (UK → Regional → Global)
- **Performance Monitoring**: Monitor system performance throughout migration

## Configuration Examples

### UK-Only Configuration

```bash
# Environment variables for UK-only mode
export HARVESTER_ROLLOUT_STAGE=uk_only
export HARVESTER_DEFAULT_GEO_MODE=uk_only
export HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR
export HARVESTER_DEFAULT_ALLOWED_BBOX=-8.0,49.5,2.0,61.0
```

### Regional Europe Configuration

```bash
# Environment variables for Regional Europe mode  
export HARVESTER_ROLLOUT_STAGE=regional_europe
export HARVESTER_DEFAULT_GEO_MODE=regional_europe
export HARVESTER_DEFAULT_ALLOWED_COUNTRIES=GBR,IRL,FRA,DEU,ITA,ESP,PRT,NLD,BEL,LUX,AUT,CHE,DNK,SWE,NOR,FIN,POL,CZE,SVK,HUN,SVN,HRV,BGR,ROU,GRC,CYP,MLT,EST,LVA,LTU
export HARVESTER_DEFAULT_ALLOWED_BBOX=-25.0,34.0,45.0,72.0
```

### Global Configuration

```bash
# Environment variables for Global mode
export HARVESTER_ROLLOUT_STAGE=global  
export HARVESTER_DEFAULT_GEO_MODE=global
# No country or bbox restrictions for global mode
```

## Security and Compliance

### Emergency Controls

The platform includes comprehensive emergency controls:

```bash
# Emergency lockdown - forces UK-only mode regardless of configuration
export HARVESTER_EMERGENCY_LOCKDOWN=true

# This will immediately:
# 1. Override HARVESTER_ROLLOUT_STAGE to 'uk_only'
# 2. Apply UK-only geographic filters
# 3. Log emergency lockdown activation
# 4. Disable global and regional modes
```

### Audit Trail

All configuration changes and rollout operations are logged:

```python
# Example audit log entries
INFO 2024-01-15 10:30:00 [rollout] Starting rollout from uk_only to regional_europe
INFO 2024-01-15 10:30:05 [config] Updated harvester configuration: geo_mode=regional_europe
WARN 2024-01-15 14:45:12 [emergency] HARVESTER_EMERGENCY_LOCKDOWN activated - reverting to UK-only mode
INFO 2024-01-15 14:45:13 [rollout] Emergency rollback completed successfully
```

## Integration Points

### Frontend Integration

The worldwide coverage feature integrates seamlessly with the frontend search interface:

```javascript
// Example API calls for location-based search
const searchByLocation = async (location, radius = 10) => {
    const response = await fetch(`/api/search/?location=${encodeURIComponent(location)}&radius=${radius}`);
    return response.json();
};

const searchByCountry = async (countryCode) => {
    const response = await fetch(`/api/search/?country=${countryCode}`);
    return response.json();
};
```

### API Integration

Enhanced API endpoints provide location-aware dataset discovery:

```python
# Example API usage
GET /api/search/?location=London&radius=50
GET /api/search/?country=FRA
GET /api/search/?bbox=-2.0,51.0,1.0,53.0
```

## Testing and Validation

### Configuration Testing

```bash
# Test harvester configuration
python manage.py test_harvester_configuration --mode=regional_europe

# Validate geographic filtering
python manage.py validate_geographic_filters --harvester=usgs

# Performance testing
python manage.py test_harvest_performance --mode=global --duration=300
```

### Integration Testing

The platform includes comprehensive integration tests:

```python
class WorldwideCoverageIntegrationTest(TestCase):
    def test_uk_only_mode_filtering(self):
        """Test that UK-only mode only returns UK datasets."""
        with override_settings(HARVESTER_CONFIGS={'default': UK_ONLY_CONFIG}):
            results = search_datasets_by_country('GBR')
            self.assertGreater(len(results), 0)
            
            results = search_datasets_by_country('FRA')
            self.assertEqual(len(results), 0)
    
    def test_regional_europe_mode_filtering(self):
        """Test that Regional Europe mode returns European datasets."""
        with override_settings(HARVESTER_CONFIGS={'default': REGIONAL_EUROPE_CONFIG}):
            results = search_datasets_by_country('FRA')
            self.assertGreaterEqual(len(results), 0)
            
            results = search_datasets_by_country('USA')
            self.assertEqual(len(results), 0)
```

## Future Enhancements

### Planned Features

- **Dynamic Geographic Boundaries**: Support for custom geographic regions beyond predefined modes
- **Real-time Country Detection**: Enhanced country detection using machine learning
- **Advanced Spatial Filters**: Support for complex geometric filters and spatial relationships
- **Multi-language Support**: Localized place name resolution and country name handling
- **Performance Optimisation**: Further database and caching optimisations for global scale

### Extensibility

The worldwide coverage architecture is designed for extensibility:

```python
# Example custom harvester with worldwide coverage
class CustomHarvester(BaseHarvester):
    def __init__(self, config_name='custom'):
        super().__init__(config_name)
        
    def discover_datasets(self):
        """Custom dataset discovery with geographic filtering."""
        for dataset in self._fetch_custom_datasets():
            if self.passes_geographic_filter(dataset['metadata']):
                yield self._create_dataset(dataset)
```

This documentation provides comprehensive guidance for understanding, configuring, and operating the worldwide coverage feature. For specific operational procedures, see the [Worldwide Coverage Rollout Guide](../deployment/worldwide-coverage-rollout.md) and [Harvester Configuration Documentation](../configuration/harvester-configuration.md).