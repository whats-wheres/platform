# Migration to remove duplicate GIN index on countries_covered based on usage audit
# 
# AUDIT FINDINGS:
# - 100% of production queries using countries_covered include is_public=true AND is_available=true
# - Main dataset viewset: Dataset.objects.filter(is_public=True, is_available=True) (datasets_views.py:50)
# - Statistics queries: All country filters combined with is_public=True, is_available=True
# - No evidence of general country queries without these predicates
# 
# DECISION: Keep partial index, drop general index to reduce storage bloat and write overhead

from django.db import migrations


class Migration(migrations.Migration):
    atomic = False  # Required for DROP INDEX CONCURRENTLY

    dependencies = [
        ('datasets', '0004_add_global_mode_indexes'),
    ]

    operations = [
        # Drop the general GIN index on countries_covered based on comprehensive query audit
        # Evidence shows ALL production country queries include is_public=true AND is_available=true
        # The partial index in migration 0004 covers 100% of the hot path while being more
        # storage efficient and reducing index maintenance overhead for writes
        migrations.RunSQL(
            sql="DROP INDEX CONCURRENTLY IF EXISTS idx_datasets_dataset_countries_covered_gin;",
            reverse_sql="CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_countries_covered_gin ON datasets_dataset USING GIN (countries_covered);",
        ),
    ]