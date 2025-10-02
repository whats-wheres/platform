# Maintenance Guide for Normalised Database Schema

## Overview

This guide provides comprehensive maintenance procedures for the normalised database schema, including routine maintenance tasks, performance monitoring, troubleshooting, and optimisation strategies.

## Daily Maintenance Tasks

### Automated VACUUM and ANALYZE
```bash
# Daily maintenance script (cron job at 02:00)
#!/bin/bash
# Run VACUUM ANALYZE on all normalised tables

psql -d gis_data_platform -c "
VACUUM (VERBOSE, ANALYZE) datasets_dataset;
VACUUM (VERBOSE, ANALYZE) datasets_datasetcoverage;
VACUUM (VERBOSE, ANALYZE) datasets_datasetusage;
VACUUM (VERBOSE, ANALYZE) datasets_datasetcountry;
VACUUM (VERBOSE, ANALYZE) datasets_datasetclassification;
VACUUM (VERBOSE, ANALYZE) datasets_datasetendpoint;
VACUUM (VERBOSE, ANALYZE) datasets_datasetmetadata;
VACUUM (VERBOSE, ANALYZE) datasets_country;
VACUUM (VERBOSE, ANALYZE) datasets_classification;
"
```

### Performance Monitoring Queries
```sql
-- Daily performance check
SELECT 
    schemaname,
    tablename,
    seq_scan,
    seq_tup_read,
    idx_scan,
    idx_tup_fetch,
    n_tup_ins + n_tup_upd + n_tup_del as total_modifications
FROM pg_stat_user_tables
WHERE schemaname = 'public' 
AND tablename LIKE 'datasets_%'
ORDER BY total_modifications DESC;
```

## Weekly Maintenance Tasks

### Index Usage Analysis
```sql
-- Weekly index review
WITH index_usage AS (
    SELECT 
        schemaname,
        tablename,
        indexname,
        idx_scan,
        idx_tup_read,
        idx_tup_fetch,
        pg_size_pretty(pg_relation_size(indexrelid)) as size,
        CASE 
            WHEN idx_scan = 0 THEN 'Unused'
            WHEN idx_tup_read = 0 THEN 'Write-only'
            WHEN idx_tup_read / GREATEST(idx_tup_fetch, 1) > 100 THEN 'Potentially inefficient'
            ELSE 'Good'
        END as status
    FROM pg_stat_user_indexes
    WHERE schemaname = 'public'
    AND tablename LIKE 'datasets_%'
)
SELECT * FROM index_usage 
ORDER BY 
    CASE status 
        WHEN 'Unused' THEN 1
        WHEN 'Write-only' THEN 2 
        WHEN 'Potentially inefficient' THEN 3
        ELSE 4
    END,
    pg_relation_size(schemaname||'.'||tablename) DESC;
```

### Storage Growth Analysis
```sql
-- Weekly storage growth tracking
SELECT 
    current_date as measurement_date,
    tablename,
    pg_size_pretty(pg_total_relation_size('public.'||tablename)) as total_size,
    pg_size_pretty(pg_relation_size('public.'||tablename)) as table_size,
    pg_size_pretty(pg_total_relation_size('public.'||tablename) - 
                   pg_relation_size('public.'||tablename)) as index_size
FROM pg_tables
WHERE schemaname = 'public' 
AND tablename LIKE 'datasets_%'
ORDER BY pg_total_relation_size('public.'||tablename) DESC;
```

## Monthly Maintenance Tasks

### Comprehensive Performance Review
```sql
-- Monthly performance analysis
WITH table_stats AS (
    SELECT 
        schemaname,
        tablename,
        n_tup_ins as inserts,
        n_tup_upd as updates, 
        n_tup_del as deletes,
        seq_scan,
        seq_tup_read,
        idx_scan,
        idx_tup_fetch,
        pg_total_relation_size(schemaname||'.'||tablename) as total_size
    FROM pg_stat_user_tables
    WHERE schemaname = 'public'
    AND tablename LIKE 'datasets_%'
),
performance_metrics AS (
    SELECT 
        tablename,
        inserts + updates + deletes as total_modifications,
        CASE WHEN seq_scan + idx_scan = 0 THEN 0 
             ELSE ROUND((idx_scan::decimal / (seq_scan + idx_scan)) * 100, 2)
        END as index_usage_pct,
        pg_size_pretty(total_size) as size,
        total_size
    FROM table_stats
)
SELECT * FROM performance_metrics 
ORDER BY total_size DESC;
```

### Relationship Integrity Checks
```sql
-- Check referential integrity
SELECT 'DatasetCoverage orphans' as check_type, count(*) as issues
FROM datasets_datasetcoverage dc
LEFT JOIN datasets_dataset d ON dc.dataset_id = d.id
WHERE d.id IS NULL

UNION ALL

SELECT 'DatasetCountry orphans', count(*)
FROM datasets_datasetcountry dcn
LEFT JOIN datasets_dataset d ON dcn.dataset_id = d.id
LEFT JOIN datasets_country c ON dcn.country_id = c.id
WHERE d.id IS NULL OR c.id IS NULL

UNION ALL

SELECT 'DatasetClassification orphans', count(*)
FROM datasets_datasetclassification dcl
LEFT JOIN datasets_dataset d ON dcl.dataset_id = d.id
LEFT JOIN datasets_classification c ON dcl.classification_id = c.id
WHERE d.id IS NULL OR c.id IS NULL;
```

## Performance Monitoring

### Key Performance Indicators (KPIs)

#### Query Performance Monitoring
```sql
-- Monitor slow queries related to datasets
SELECT 
    query,
    calls,
    total_time,
    mean_time,
    max_time,
    min_time
FROM pg_stat_statements 
WHERE query LIKE '%datasets_%' 
AND mean_time > 100  -- Queries averaging >100ms
ORDER BY mean_time DESC
LIMIT 20;
```

#### Connection and Lock Monitoring
```sql
-- Monitor database connections and locks
SELECT 
    datname,
    numbackends as active_connections,
    xact_commit,
    xact_rollback,
    blks_read,
    blks_hit,
    ROUND(100.0 * blks_hit / (blks_hit + blks_read + 0.001), 2) as cache_hit_ratio
FROM pg_stat_database
WHERE datname = 'gis_data_platform';
```

### Automated Monitoring Scripts

#### Performance Alert Script
```python
#!/usr/bin/env python3
import psycopg2
import smtplib
from datetime import datetime

def check_performance_thresholds():
    """Check database performance against thresholds"""
    
    connection = psycopg2.connect(
        host='localhost',
        database='gis_data_platform',
        user='monitoring_user'
    )
    
    alerts = []
    
    with connection.cursor() as cursor:
        # Check for slow queries
        cursor.execute("""
            SELECT query, mean_time, calls
            FROM pg_stat_statements 
            WHERE query LIKE '%datasets_%' 
            AND mean_time > 500  -- 500ms threshold
            ORDER BY mean_time DESC
            LIMIT 5;
        """)
        
        slow_queries = cursor.fetchall()
        if slow_queries:
            alerts.append(f"Slow queries detected: {len(slow_queries)} queries >500ms")
        
        # Check cache hit ratio
        cursor.execute("""
            SELECT ROUND(100.0 * blks_hit / (blks_hit + blks_read + 0.001), 2) as hit_ratio
            FROM pg_stat_database
            WHERE datname = 'gis_data_platform';
        """)
        
        hit_ratio = cursor.fetchone()[0]
        if hit_ratio < 95:  # <95% cache hit ratio
            alerts.append(f"Low cache hit ratio: {hit_ratio}%")
        
        # Check for table bloat
        cursor.execute("""
            SELECT tablename, 
                   pg_size_pretty(pg_total_relation_size('public.'||tablename)) as size
            FROM pg_tables
            WHERE schemaname = 'public' 
            AND tablename LIKE 'datasets_%'
            AND pg_total_relation_size('public.'||tablename) > 1073741824  -- >1GB
            ORDER BY pg_total_relation_size('public.'||tablename) DESC;
        """)
        
        large_tables = cursor.fetchall()
        if len(large_tables) > 5:  # More than 5 tables >1GB
            alerts.append(f"Large table count: {len(large_tables)} tables >1GB")
    
    if alerts:
        send_alert_email(alerts)
    
    return alerts

def send_alert_email(alerts):
    """Send alert email to administrators"""
    # Email configuration would go here
    print(f"ALERT: {datetime.now()}")
    for alert in alerts:
        print(f"  - {alert}")
```

## Troubleshooting Guide

### Common Performance Issues

#### 1. Slow Country Filtering Queries
```sql
-- Symptom: Country filter queries taking >200ms
-- Diagnosis: Check index usage
EXPLAIN (ANALYZE, BUFFERS) 
SELECT d.* FROM datasets_dataset d
JOIN datasets_datasetcountry dc ON d.id = dc.dataset_id
JOIN datasets_country c ON dc.country_id = c.id
WHERE c.alpha_3 = 'GBR';

-- Solution: Ensure indexes exist
CREATE INDEX CONCURRENTLY idx_datasetcountry_country_dataset 
ON datasets_datasetcountry (country_id, dataset_id);
```

#### 2. Spatial Query Performance Issues
```sql
-- Symptom: Spatial queries taking >1000ms
-- Diagnosis: Check spatial index
EXPLAIN (ANALYZE, BUFFERS)
SELECT d.* FROM datasets_dataset d
JOIN datasets_datasetcoverage dc ON d.id = dc.dataset_id
WHERE ST_Intersects(dc.geometry, ST_GeomFromText('POINT(-2 53)', 4326));

-- Solutions:
-- 1. Ensure GIST index exists and is valid
REINDEX INDEX CONCURRENTLY idx_coverage_geometry;

-- 2. Check for geometry validity issues
SELECT count(*) FROM datasets_datasetcoverage WHERE NOT ST_IsValid(geometry);

-- 3. Consider geometry simplification for complex polygons
UPDATE datasets_datasetcoverage 
SET geometry = ST_SimplifyPreserveTopology(geometry, 0.001)
WHERE ST_NPoints(geometry) > 10000;
```

#### 3. High Memory Usage During Queries
```sql
-- Symptom: Queries consuming excessive memory
-- Diagnosis: Check for missing LIMIT clauses and inefficient joins

-- Solution: Optimize queries with proper limits and selective filtering
SELECT d.id, d.title 
FROM datasets_dataset d
JOIN datasets_datasetcountry dc ON d.id = dc.dataset_id
WHERE dc.coverage_percentage > 50.0
LIMIT 100;  -- Always include appropriate limits
```

### Data Quality Issues

#### 1. Orphaned Relationship Records
```sql
-- Clean up orphaned records
DELETE FROM datasets_datasetcountry 
WHERE dataset_id NOT IN (SELECT id FROM datasets_dataset);

DELETE FROM datasets_datasetclassification
WHERE dataset_id NOT IN (SELECT id FROM datasets_dataset);

DELETE FROM datasets_datasetcoverage
WHERE dataset_id NOT IN (SELECT id FROM datasets_dataset);
```

#### 2. Invalid Country Coverage Percentages
```sql
-- Fix invalid coverage percentages
UPDATE datasets_datasetcountry 
SET coverage_percentage = LEAST(100.0, GREATEST(0.0, coverage_percentage))
WHERE coverage_percentage < 0 OR coverage_percentage > 100;
```

#### 3. Duplicate Classification Assignments
```sql
-- Remove duplicate classifications
WITH duplicate_classifications AS (
    SELECT id, 
           ROW_NUMBER() OVER (
               PARTITION BY dataset_id, classification_id 
               ORDER BY created_at DESC
           ) as rn
    FROM datasets_datasetclassification
)
DELETE FROM datasets_datasetclassification 
WHERE id IN (
    SELECT id FROM duplicate_classifications WHERE rn > 1
);
```

## Backup and Recovery

### Backup Strategy
```bash
# Daily full backup
pg_dump -h localhost -U backup_user -d gis_data_platform \
        -f "gis_platform_$(date +%Y%m%d).sql" \
        --verbose --no-owner --no-privileges

# Weekly schema-only backup
pg_dump -h localhost -U backup_user -d gis_data_platform \
        -s -f "gis_platform_schema_$(date +%Y%m%d).sql"
```

### Recovery Procedures
```bash
# Point-in-time recovery setup
# Ensure WAL archiving is configured in postgresql.conf:
# wal_level = replica
# archive_mode = on
# archive_command = 'cp %p /backup/wal_archive/%f'

# Recovery procedure:
# 1. Restore from base backup
# 2. Apply WAL files up to desired point
# 3. Start database with recovery.conf
```

## Capacity Planning

### Growth Projections
```sql
-- Analyze growth trends (run monthly)
WITH monthly_growth AS (
    SELECT 
        DATE_TRUNC('month', created_at) as month,
        COUNT(*) as new_datasets
    FROM datasets_dataset 
    WHERE created_at >= CURRENT_DATE - INTERVAL '12 months'
    GROUP BY DATE_TRUNC('month', created_at)
    ORDER BY month
)
SELECT 
    month,
    new_datasets,
    SUM(new_datasets) OVER (ORDER BY month) as cumulative_datasets,
    AVG(new_datasets) OVER (ORDER BY month ROWS 3 PRECEDING) as moving_avg
FROM monthly_growth;
```

### Storage Forecasting
```sql
-- Project storage requirements
SELECT 
    'Current' as period,
    pg_size_pretty(SUM(pg_total_relation_size('public.'||tablename))) as total_size
FROM pg_tables WHERE schemaname = 'public' AND tablename LIKE 'datasets_%'

UNION ALL

SELECT 
    '6 months (projected)',
    pg_size_pretty(SUM(pg_total_relation_size('public.'||tablename)) * 1.3)
FROM pg_tables WHERE schemaname = 'public' AND tablename LIKE 'datasets_%'

UNION ALL

SELECT 
    '12 months (projected)',
    pg_size_pretty(SUM(pg_total_relation_size('public.'||tablename)) * 1.6)
FROM pg_tables WHERE schemaname = 'public' AND tablename LIKE 'datasets_%';
```

## Optimisation Recommendations

### Quarterly Optimisation Tasks

1. **Index Analysis**: Review and optimize indexes based on usage patterns
2. **Query Plan Review**: Analyze execution plans for frequent queries
3. **Partitioning Evaluation**: Consider partitioning for large, growing tables
4. **Archive Strategy**: Implement data archival for old/inactive datasets

### Performance Tuning Checklist

- [ ] VACUUM and ANALYZE scheduled and running successfully
- [ ] All indexes are being used efficiently
- [ ] No orphaned relationship records
- [ ] Cache hit ratio >95%
- [ ] No queries consistently >500ms
- [ ] Backup and recovery tested monthly
- [ ] Storage growth within projected limits
- [ ] Connection pooling optimally configured

This maintenance guide ensures the normalised schema continues to deliver optimal performance while maintaining data integrity and system reliability.