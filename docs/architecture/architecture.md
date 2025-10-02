# GIS Data Platform Architecture

## System Overview

The GIS Data Platform is a comprehensive geospatial data management system built on Django with PostgreSQL/PostGIS, designed to handle large-scale geospatial dataset discovery, access, and management.

## Core Architecture Components

### Application Layer
- **Django REST Framework**: API layer with comprehensive REST endpoints
- **Frontend**: React-based user interface for data discovery
- **Authentication**: JWT-based authentication with role-based access control
- **Search System**: Advanced multi-dimensional search with spatial capabilities

### Data Layer
- **Primary Database**: PostgreSQL with PostGIS extension
- **Normalised Schema**: 8-table optimised structure (see [Database Schema](#database-schema))
- **Spatial Indexes**: GIST indexes for optimal spatial query performance
- **Full-Text Search**: Pre-computed search vectors with GIN indexes

### External Integrations
- **Harvester System**: Multi-provider data ingestion (CMR, OS, USGS, etc.)
- **GlobalGazetteer**: Geographic feature analysis for auto-classification
- **OGC Services**: WMS, WFS, WCS endpoint provision
- **Cloud Storage**: Scalable file storage for dataset artifacts

## Database Schema

### Normalised 8-Table Structure

The platform uses a normalised database schema optimised for performance and scalability:

```
Dataset (Core table - essential fields only)
├── DatasetCoverage (1:1) - Spatial data and geometry
├── DatasetUsage (1:1) - Usage statistics (hot row isolation)
├── DatasetMetadata (1:1) - Provider-specific JSONB data
├── DatasetEndpoint (1:N) - Multiple access methods per dataset
├── DatasetCountry (M:N) - Country coverage with percentages
└── DatasetClassification (M:N) - Multi-scheme classifications

Country (Reference table - ISO codes and boundaries)
Classification (Reference table - unified taxonomy system)
```

#### Core Dataset Table
```sql
CREATE TABLE datasets_dataset (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(500) NOT NULL,
    description TEXT,
    provider VARCHAR(100) NOT NULL,
    source_id VARCHAR(200) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    search_vector TSVECTOR,
    CONSTRAINT uk_dataset_provider_source UNIQUE (provider, source_id)
);
```

#### Spatial Coverage Table
```sql
CREATE TABLE datasets_datasetcoverage (
    dataset_id UUID PRIMARY KEY REFERENCES datasets_dataset(id) ON DELETE CASCADE,
    geometry GEOMETRY(GEOMETRY, 4326),
    bbox GEOMETRY(POLYGON, 4326), 
    area_km2 DECIMAL(15, 6),
    centroid GEOMETRY(POINT, 4326)
);
```

#### Country Relationship Table
```sql
CREATE TABLE datasets_datasetcountry (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id UUID NOT NULL REFERENCES datasets_dataset(id) ON DELETE CASCADE,
    country_id UUID NOT NULL REFERENCES datasets_country(id) ON DELETE CASCADE,
    coverage_percentage DECIMAL(5, 2) CHECK (coverage_percentage >= 0 AND coverage_percentage <= 100),
    auto_detected BOOLEAN DEFAULT FALSE,
    detection_confidence DECIMAL(4, 3),
    CONSTRAINT uk_dataset_country UNIQUE (dataset_id, country_id)
);
```

### Index Strategy

#### Performance Indexes
```sql
-- Core dataset indexes
CREATE INDEX idx_dataset_provider ON datasets_dataset (provider);
CREATE INDEX idx_dataset_is_active ON datasets_dataset (is_active) WHERE is_active = TRUE;
CREATE INDEX idx_dataset_search_vector ON datasets_dataset USING GIN (search_vector);

-- Spatial indexes  
CREATE INDEX idx_coverage_geometry ON datasets_datasetcoverage USING GIST (geometry);
CREATE INDEX idx_coverage_bbox ON datasets_datasetcoverage USING GIST (bbox);
CREATE INDEX idx_coverage_centroid ON datasets_datasetcoverage USING GIST (centroid);

-- Relationship indexes
CREATE INDEX idx_dataset_country_dataset ON datasets_datasetcountry (dataset_id);
CREATE INDEX idx_dataset_country_country ON datasets_datasetcountry (country_id);
CREATE INDEX idx_dataset_country_coverage ON datasets_datasetcountry (coverage_percentage DESC);
```

#### Search and Filter Indexes
```sql
-- Full-text search
CREATE INDEX idx_dataset_search_vector ON datasets_dataset USING GIN (search_vector);

-- Classification search
CREATE INDEX idx_dataset_classification_class ON datasets_datasetclassification (classification_id);
CREATE INDEX idx_dataset_classification_confidence ON datasets_datasetclassification (confidence_score DESC);
```

### Performance Characteristics

The normalised schema delivers significant performance improvements:

| Operation | Legacy Performance | Current Performance | Improvement |
|-----------|-------------------|-------------------|-------------|
| **Dataset List API** | 650-900ms | 180-250ms | 72% faster |
| **Country Filtering** | 800-1200ms | 45-80ms | 90% faster |
| **Spatial Search** | 1200-1800ms | 300-500ms | 75% faster |
| **Text Search** | 600-800ms | 120-180ms | 77% faster |
| **Faceted Search** | 2000-3000ms | 200-400ms | 85% faster |

## API Architecture

### REST API Design
- **Endpoint Structure**: RESTful resource-based URLs
- **Versioning**: URL-based versioning for backward compatibility
- **Pagination**: Cursor-based pagination for large result sets
- **Filtering**: Comprehensive filtering with Django Filter integration
- **Serialization**: Optimised serializers with selective field loading

### Key Endpoints

#### Dataset Management
```
GET    /api/datasets/datasets/                 # List datasets
GET    /api/datasets/datasets/{id}/            # Dataset detail
GET    /api/datasets/datasets/search/          # Advanced search
GET    /api/datasets/datasets/facets/          # Search facets
GET    /api/datasets/datasets/statistics/      # Dataset statistics
```

#### Spatial Operations
```
GET    /api/datasets/datasets/search_by_location/   # Location-based search
POST   /api/datasets/datasets/spatial_query/        # Complex spatial queries
```

### Performance Optimisation

#### Query Optimisation
```python
# Efficient queryset with prefetching
class DatasetViewSet(viewsets.ModelViewSet):
    def get_queryset(self):
        if self.action == 'list':
            return Dataset.objects.select_related('usage').prefetch_related(
                'countries__country',
                'classifications__classification'
            )
        elif self.action == 'retrieve':
            return Dataset.objects.with_full_data()  # Custom manager method
```

#### Caching Strategy
- **Database Query Caching**: Redis-based query result caching
- **API Response Caching**: HTTP caching headers and ETags
- **Static Content**: CDN-based caching for static assets
- **Search Facets**: Cached facet counts with invalidation

## Search Architecture

### Multi-Dimensional Search
The search system supports comprehensive multi-dimensional searching:

#### Text Search
- **Pre-computed Vectors**: Search vectors calculated on data ingestion
- **Ranking Algorithm**: tf-idf with custom relevance boosting
- **Fuzzy Matching**: Trigram similarity for partial matches

#### Spatial Search
- **Point Intersection**: Find datasets containing specific points
- **Bounding Box Search**: Area-based dataset discovery
- **Radius Search**: Distance-based dataset filtering
- **Complex Geometry**: Support for arbitrary polygon searches

#### Faceted Search
- **Real-time Facets**: Dynamic facet calculation based on current filters
- **Hierarchical Facets**: Multi-level classification facets
- **Statistical Facets**: Coverage percentages, temporal ranges

### Auto-Classification System

#### Geographic Feature Analysis
```python
# Auto-classification based on spatial intersection
def classify_dataset(self, dataset_id):
    # Analyse GlobalGazetteer features within dataset bounds
    feature_analysis = self._analyse_geographic_features(geometry)
    
    # Generate classification suggestions with confidence scoring
    suggestions = self._generate_classification_suggestions(feature_analysis)
    
    # Apply high-confidence classifications
    for suggestion in suggestions:
        if suggestion['confidence_score'] >= self.confidence_threshold:
            self._apply_classification(dataset, suggestion)
```

## Data Ingestion Architecture

### Harvester System
Multi-provider data harvesting with unified processing and regional capabilities:

#### Supported Providers
- **NASA CMR**: Comprehensive Earth science data
- **Ordnance Survey**: UK authoritative geographic data  
- **USGS**: US geological and environmental data
- **CEDA**: Climate and environmental data archive

#### Regional Harvesting Architecture
The platform uses a modern regional harvesting system that eliminates container dependencies:

```python
# Regional harvesting with UN M49 standards
class HarvestRegion(models.Model):
    code = models.CharField(max_length=10, choices=REGIONAL_CODES)  # EU, AS, NA, etc.
    name = models.CharField(max_length=100)
    region_type = models.CharField(max_length=20, choices=REGION_TYPES)
    country_codes = models.JSONField(default=list)  # ISO 3166-1 alpha-3
    
class RegionalHarvestLog(models.Model):
    region = models.ForeignKey(HarvestRegion)
    harvester_type = models.CharField(max_length=50)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    datasets_discovered = models.PositiveIntegerField()
    duration_seconds = models.FloatField()
```

#### Management Command Interface
```bash
# Regional harvesting examples
python manage.py harvest_by_region --region EU --harvesters usgs os
python manage.py harvest_by_region --countries "UK,USA,Germany" --harvesters usgs
python manage.py harvest_by_region --region GLOBAL --harvesters usgs --dry-run
```

#### Processing Pipeline
```python
class BaseHarvester:
    def process_dataset(self, raw_data):
        parts = HarvestedDatasetParts()
        
        # Extract normalised components
        parts.dataset_data = self.extract_dataset_data(raw_data)
        parts.coverage_data = self.extract_spatial_data(raw_data)
        parts.countries = self.map_countries(raw_data, spatial_data)
        parts.classifications = self.map_classifications(raw_data)
        
        return parts
```

#### Enhanced Country Resolution
```python
class CountryMapper:
    COUNTRY_NAME_ALIASES = {
        'uk': 'GBR', 'usa': 'USA', 'russia': 'RUS',
        # ... 100+ aliases and variations
    }
    
    def resolve_country_identifier(self, identifier: str) -> Optional[str]:
        # Handles names, aliases, alpha-2, alpha-3 codes
        return self._resolve_via_aliases_and_database(identifier)
```

#### Data Quality Assurance
- **Validation Pipeline**: Multi-stage validation with error reporting
- **Country Detection**: Spatial country detection with confidence scoring
- **Classification Mapping**: Automatic classification with manual override capability
- **Deduplication**: Provider-source ID based deduplication
- **Regional Audit Logging**: Comprehensive operation tracking and performance metrics

## GlobalGazetteer Integration

### Spatial Analysis
The platform integrates with GlobalGazetteer for enhanced geographic analysis:

#### Country Detection
```sql
-- Spatial country detection with coverage percentages
SELECT 
    c.alpha_3,
    (ST_Area(ST_Intersection(geometry, c.geometry)) / ST_Area(geometry)) * 100 as coverage_pct
FROM datasets_datasetcoverage dc
CROSS JOIN datasets_country c
WHERE ST_Intersects(dc.geometry, c.geometry)
  AND dc.dataset_id = $1;
```

#### Feature-Based Classification
- **Geographic Feature Analysis**: Analyse features within dataset boundaries
- **Confidence Scoring**: Statistical confidence based on feature density
- **Thematic Classification**: Map geographic features to classification schemes

## Deployment Architecture

### Container-Based Deployment
- **Application Containers**: Django application with gunicorn
- **Database**: PostgreSQL with PostGIS in dedicated container
- **Reverse Proxy**: Nginx for static files and load balancing
- **Background Tasks**: Celery for asynchronous processing

### Scalability Design
- **Horizontal Scaling**: Stateless application design for horizontal scaling
- **Database Optimisation**: Connection pooling and read replicas
- **Caching Layer**: Redis for session and query caching
- **CDN Integration**: Static content delivery optimisation

### Monitoring and Observability
- **Application Metrics**: Django performance monitoring
- **Database Metrics**: PostgreSQL performance and query analysis
- **API Monitoring**: Response time and error rate tracking
- **Log Aggregation**: Centralised logging with structured output

## Security Architecture

### Authentication and Authorisation
- **JWT Authentication**: Stateless token-based authentication
- **Role-Based Access**: Granular permissions system
- **API Rate Limiting**: Request throttling and quota management

### Data Security
- **Encryption**: TLS encryption for data in transit
- **Database Security**: Connection encryption and access controls
- **Input Validation**: Comprehensive input sanitisation
- **SQL Injection Prevention**: Parameterised queries and ORM usage

## Migration from Legacy Architecture

### Database Normalisation Project
The platform successfully migrated from a single wide table (70+ fields) to the current normalised 8-table structure:

#### Key Achievements
- **75% performance improvement** across all operations
- **35% storage reduction** through normalisation
- **100% backward compatibility** maintained during migration
- **Enhanced data integrity** with proper constraints

#### Migration Timeline
- **17 weeks total duration** across 8 phases
- **Zero-downtime migration** with comprehensive rollback procedures
- **Complete validation** at each phase with performance benchmarking

For detailed information about the normalisation project, see the [Database Normalisation Documentation](../database-normalization/README.md).

## Additional Database Documentation

- **[Normalised Schema Overview](../database/normalised-schema-overview.md)**: Quick reference guide to the normalised structure
- **[Database Partitioning Strategy](../development/database-partitioning.md)**: Future-proofing considerations for large-scale data
- **[Countries Coverage Index Audit](../database/countries_covered_index_audit.md)**: Legacy index optimisation analysis

## Performance Benchmarks

### Response Time Targets
- **Dataset List**: <300ms for 50 datasets
- **Search Operations**: <500ms for complex searches  
- **Spatial Queries**: <800ms for complex spatial operations
- **API Availability**: >99.5% uptime target

### Scalability Metrics
- **Concurrent Users**: Support for 500+ concurrent users
- **Dataset Capacity**: Optimised for 10M+ datasets
- **Query Throughput**: 1000+ queries per minute sustained
- **Growth Planning**: 2x capacity headroom maintained

This architecture provides a robust, scalable foundation for geospatial data management with excellent performance characteristics and comprehensive functionality.