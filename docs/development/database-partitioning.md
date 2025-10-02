# Database Partitioning Strategy

## Overview

This document outlines partitioning strategies for the GIS Data Platform's normalised database schema. With the completed database normalisation project, partitioning considerations now apply to multiple optimised tables rather than single wide tables.

## Current State

The platform uses a normalised 8-table structure optimised for performance. Current implementation uses:
- Single tables with optimised indexing
- Proper normalisation reducing individual table sizes
- Performance-optimised queries with relationship joins
- Adequate performance for current scale (2.3M+ datasets)

## Partitioning Candidates

### 1. Dataset Table (Primary Candidate)
The core `datasets_dataset` table is the primary candidate for partitioning as it grows with new data ingestion.

#### Partition by Creation Date (Recommended)
```sql
-- Convert to partitioned table (when needed for scale)
CREATE TABLE datasets_dataset_partitioned (
    LIKE datasets_dataset INCLUDING ALL
) PARTITION BY RANGE (created_at);

-- Monthly partitions for recent data
CREATE TABLE dataset_2024_01 PARTITION OF datasets_dataset_partitioned 
    FOR VALUES FROM ('2024-01-01') TO ('2024-02-01');
CREATE TABLE dataset_2024_02 PARTITION OF datasets_dataset_partitioned 
    FOR VALUES FROM ('2024-02-01') TO ('2024-03-01');
-- Continue for each month...

-- Quarterly partitions for historical data  
CREATE TABLE dataset_2023_q1 PARTITION OF datasets_dataset_partitioned 
    FOR VALUES FROM ('2023-01-01') TO ('2023-04-01');
```

#### Partition by Provider (Alternative)
```sql
-- Provider-based partitioning for isolated maintenance
CREATE TABLE datasets_dataset_partitioned (
    LIKE datasets_dataset INCLUDING ALL  
) PARTITION BY LIST (provider);

CREATE TABLE dataset_cmr PARTITION OF datasets_dataset_partitioned 
    FOR VALUES IN ('CMR');
CREATE TABLE dataset_os PARTITION OF datasets_dataset_partitioned 
    FOR VALUES IN ('OS');
CREATE TABLE dataset_usgs PARTITION OF datasets_dataset_partitioned 
    FOR VALUES IN ('USGS');
```

### 2. DatasetUsage Table (High Update Volume)
The usage statistics table experiences frequent updates and could benefit from partitioning.

### 3. DatasetMetadata Table (Provider Partitioning)
The metadata table grows with diverse provider-specific data and benefits from provider-based partitioning.

#### Partition by Provider (Recommended)
```sql
-- Convert to partitioned table for provider-specific metadata
CREATE TABLE datasets_datasetmetadata_partitioned (
    LIKE datasets_datasetmetadata INCLUDING ALL
) PARTITION BY LIST (dataset_id);

-- Create partitions based on dataset provider
-- Note: Requires foreign key relationship awareness
CREATE TABLE metadata_cmr PARTITION OF datasets_datasetmetadata_partitioned 
    FOR VALUES IN (SELECT id FROM datasets_dataset WHERE provider = 'CMR');
CREATE TABLE metadata_os PARTITION OF datasets_datasetmetadata_partitioned 
    FOR VALUES IN (SELECT id FROM datasets_dataset WHERE provider = 'OS');
CREATE TABLE metadata_usgs PARTITION OF datasets_datasetmetadata_partitioned 
    FOR VALUES IN (SELECT id FROM datasets_dataset WHERE provider = 'USGS');
```

#### Alternative: Partition by Data Type
```sql
-- Partition by extracted data type from metadata
CREATE TABLE datasets_datasetmetadata_partitioned (
    dataset_id UUID PRIMARY KEY REFERENCES datasets_dataset(id) ON DELETE CASCADE,
    metadata JSONB,
    provider_specific_fields JSONB,
    harvest_metadata JSONB,
    data_type VARCHAR(100) GENERATED ALWAYS AS (metadata->>'data_type') STORED,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
) PARTITION BY LIST (data_type);

CREATE TABLE metadata_raster PARTITION OF datasets_datasetmetadata_partitioned 
    FOR VALUES IN ('raster', 'imagery', 'satellite');
CREATE TABLE metadata_vector PARTITION OF datasets_datasetmetadata_partitioned 
    FOR VALUES IN ('vector', 'shapefile', 'geojson');
CREATE TABLE metadata_grid PARTITION OF datasets_datasetmetadata_partitioned 
    FOR VALUES IN ('grid', 'netcdf', 'grib');
```

### 4. DatasetEndpoint Table (Endpoint Type Partitioning)
The endpoints table can benefit from partitioning by endpoint type for optimised access patterns.

#### Partition by Endpoint Type (Recommended)
```sql
-- Convert to partitioned table for endpoint-specific access
CREATE TABLE datasets_datasetendpoint_partitioned (
    LIKE datasets_datasetendpoint INCLUDING ALL
) PARTITION BY LIST (endpoint_type);

-- Create partitions for different endpoint types
CREATE TABLE endpoints_wms PARTITION OF datasets_datasetendpoint_partitioned 
    FOR VALUES IN ('WMS');
CREATE TABLE endpoints_wfs PARTITION OF datasets_datasetendpoint_partitioned 
    FOR VALUES IN ('WFS', 'WCS');
CREATE TABLE endpoints_api PARTITION OF datasets_datasetendpoint_partitioned 
    FOR VALUES IN ('API', 'REST');
CREATE TABLE endpoints_download PARTITION OF datasets_datasetendpoint_partitioned 
    FOR VALUES IN ('DOWNLOAD', 'FTP', 'HTTP');
CREATE TABLE endpoints_portal PARTITION OF datasets_datasetendpoint_partitioned 
    FOR VALUES IN ('PORTAL', 'WEB');
```

## Partitioning Options

### Option 1: Partition by Feature Class
```sql
-- Convert existing table to partitioned table
CREATE TABLE datasets_globalgazetteer_partitioned (
    LIKE datasets_globalgazetteer INCLUDING ALL
) PARTITION BY LIST (feature_class);

-- Create partitions for each feature class
CREATE TABLE gazetteer_populated_places PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN ('P');
CREATE TABLE gazetteer_admin_areas PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN ('A');  
CREATE TABLE gazetteer_hydrography PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN ('H');
CREATE TABLE gazetteer_terrain PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN ('T');
CREATE TABLE gazetteer_vegetation PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN ('V');
CREATE TABLE gazetteer_roads_railroads PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN ('R');
CREATE TABLE gazetteer_spots_buildings PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN ('S');
CREATE TABLE gazetteer_undersea PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN ('U');
CREATE TABLE gazetteer_localities PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN ('L');
```

### Option 2: Partition by Search Tier
```sql
-- Partition by search tier for query optimization
CREATE TABLE datasets_globalgazetteer_partitioned (
    LIKE datasets_globalgazetteer INCLUDING ALL
) PARTITION BY LIST (search_tier);

CREATE TABLE gazetteer_tier1 PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN (1);  -- Major cities (~500k records)
CREATE TABLE gazetteer_tier2 PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN (2);  -- Populated places (~2M records)
CREATE TABLE gazetteer_tier3 PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN (3);  -- All features (~8.5M records)
```

### Option 3: Hybrid Partitioning (Recommended)
```sql
-- Partition by search tier, then sub-partition by feature class
CREATE TABLE datasets_globalgazetteer_partitioned (
    LIKE datasets_globalgazetteer INCLUDING ALL
) PARTITION BY LIST (search_tier);

CREATE TABLE gazetteer_tier1 PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN (1)
    PARTITION BY LIST (feature_class);

CREATE TABLE gazetteer_tier2 PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN (2)
    PARTITION BY LIST (feature_class);

CREATE TABLE gazetteer_tier3 PARTITION OF datasets_globalgazetteer_partitioned 
    FOR VALUES IN (3)
    PARTITION BY LIST (feature_class);

-- Sub-partitions for tier 1 (most accessed)
CREATE TABLE gazetteer_tier1_populated PARTITION OF gazetteer_tier1 
    FOR VALUES IN ('P');
CREATE TABLE gazetteer_tier1_admin PARTITION OF gazetteer_tier1 
    FOR VALUES IN ('A');
CREATE TABLE gazetteer_tier1_spots PARTITION OF gazetteer_tier1 
    FOR VALUES IN ('S');
-- Continue for other feature classes...
```

## Partitioning Relationship Considerations

### Foreign Key Constraints with Partitioning

When partitioning parent tables like `datasets_dataset`, child tables must be designed to work with the partitioned structure:

#### Option 1: Include Partition Key in Child Tables
```sql
-- Modify child tables to include partition key from parent
ALTER TABLE datasets_datasetmetadata 
ADD COLUMN provider VARCHAR(100);

-- Update existing data to include provider information
UPDATE datasets_datasetmetadata 
SET provider = d.provider 
FROM datasets_dataset d 
WHERE datasets_datasetmetadata.dataset_id = d.id;

-- Create foreign key that includes partition key
ALTER TABLE datasets_datasetmetadata 
ADD CONSTRAINT fk_metadata_dataset_provider 
FOREIGN KEY (dataset_id, provider) 
REFERENCES datasets_dataset_partitioned (id, provider);
```

#### Option 2: Partition Child Tables to Match Parent
```sql
-- Partition child tables using same strategy as parent
CREATE TABLE datasets_datasetmetadata_partitioned (
    LIKE datasets_datasetmetadata INCLUDING ALL
) PARTITION BY LIST (provider);

-- Create matching partitions
CREATE TABLE metadata_cmr PARTITION OF datasets_datasetmetadata_partitioned 
    FOR VALUES IN ('CMR');
CREATE TABLE metadata_os PARTITION OF datasets_datasetmetadata_partitioned 
    FOR VALUES IN ('OS');
```

### Cross-Partition Query Considerations

Queries that span partitions may have performance implications:

```sql
-- Efficient: Partition elimination works
SELECT * FROM datasets_dataset_partitioned 
WHERE provider = 'CMR' AND created_at >= '2024-01-01';

-- Less efficient: May scan multiple partitions
SELECT * FROM datasets_dataset_partitioned d
JOIN datasets_datasetmetadata_partitioned m ON d.id = m.dataset_id
WHERE d.title LIKE '%satellite%';

-- Optimised with partition-aware joins
SELECT * FROM datasets_dataset_partitioned d
JOIN datasets_datasetmetadata_partitioned m ON d.id = m.dataset_id AND d.provider = m.provider
WHERE d.title LIKE '%satellite%';
```

## Implementation Considerations

### Pros of Partitioning:
- **Query Performance**: Queries can eliminate entire partitions from scans
- **Maintenance**: Faster VACUUM, ANALYZE operations on smaller partitions
- **Parallel Operations**: Maintenance can run on partitions in parallel
- **Storage Management**: Different partitions can have different storage settings

### Cons of Partitioning:
- **Django ORM Complexity**: Requires careful handling of partition-aware queries
- **Migration Complexity**: Converting existing table requires downtime
- **Cross-Partition Queries**: Some queries may become slower
- **Management Overhead**: More complex backup/restore procedures

## Django Integration Challenges

### Model Manager Updates Required:
```python
class PartitionAwareGazetteerManager(models.Manager):
    def get_queryset(self):
        # Ensure queries are partition-aware
        return super().get_queryset().select_related()
    
    def search_tier1_only(self):
        # Direct partition access for tier 1
        return self.get_queryset().extra(
            tables=['gazetteer_tier1'],
            where=['datasets_globalgazetteer.id = gazetteer_tier1.id']
        )
```

### API Query Updates Required:
- Update geocoding endpoints to use partition-aware queries
- Modify search logic to target appropriate partitions
- Update bulk operations to handle partition constraints

## Migration Strategy

If implementing partitioning:

1. **Create partitioned table structure** during low-traffic period
2. **Migrate data** using `INSERT INTO ... SELECT FROM` with partition constraints
3. **Update Django models** and managers for partition awareness
4. **Update application code** to use partition-aware queries
5. **Test thoroughly** with production-like data volumes
6. **Switch over** during maintenance window

## Current Alternative: Optimized Indexes

The current implementation provides good performance through:
- Tiered indexes optimized for search patterns
- Materialized views for common queries
- Optimized table settings (fillfactor, autovacuum)
- GIN indexes for full-text and trigram search

## Recommendation

**For current requirements**: Continue with optimized indexes approach
**For future scale (50M+ records)**: Consider implementing Option 3 (Hybrid Partitioning)

## Configuration

To enable partitioning evaluation in settings:
```python
# Database partitioning evaluation
GLOBALGAZETTEER_ENABLE_PARTITIONING = getenv('GLOBALGAZETTEER_ENABLE_PARTITIONING', 'false').lower() == 'true'
GLOBALGAZETTEER_PARTITION_STRATEGY = getenv('GLOBALGAZETTEER_PARTITION_STRATEGY', 'feature_class')  # feature_class, search_tier, hybrid
```