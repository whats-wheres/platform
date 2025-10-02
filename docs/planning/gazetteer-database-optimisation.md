# Gazetteer Database Optimisation Strategy

## Current Situation Analysis
- **Database Size**: 12.4M+ records (GeoNames allCountries dataset)
- **Memory Usage Pattern**: ~2GB for 6M records, scaling to ~8-10GB for full dataset
- **Problem**: Memory-intensive bulk loading causing OOM errors (exit code 137)

## Industry Best Practices for Large Dataset Ingestion

### 1. Chunked Processing with Streaming
- **Current Approach**: Loading batches into memory (5000 records)
- **Better Approach**: Stream processing with smaller chunks (1000-2000 records)
- **Implementation**: Use generators and iterators to avoid memory accumulation

### 2. Partitioned Loading Strategy
- **Initial Load**: Split by geographic regions or feature classes
- **Example**: Load countries alphabetically or by continent
- **Benefits**: Controllable memory usage, resumable on failure

### 3. Database-Side Processing
- **Use COPY command**: PostgreSQL's COPY is 10x faster than INSERT
- **Temporary staging tables**: Load raw data, then transform in DB
- **Bulk operations**: Use `pg_bulkload` or similar tools

### 4. Incremental Update Strategy (Post-Initial Load)

```sql
-- Create staging table for updates
CREATE TEMP TABLE gazetteer_updates AS 
SELECT * FROM new_data;

-- Identify new records using EXCEPT
INSERT INTO datasets_globalgazetteer 
SELECT * FROM gazetteer_updates
EXCEPT 
SELECT * FROM datasets_globalgazetteer;

-- Update existing records only if changed
UPDATE datasets_globalgazetteer g
SET (name, coordinates, modification_date, updated_at) = 
    (u.name, u.coordinates, u.modification_date, NOW())
FROM gazetteer_updates u
WHERE g.external_id = u.external_id
  AND g.data_source_id = u.data_source_id
  AND (g.name != u.name 
       OR g.coordinates != u.coordinates
       OR g.modification_date < u.modification_date);
```

## Railway Deployment RAM Requirements

### Memory Calculation
- **Base Django App**: ~300MB
- **Database Connection Pool**: ~200MB
- **Import Process Peak**: ~6-8GB (based on observed growth patterns)
- **Buffer for operations**: 2GB
- **Total Required**: **10-12GB minimum for initial load**

### Recommended Railway Setup
1. **Production Instance**: 8GB RAM (for normal operations)
2. **Initial Data Load**: Temporarily scale to 16GB RAM
3. **Post-Load**: Scale back down to 8GB

## Optimised Import Strategy

### Immediate Solutions
1. **Reduce batch size**: 2000 records (reduces memory per batch)
2. **Implement garbage collection**: Force GC every 10 batches
3. **Use raw SQL**: Bypass Django ORM overhead
4. **Disable indexes during load**: Re-create after completion

```python
# Example optimised batch processing
def process_batch_optimised(batch, batch_num):
    # Process batch
    execute_values(cursor, sql, batch)
    
    # Force garbage collection every 10 batches
    if batch_num % 10 == 0:
        gc.collect()
        
    # Clear Django's query cache
    from django.db import reset_queries
    reset_queries()
```

### Long-term Solutions

#### 1. Create Dedicated ETL Pipeline
- Use Apache Airflow or Prefect for orchestration
- Stream processing with Apache Spark/Flink
- Direct PostgreSQL COPY operations

#### 2. Implement CDC (Change Data Capture)
- Track only changes in source data
- Use timestamp/version columns
- Implement soft deletes

#### 3. Database Optimisation

```sql
-- Create optimised update procedure
CREATE OR REPLACE FUNCTION update_gazetteer_incremental()
RETURNS void AS $$
BEGIN
  -- Use UPSERT with minimal memory footprint
  INSERT INTO datasets_globalgazetteer
  SELECT * FROM staging_gazetteer
  ON CONFLICT (external_id, data_source_id)
  DO UPDATE SET
    name = EXCLUDED.name,
    coordinates = EXCLUDED.coordinates,
    modification_date = EXCLUDED.modification_date,
    updated_at = NOW()
  WHERE 
    datasets_globalgazetteer.modification_date < EXCLUDED.modification_date
    OR datasets_globalgazetteer.name != EXCLUDED.name
    OR datasets_globalgazetteer.coordinates != EXCLUDED.coordinates;
    
  -- Clean up staging table
  TRUNCATE staging_gazetteer;
  
  -- Update statistics
  ANALYZE datasets_globalgazetteer;
END;
$$ LANGUAGE plpgsql;
```

## Performance Optimisation Tips

### During Initial Load
```sql
-- Disable autovacuum temporarily
ALTER TABLE datasets_globalgazetteer SET (autovacuum_enabled = false);

-- Drop non-essential indexes
DROP INDEX IF EXISTS idx_gazetteer_name;
DROP INDEX IF EXISTS idx_gazetteer_search;

-- Increase work_mem for session
SET work_mem = '256MB';

-- Load data

-- Re-enable and rebuild
ALTER TABLE datasets_globalgazetteer SET (autovacuum_enabled = true);
CREATE INDEX CONCURRENTLY idx_gazetteer_name ON datasets_globalgazetteer(name_lower);
CREATE INDEX CONCURRENTLY idx_gazetteer_search ON datasets_globalgazetteer USING gin(to_tsvector('english', name));
VACUUM ANALYZE datasets_globalgazetteer;
```

### For Incremental Updates
```sql
-- Create partial index for active records
CREATE INDEX idx_gazetteer_active_modified 
ON datasets_globalgazetteer(modification_date) 
WHERE is_active = true;

-- Use BRIN index for large sequential data
CREATE INDEX idx_gazetteer_id_brin 
ON datasets_globalgazetteer USING brin(id);
```

## Monitoring and Maintenance

### Memory Usage Monitoring
```bash
# Monitor memory during import
docker stats --no-stream gis_data_platform-api-1

# Check database connections
SELECT count(*) FROM pg_stat_activity;

# Monitor table bloat
SELECT 
  schemaname,
  tablename,
  pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
FROM pg_tables 
WHERE tablename = 'datasets_globalgazetteer';
```

### Regular Maintenance Tasks
```sql
-- Weekly maintenance
VACUUM ANALYZE datasets_globalgazetteer;

-- Monthly reindex
REINDEX TABLE CONCURRENTLY datasets_globalgazetteer;

-- Quarterly full vacuum (requires downtime)
VACUUM FULL datasets_globalgazetteer;
```

## Recommended Action Plan

1. **Immediate** (Current Import)
   - Let current import complete (already 93% done)
   - Monitor memory usage closely
   - Be prepared to restart if OOM occurs

2. **Short-term** (Next Week)
   - Create optimised incremental update script
   - Implement the SQL update procedure above
   - Test with small dataset updates

3. **Medium-term** (Next Month)
   - Plan Railway deployment with 12GB RAM for initial load
   - Implement streaming solution for next full reload
   - Set up automated incremental updates

4. **Long-term** (Next Quarter)
   - Implement full ETL pipeline
   - Add CDC for real-time updates
   - Consider partitioning table by country/region for very large scale

## Expected Outcomes

- **Memory Usage**: Reduce peak memory from 10GB to 4-5GB
- **Import Speed**: Increase from 2-3k/sec to 10-15k/sec
- **Update Time**: Reduce incremental updates from hours to minutes
- **Reliability**: Eliminate OOM errors completely
- **Maintenance**: Automated updates with minimal manual intervention