# Generated manually for global mode optimization

from django.db import migrations


class Migration(migrations.Migration):
    atomic = False  # Required for CREATE INDEX CONCURRENTLY

    dependencies = [
        ('datasets', '0003_add_bbox_geom_column'),
    ]

    operations = [
        # Enable btree_gist extension for temporal range indexes
        migrations.RunSQL(
            sql="CREATE EXTENSION IF NOT EXISTS btree_gist;",
            reverse_sql="",  # Don't drop extension on reverse
        ),
        
        # Index for common public dataset queries
        migrations.RunSQL(
            sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_is_public ON datasets_dataset (is_public) WHERE is_public = true;",
            reverse_sql="DROP INDEX IF EXISTS idx_datasets_dataset_is_public;",
        ),
        
        # Compound index on status fields for public/available dataset queries
        migrations.RunSQL(
            sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_public_available ON datasets_dataset (is_public, is_available) WHERE is_public = true AND is_available = true;",
            reverse_sql="DROP INDEX IF EXISTS idx_datasets_dataset_public_available;",
        ),
        
        # Temporal range index using GIST for temporal queries (with NULL handling)
        migrations.RunSQL(
            sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_temporal_range_gist ON datasets_dataset USING GIST (tstzrange(COALESCE(temporal_start, '-infinity'::timestamptz), COALESCE(temporal_end, 'infinity'::timestamptz))) WHERE temporal_start IS NOT NULL OR temporal_end IS NOT NULL;",
            reverse_sql="DROP INDEX IF EXISTS idx_datasets_dataset_temporal_range_gist;",
        ),
        
        # Data source filtering with status for efficient source-based queries
        migrations.RunSQL(
            sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_data_source_status ON datasets_dataset (data_source_id, harvest_status, is_public);",
            reverse_sql="DROP INDEX IF EXISTS idx_datasets_dataset_data_source_status;",
        ),
        
        # Country coverage with status using GIN for array containment queries
        # This partial index optimises for the common case: public AND available datasets
        # AUDIT CONFIRMED: 100% of production queries include these predicates (see docs/database/countries_covered_index_audit.md)
        # The general countries_covered GIN index from 0002 is dropped in migration 0005 to avoid redundancy
        migrations.RunSQL(
            sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_countries_status_gin ON datasets_dataset USING GIN (countries_covered) WHERE is_public = true AND is_available = true;",
            reverse_sql="DROP INDEX IF EXISTS idx_datasets_dataset_countries_status_gin;",
        ),
        
        # Metadata completeness for quality filtering (standard btree with NULL filter)
        migrations.RunSQL(
            sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_completeness_score ON datasets_dataset (metadata_completeness_score) WHERE metadata_completeness_score IS NOT NULL;",
            reverse_sql="DROP INDEX IF EXISTS idx_datasets_dataset_completeness_score;",
        ),
        
        # Last updated for cache invalidation queries
        migrations.RunSQL(
            sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_last_updated ON datasets_dataset (last_updated);",
            reverse_sql="DROP INDEX IF EXISTS idx_datasets_dataset_last_updated;",
        ),
        
        # Data type filtering for public datasets
        migrations.RunSQL(
            sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_data_type_public ON datasets_dataset (data_type, is_public) WHERE is_public = true;",
            reverse_sql="DROP INDEX IF EXISTS idx_datasets_dataset_data_type_public;",
        ),
    ]
