# Global Gazetteer Import Optimisations

This document outlines the performance optimisations implemented for the Global Gazetteer import process to address correctness, write-amplification, and throughput issues.

## Overview

The import process for the Global Gazetteer has been optimised to handle large-scale data imports more efficiently while ensuring data correctness and reducing database write overhead.

## Key Optimisations Implemented

### 1. Unique Constraint for Conflict Target

**Problem**: The original implementation used a non-unique index on `(external_id, data_source_id)`, which caused ON CONFLICT to fail.

**Solution**: Created a unique partial index that handles NULL values properly:

```sql
CREATE UNIQUE INDEX CONCURRENTLY ux_gazetteer_ext_ds_notnull 
ON datasets_globalgazetteer (external_id, data_source_id) 
WHERE external_id IS NOT NULL AND data_source_id IS NOT NULL;
```

**Benefits**:
- Enables proper ON CONFLICT behaviour
- Handles nullable fields correctly
- Allows concurrent creation without blocking imports

### 2. In-Memory Deduplication

**Problem**: Batches contained duplicate keys causing intra-batch conflicts and repeated processing.

**Solution**: Added deduplication logic that:
- Groups records by `(external_id, data_source_id)` key
- Keeps the newest record by `modification_date`
- Skips records with NULL keys that cannot participate in conflicts

**Benefits**:
- Eliminates intra-batch conflicts
- Reduces processing overhead
- Improves data quality by preferring fresher data

### 3. Timestamp Gating for Write Reduction

**Problem**: Updates were running unconditionally even when no data changed, causing excessive write amplification.

**Solution**: Added WHERE clause with timestamp gating:

```sql
WHERE EXCLUDED.updated_at >= d.updated_at
AND (/* geometry or value changes */)
```

**Benefits**:
- Prevents no-op updates that cause table bloat
- Reduces index churn and maintenance overhead
- Improves HOT update chances
- Significantly reduces write amplification

### 4. Geometry-Safe Comparisons

**Problem**: Standard equality operators don't work correctly for PostGIS geometry types.

**Solution**: Used `ST_Equals` for geometry comparisons:

```sql
((d.coordinates IS NULL) <> (EXCLUDED.coordinates IS NULL))
OR (
    d.coordinates IS NOT NULL AND EXCLUDED.coordinates IS NOT NULL
    AND NOT ST_Equals(d.coordinates, EXCLUDED.coordinates)
)
```

**Benefits**:
- Correctly detects geometry changes
- Handles NULL geometry values properly
- Ensures data consistency

### 5. Efficient Row-wise Comparisons

**Problem**: Individual column comparisons were verbose and inefficient.

**Solution**: Used ROW(...) IS DISTINCT FROM ROW(...) for scalar/JSON column comparisons:

```sql
ROW(d.col1, d.col2, ...) IS DISTINCT FROM ROW(EXCLUDED.col1, EXCLUDED.col2, ...)
```

**Benefits**:
- More concise and readable code
- Efficient comparison of multiple columns
- Proper NULL handling with IS DISTINCT FROM

### 6. Optimal Batch Sizing

**Problem**: Fixed batch size of 1000 wasn't optimal for all scenarios.

**Solution**: Dynamic batch sizing with recommended range:
- Uses `min(2000, len(data_tuples))` for page_size
- Recommended range: 500-5000 records per batch
- Balances memory usage with round-trip efficiency

### 7. Table-Level Performance Tuning

**Problem**: Default PostgreSQL settings weren't optimised for update-heavy workloads.

**Solution**: Applied table-level optimisations:

```sql
ALTER TABLE datasets_globalgazetteer SET (
    fillfactor = 80,                      -- Leave space for updates
    autovacuum_vacuum_scale_factor = 0.1, -- More aggressive vacuuming  
    autovacuum_vacuum_cost_limit = 2000   -- Higher vacuum throughput
);
```

**Benefits**:
- Better space utilisation for updates
- Faster dead tuple cleanup
- Improved query performance

### 8. Fallback Consistency

**Problem**: Fallback individual upserts used different logic than bulk operations, risking data drift.

**Solution**: Made fallback upsert identical to bulk upsert:
- Same SET clause
- Same WHERE predicate with timestamp gating
- Same geometry and value change detection

## Performance Impact

### Before Optimisations
- Frequent no-op updates causing write amplification
- Intra-batch conflicts slowing processing
- Index maintenance overhead from unnecessary updates
- Potential data inconsistencies from fallback drift

### After Optimisations
- **Reduced Write Amplification**: Only updates when data actually changes
- **Faster Processing**: Eliminated duplicate processing within batches
- **Better Index Performance**: Reduced index churn from no-op updates
- **Improved Data Quality**: Consistent logic across all code paths
- **Enhanced Scalability**: Optimal batch sizing and table configuration

## Implementation Details

### Files Modified
- `import_globalgazetteer_full.py`: Main import logic
- `0002_globalgazetteer_unique_constraint.py`: Database migration

### Migration Instructions
1. Run the migration to create the unique constraint:
   ```bash
   python manage.py migrate datasets 0002_globalgazetteer_unique_constraint
   ```

2. The migration will:
   - Create the unique constraint concurrently (non-blocking)
   - Drop the old non-unique index
   - Apply table-level performance tuning

### Monitoring
Monitor the following metrics to verify optimisation effectiveness:
- `pg_stat_user_tables.n_tup_upd` - should reduce for same import volume
- `pg_stat_user_indexes.idx_tup_upd` - should reduce significantly
- Import processing time
- Table bloat ratio
- Autovacuum frequency

## Future Considerations

### Potential Enhancements
1. **Staging Table Approach**: For very large imports, consider using a staging table with COPY + SELECT approach
2. **Parallel Processing**: Partition imports by data source for concurrent processing
3. **Incremental Imports**: Track last import timestamp per source for delta imports

### Monitoring and Alerting
- Set up monitoring for import performance metrics
- Alert on unusual import failure rates
- Monitor table bloat and autovacuum effectiveness

## Conclusion

These optimisations provide significant performance improvements while maintaining data correctness and consistency. The changes reduce write amplification, improve throughput, and create a more maintainable import process.

The implementation follows PostgreSQL best practices and provides a solid foundation for scaling to larger datasets in the future.