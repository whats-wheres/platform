# Dataset Extent Detection System

## Overview

The Dataset Extent Detection System provides automatic, scalable detection of appropriate geographic extents for datasets from various global data providers. This system addresses the critical need to correctly represent dataset geographic coverage without manual configuration for each dataset.

## Problem Statement

Prior to this system, global datasets were incorrectly assigned limited regional bounding boxes (e.g., UK-only coverage for SRTM global elevation data). This led to:

- Inaccurate visual representation on maps (e.g., Seychelles coordinates showing up for UK data)
- Misleading search results for users looking for global coverage
- Manual configuration overhead for each new dataset
- Poor scalability for future global data providers (ESA, JAXA, commercial providers)

## Architecture

### Core Components

1. **ExtentDetectionService** (`gis_data_platform/api/datasets/extent_detection.py`)
   - Main service class providing extent detection functionality
   - Configurable strategy chain with fallbacks
   - Caching layer for performance optimisation

2. **BaseHarvester Integration** (`gis_data_platform/api/datasets/harvesters/base_harvester.py`)
   - `get_dataset_extent()` method for extent detection
   - `create_dataset_geometry()` method for WKT geometry creation
   - Automatic integration with all harvester implementations

3. **Configuration Module** (within `extent_detection.py`)
   - Dataset-specific extent overrides
   - Provider-specific defaults
   - Keyword pattern matching rules

### Detection Strategies

The system employs a hierarchical strategy chain with intelligent fallbacks:

#### 1. Cache Strategy
- **Purpose**: Performance optimisation
- **Cache Duration**: 24 hours
- **Cache Keys**: `dataset_extent:{external_id}`
- **Metadata**: Includes detection method and timestamp

#### 2. Configuration Lookup Strategy
- **Purpose**: Authoritative extent data for known datasets
- **Coverage**: Major datasets with well-documented extents
- **Examples**:
  - `usgs-srtm-global-30m`: `[-180.0, -56.0, 180.0, 60.0]` (SRTM coverage: 60°N to 56°S)
  - `usgs-aster-gdem-v3`: `[-180.0, -83.0, 180.0, 83.0]` (ASTER coverage: 83°N to 83°S)
  - `usgs-landsat-collection-2`: `[-180.0, -82.0, 180.0, 82.0]` (Landsat coverage: ~82°N to 82°S)

#### 3. API Query Strategy (Phase 2)
- **Purpose**: Real-time extent detection from authoritative APIs
- **Planned Integrations**:
  - NASA Common Metadata Repository (CMR)
  - ESA STAC Catalogue
  - USGS M2M API
- **Current Status**: Placeholder implementation, returns None

#### 4. Keyword Detection Strategy
- **Purpose**: Pattern-based extent detection from dataset titles/descriptions
- **Method**: Regular expression matching against configurable patterns
- **Examples**:
  - `\bglobal\b` → `[-180.0, -90.0, 180.0, 90.0]`
  - `\bsrtm\b` → `[-180.0, -56.0, 180.0, 60.0]`
  - `\blandsat\b` → `[-180.0, -82.0, 180.0, 82.0]`

#### 5. Provider Default Strategy
- **Purpose**: Reasonable defaults based on data provider
- **Provider Mapping**:
  - NASA: Global coverage `[-180.0, -90.0, 180.0, 90.0]`
  - ESA: Near-global coverage `[-180.0, -84.0, 180.0, 84.0]`
  - USGS: Global coverage `[-180.0, -90.0, 180.0, 90.0]`

#### 6. Global Fallback Strategy
- **Purpose**: Ultimate fallback ensuring system never fails
- **Extent**: Global coverage `[-180.0, -90.0, 180.0, 90.0]`
- **Logging**: Warns when fallback is used for debugging

## Implementation Details

### Core Service Interface

```python
def detect_extent(dataset_metadata: Dict[str, Any]) -> Tuple[List[float], str]:
    """
    Detect appropriate extent for a dataset using multiple strategies.

    Returns:
        Tuple of (bbox as [west, south, east, north], detection_method)
    """
```

### Dataset Metadata Requirements

The service expects dataset metadata containing:
- `external_id`: Unique dataset identifier
- `title`: Dataset title (used for keyword matching)
- `description`: Dataset description (used for keyword matching)
- `source`: Data provider identifier (used for provider defaults)
- `source_name`: Human-readable provider name

### WKT Geometry Creation

```python
def create_geometry_from_extent(extent: List[float]) -> str:
    """
    Create WKT polygon geometry from bounding box extent.

    Args:
        extent: [west, south, east, north] coordinates

    Returns:
        WKT polygon string
    """
```

### Validation and Error Handling

The system includes comprehensive validation:
- Coordinate range validation (-180 to 180 for longitude, -90 to 90 for latitude)
- Logical validation (west < east, south < north)
- Type checking for numeric coordinates
- Graceful degradation with fallback strategies

## Configuration

### Dataset-Specific Extents

Authoritative extents for known datasets are configured in `EXTENT_DETECTION_CONFIG['dataset_extents']`:

```python
'dataset_extents': {
    'usgs-srtm-global-30m': [-180.0, -56.0, 180.0, 60.0],
    'usgs-aster-gdem-v3': [-180.0, -83.0, 180.0, 83.0],
    'usgs-landsat-collection-2': [-180.0, -82.0, 180.0, 82.0],
    # ... additional datasets
}
```

### Keyword Patterns

Pattern-based detection rules in `EXTENT_DETECTION_CONFIG['keyword_patterns']`:

```python
'keyword_patterns': {
    r'\bglobal\b': [-180.0, -90.0, 180.0, 90.0],
    r'\bsrtm\b': [-180.0, -56.0, 180.0, 60.0],
    r'\blandsat\b': [-180.0, -82.0, 180.0, 82.0],
    # ... additional patterns
}
```

### Provider Defaults

Default extents by data provider in `EXTENT_DETECTION_CONFIG['provider_defaults']`:

```python
'provider_defaults': {
    'nasa': [-180.0, -90.0, 180.0, 90.0],
    'esa': [-180.0, -84.0, 180.0, 84.0],
    'usgs': [-180.0, -90.0, 180.0, 90.0],
    'noaa': [-180.0, -90.0, 180.0, 90.0],
}
```

## Integration with Harvesters

### BaseHarvester Methods

All harvesters inherit extent detection capabilities:

```python
def get_dataset_extent(self, metadata: Dict[str, Any]) -> List[float]:
    """Get appropriate extent for dataset using scalable extent detection."""

def create_dataset_geometry(self, metadata: Dict[str, Any]) -> str:
    """Create WKT geometry using detected extent."""
```

### USGS Harvester Updates

The USGS harvester has been updated to use extent detection instead of hardcoded `self.allowed_bbox`:

**Before**:
```python
'bbox': self.allowed_bbox,  # UK bounds for global datasets
```

**After**:
```python
metadata = {
    'external_id': 'usgs-srtm-global-30m',
    'title': 'SRTM Global 30m Digital Elevation Model',
    'source': 'usgs'
}
bbox = self.get_dataset_extent(metadata)  # Correct global extent
```

## Performance Considerations

### Caching Strategy
- **Redis/Django Cache**: 24-hour TTL for detected extents
- **Cache Warming**: Proactive caching during harvest operations
- **Cache Invalidation**: Manual invalidation for configuration updates

### Error Handling
- **Graceful Degradation**: Multiple fallback strategies prevent system failure
- **Logging**: Comprehensive logging for debugging and monitoring
- **Validation**: Input validation prevents invalid coordinate data

## Future Enhancements (Phase 2)

### API Integration
1. **NASA CMR API**: Real-time extent queries for NASA datasets
2. **ESA STAC API**: STAC-compliant extent detection for Copernicus data
3. **USGS M2M API**: Authoritative USGS dataset extent information

### Enhanced Pattern Matching
1. **Machine Learning**: ML-based extent prediction from dataset descriptions
2. **Geographic Named Entity Recognition**: Extract location information from text
3. **Temporal Analysis**: Consider temporal coverage for extent refinement

### Monitoring and Analytics
1. **Detection Method Metrics**: Track which strategies are most effective
2. **Accuracy Monitoring**: Compare detected vs. actual extents where known
3. **Performance Dashboards**: Monitor cache hit rates and detection latency

## Maintenance

### Adding New Datasets
1. Add entry to `EXTENT_DETECTION_CONFIG['dataset_extents']` for known extents
2. Update keyword patterns if new dataset types are introduced
3. Test extent detection with sample metadata

### Adding New Providers
1. Add provider to `EXTENT_DETECTION_CONFIG['provider_defaults']`
2. Configure provider-specific keyword patterns if needed
3. Plan API integration for authoritative extent queries

### Configuration Updates
1. Update configuration in `extent_detection.py`
2. Clear relevant cache entries: `cache.delete_pattern('dataset_extent:*')`
3. Test with affected datasets
4. Deploy with appropriate monitoring

## Testing

### Unit Tests
- Individual strategy testing
- WKT geometry validation
- Error handling scenarios
- Cache behaviour verification

### Integration Tests
- End-to-end harvester integration
- Real dataset metadata processing
- Performance benchmarking
- Cache invalidation testing

### Validation Tests
- Coordinate range validation
- Known dataset extent verification
- Provider default accuracy
- Keyword pattern effectiveness

## Troubleshooting

### Common Issues

**Issue**: Dataset shows incorrect extent
- **Check**: Configuration for specific `external_id`
- **Check**: Keyword patterns matching unexpected text
- **Solution**: Add specific configuration override

**Issue**: Poor performance
- **Check**: Cache hit rates in logs
- **Check**: API timeout settings
- **Solution**: Optimise cache strategy or increase timeouts

**Issue**: Geometry creation failures
- **Check**: Extent coordinate validation
- **Check**: WKT format compliance
- **Solution**: Review coordinate range validation logic

### Debugging

Enable debug logging to trace extent detection:
```python
logger.setLevel(logging.DEBUG)
```

Monitor cache performance:
```python
# Check cache hit rate
cache_key = f"dataset_extent:{external_id}"
if cache.get(cache_key):
    # Cache hit
else:
    # Cache miss
```

## Related Documentation

- [Harvester Configuration](../configuration/harvester-configuration.md)
- [Database Normalised Schema](../database/normalised-schema-overview.md)
- [Architecture Overview](architecture.md)
- [Development Setup](../development/setup.md)