# ONS Multi-Format Harvester Documentation

**Version**: 1.0
**Created**: 2025-01-24
**Last Updated**: 2025-01-24
**Authors**: Claude Code + Platform Team

## Overview

The Office for National Statistics (ONS) Multi-Format Harvester is a comprehensive data ingestion system designed to process all 11 ONS data format types across 3,246 datasets. It utilises the complete normalised database schema and provides semantic search capabilities, quality tracking, and geographic coverage analysis.

## Architecture

### Core Components

```
ONSHarvester (Main Controller)
├── FeatureServiceProcessor (2,174 datasets)
├── CSVProcessor (718 datasets)
├── DocumentProcessor (291 datasets)
└── WebServiceProcessor (47 datasets)
```

### Database Schema Utilisation

The harvester utilises **all 35+ database tables** identified in the platform schema:

#### Core Dataset Models
- **Dataset**: Main dataset entity with data_type, format, licensing
- **DatasetCoverage**: Spatial coverage with geometry/bbox fields
- **DatasetEndpoint**: Access endpoints (WMS, WFS, download, API)
- **DatasetMetadata**: JSON metadata storage with source_payload
- **DatasetUsage**: Usage statistics and download metrics

#### Classification System
- **Classification**: Hierarchical taxonomy (ISO 19115, INSPIRE, themes)
- **DatasetClassification**: Many-to-many dataset-classification links
- **Country**: ISO countries with spatial boundaries
- **DatasetCountry**: Geographic coverage percentages by country

#### Semantic Search Integration
- **DatasetEmbedding**: Vector embeddings for AI-powered search
- **ThematicEnrichment**: LLM-generated thematic tags and domain mapping
- **SemanticSearchQuery**: Search query logging for analytics

#### Quality & Monitoring
- **ProcessingLog**: Dataset processing history and error tracking
- **HarvestJob**: High-level harvest job execution tracking
- **HarvestJobLog**: Detailed harvest progress and error logging
- **RegionalHarvestLog**: Geographic coverage validation

## Format Processors

### 1. FeatureServiceProcessor

**Handles**: Feature Service (2,174), WFS (5), GeoPackage (1)
**Total**: 2,180 datasets (67% of ONS data)

#### Processing Pipeline
1. **Service Discovery**: Query WMS/WFS GetCapabilities
2. **Spatial Extraction**: Parse service bounds → `DatasetCoverage` geometry
3. **Endpoint Configuration**: Create WMS/WFS endpoints in `DatasetEndpoint`
4. **Classification Mapping**: Map ONS themes → INSPIRE taxonomy
5. **Semantic Enhancement**: Generate embeddings for spatial search

#### Database Population
```python
Dataset(
    data_type='geospatial',
    format='Feature Service',
    licensing='open_government'
)

DatasetCoverage(
    geometry=<extracted_polygon>,
    bbox_north/south/east/west=<calculated>
)

DatasetEndpoint(
    endpoint_type='WMS',
    access_method='API',
    url='<service_url>'
)

DatasetEmbedding(
    embedding_type='full_metadata',
    source_text='<title + description + capabilities>'
)
```

### 2. CSVProcessor

**Handles**: CSV Collection (601), CSV (63), Microsoft Excel (54)
**Total**: 718 datasets (22% of ONS data)

#### Processing Pipeline
1. **Structure Analysis**: Parse CSV headers and column types
2. **Location Detection**: Identify geographic columns for geocoding
3. **Statistical Metadata**: Extract domain classifications
4. **Spatial Approximation**: Generate coverage from location references
5. **Tabular Enrichment**: Store statistical metadata in `source_payload`

#### Database Population
```python
Dataset(
    data_type='tabular',
    format='CSV'/'Excel'
)

DatasetMetadata(
    source_payload={
        'statistical_domain': '<parsed>',
        'csv_analysis': {
            'columns': ['Area', 'Population', 'Year'],
            'location_columns': [{'name': 'Area', 'index': 0}],
            'numerical_columns': [{'name': 'Population', 'index': 1}]
        }
    }
)

DatasetCoverage(
    bbox_west/south/east/north=<uk_bounds>,
    coverage_notes='Statistical data with location references'
)
```

### 3. DocumentProcessor

**Handles**: PDF (286), Microsoft Word (5)
**Total**: 291 datasets (9% of ONS data)

#### Processing Pipeline
1. **Format Detection**: Identify PDF vs Word documents
2. **Text Extraction**: Extract content for searchability (future: PyPDF2/python-docx)
3. **LLM Enrichment**: Generate thematic tags via `ThematicEnrichment`
4. **Document Classification**: Apply statistical domain taxonomy
5. **Embedding Generation**: Full-text embeddings for semantic search

#### Database Population
```python
Dataset(
    data_type='document',
    format='PDF'/'Microsoft Word'
)

DatasetEmbedding(
    embedding_type='full_metadata',
    source_text='<extracted_document_content>'
)

ThematicEnrichment(
    enrichment_type='themes_extraction',
    extracted_themes=['<llm_generated>'],
    llm_reasoning='Analysis of document content'
)
```

### 4. WebServiceProcessor

**Handles**: Web Map (24), Map Service (6), Web Mapping Application (17), Image (6)
**Total**: 53 datasets (1.6% of ONS data)

#### Processing Pipeline
1. **Service Type Detection**: Classify web service types
2. **Metadata Capture**: Extract service configuration
3. **Interactive Endpoints**: Configure for web-based access
4. **Coverage Estimation**: Default to UK-wide coverage
5. **Service Classification**: Apply appropriate taxonomies

## Configuration

### Harvester Configuration
```python
config = {
    'geo_mode': 'uk_only',
    'allowed_countries': ['GBR'],
    'allowed_bbox': [-8.74, 49.84, 1.96, 60.9],  # UK bounds
    'performance': {
        'requests_per_minute': 60,
        'concurrent_requests': 3,
        'timeout_seconds': 30
    }
}
```

### Format Processor Configuration
Each processor handles format-specific requirements:
- **FeatureServiceProcessor**: WMS/WFS capabilities parsing
- **CSVProcessor**: Column analysis and geocoding attempts
- **DocumentProcessor**: Text extraction and LLM integration
- **WebServiceProcessor**: Interactive service configuration

## Usage

### Basic Usage
```python
from datasets.harvesters.ons_harvester import create_ons_harvester

# Dry run with 10 datasets for testing
results = create_ons_harvester(dry_run=True, limit=10)

# Full production harvest
results = create_ons_harvester(dry_run=False)
```

### Management Command Integration
```bash
# Dry run harvest
python manage.py harvest_ons --dry-run --limit=50

# Full harvest
python manage.py harvest_ons --all-formats
```

### Advanced Usage
```python
from datasets.harvesters.ons_harvester import ONSHarvester

config = {
    'geo_mode': 'uk_only',
    'allowed_countries': ['GBR']
}

harvester = ONSHarvester(config=config)
results = harvester.harvest_all_datasets(dry_run=True, limit=100)
```

## Dry Run Functionality

The harvester includes comprehensive dry run capabilities for testing and validation:

### Dry Run Features
- **No Database Writes**: Processes data without saving to database
- **Mock Data Source**: Uses mock data source for testing
- **Full Processing Pipeline**: Runs complete format-specific processing
- **Detailed Statistics**: Returns comprehensive processing statistics
- **Error Simulation**: Tests error handling without data corruption

### Dry Run Output
```python
{
    'harvest_summary': {
        'total_expected': 3246,
        'total_processed': 50,
        'successful': 47,
        'errors': 3,
        'duration_seconds': 45.7,
        'dry_run': True
    },
    'format_breakdown': {
        'Feature Service': 20,
        'CSV Collection': 15,
        'PDF': 10,
        'Web Map': 5
    },
    'sample_results': [...],
    'error_summary': [...]
}
```

## Monitoring & Quality Assurance

### Harvest Job Tracking
```python
HarvestJob(
    data_source=ons_data_source,
    status='running',
    total_expected=3246,
    datasets_processed=0
)

HarvestJobLog(
    harvest_job=job,
    message='Processing Feature Services: 2174 datasets',
    level='INFO'
)
```

### Processing Logs
```python
ProcessingLog(
    dataset=dataset,
    stage='harvest',
    status='completed',
    message='Successfully harvested Feature Service from ONS',
    processing_time_ms=1250
)
```

### Quality Metrics
- **Spatial Coverage Validation**: All spatial datasets must have valid geometry/bbox
- **Endpoint Verification**: All datasets must have appropriate access endpoints
- **Metadata Completeness**: Core fields (title, description, licensing) required
- **Classification Mapping**: Proper INSPIRE/ISO 19115 classifications
- **Embedding Generation**: Vector embeddings for semantic search

## Error Handling

### Error Categories
1. **Network Errors**: API timeouts, connectivity issues
2. **Format Errors**: Malformed data, unexpected schemas
3. **Validation Errors**: Missing required fields, invalid geometries
4. **Processing Errors**: Text extraction failures, geocoding errors
5. **Database Errors**: Constraint violations, transaction failures

### Error Recovery
- **Retry Logic**: Configurable retry attempts with exponential backoff
- **Graceful Degradation**: Continue processing other datasets if one fails
- **Error Logging**: Detailed error messages in `HarvestJobLog`
- **Rollback Support**: Transaction-based saves for data consistency

## Performance Considerations

### Processing Throughput
- **Expected Processing Time**: 45-60 minutes for full harvest (3,246 datasets)
- **Memory Usage**: ~200-400MB peak (varies by format type)
- **Database Connections**: Uses Django connection pooling
- **Concurrent Processing**: Configurable concurrent request limits

### Optimisations
- **Batch Processing**: Process datasets in format-type batches
- **Connection Reuse**: Single HTTP session per harvester instance
- **Lazy Loading**: Load dataset details only when needed
- **Caching**: Geocoding cache for location lookups

## Testing

### Unit Tests
```bash
# Test individual processors
python manage.py test datasets.tests.test_ons_harvester_processors

# Test full harvester
python manage.py test datasets.tests.test_ons_harvester
```

### Integration Tests
```bash
# Test with mock ONS API
python manage.py test datasets.tests.test_ons_integration

# Test database schema compatibility
python manage.py test datasets.tests.test_ons_schema_mapping
```

### Performance Tests
```bash
# Benchmark processing speed
python manage.py test datasets.tests.test_ons_performance --settings=test_performance
```

## Future Enhancements

### Phase 2 Improvements
1. **Live API Integration**: Connect to actual ONS APIs
2. **Advanced Text Extraction**: PDF/Word parsing with PyPDF2/python-docx
3. **LLM Theme Extraction**: Real-time thematic enrichment with Claude/GPT
4. **Advanced Geocoding**: Detailed location analysis for CSV data
5. **Incremental Harvesting**: Delta updates since last harvest

### Phase 3 Features
1. **Real-time Updates**: Webhook-based update notifications
2. **Advanced Spatial Processing**: Complex geometry operations
3. **Multi-language Support**: Welsh language metadata processing
4. **Quality Scoring**: Automated dataset quality assessment
5. **Usage Analytics**: Advanced harvest performance analytics

## Troubleshooting

### Common Issues

#### 1. Missing Dependencies
```bash
# Install required packages
pip install requests django-extensions
```

#### 2. Database Connection Errors
```bash
# Check database connectivity
python manage.py dbshell
```

#### 3. Memory Issues with Large Datasets
```python
# Use smaller batch sizes
harvester = ONSHarvester(config={'batch_size': 50})
```

#### 4. Network Timeouts
```python
# Increase timeout settings
config = {'timeout_seconds': 60}
```

### Debugging Tools

#### Enable Debug Logging
```python
import logging
logging.getLogger('datasets.harvesters.ons_harvester').setLevel(logging.DEBUG)
```

#### Database Query Analysis
```python
from django.db import connection
print(connection.queries)
```

#### Memory Profiling
```python
import tracemalloc
tracemalloc.start()
# ... run harvester ...
print(tracemalloc.get_traced_memory())
```

## Support & Maintenance

### Regular Maintenance Tasks
1. **Monthly**: Review harvest logs for errors and performance
2. **Quarterly**: Update format processor configurations
3. **Annually**: Review and update ONS API endpoints

### Support Contacts
- **Technical Issues**: Platform Development Team
- **ONS API Changes**: External Data Integration Team
- **Performance Issues**: Infrastructure Team

## Appendix

### A. Complete Format Coverage Matrix

| Format Type | Count | Processor | Database Tables Used |
|------------|-------|-----------|---------------------|
| Feature Service | 2,174 | FeatureServiceProcessor | Dataset, DatasetCoverage, DatasetEndpoint, DatasetEmbedding |
| CSV Collection | 601 | CSVProcessor | Dataset, DatasetMetadata, DatasetCoverage, GeocodingCache |
| PDF | 286 | DocumentProcessor | Dataset, DatasetEmbedding, ThematicEnrichment |
| CSV | 63 | CSVProcessor | Dataset, DatasetMetadata, DatasetCoverage |
| Microsoft Excel | 54 | CSVProcessor | Dataset, DatasetMetadata, DatasetCoverage |
| Web Map | 24 | WebServiceProcessor | Dataset, DatasetEndpoint |
| Web Mapping Application | 17 | WebServiceProcessor | Dataset, DatasetEndpoint |
| Image | 6 | WebServiceProcessor | Dataset, DatasetEndpoint |
| Map Service | 6 | WebServiceProcessor | Dataset, DatasetEndpoint |
| Microsoft Word | 5 | DocumentProcessor | Dataset, DatasetEmbedding, ThematicEnrichment |
| WFS | 5 | FeatureServiceProcessor | Dataset, DatasetCoverage, DatasetEndpoint |
| GeoPackage | 1 | FeatureServiceProcessor | Dataset, DatasetCoverage, DatasetEndpoint |

### B. Database Schema Relationships

```
Dataset (1) → (1) DatasetCoverage
Dataset (1) → (*) DatasetEndpoint
Dataset (1) → (1) DatasetMetadata
Dataset (1) → (1) DatasetUsage
Dataset (1) → (*) DatasetCountry → (*) Country
Dataset (1) → (*) DatasetClassification → (*) Classification
Dataset (1) → (*) DatasetEmbedding
Dataset (1) → (*) ThematicEnrichment
Dataset (1) → (*) ProcessingLog
```

### C. Configuration Reference

```python
# Complete configuration example
{
    'geo_mode': 'uk_only',
    'allowed_countries': ['GBR'],
    'allowed_bbox': [-8.74, 49.84, 1.96, 60.9],
    'performance': {
        'retry_backoff_factor': 0.5,
        'max_retries': 5,
        'timeout_seconds': 30,
        'status_forcelist': [429, 500, 502, 503, 504],
        'requests_per_minute': 60,
        'concurrent_requests': 3
    },
    'processing': {
        'batch_size': 100,
        'enable_embeddings': True,
        'enable_llm_enrichment': True,
        'geocoding_enabled': True
    },
    'quality': {
        'require_spatial_coverage': True,
        'require_endpoints': True,
        'minimum_metadata_score': 0.7
    }
}
```