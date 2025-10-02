# Migration to add spatial indexes for improved query performance

from django.db import migrations


class Migration(migrations.Migration):
    atomic = False  # Required for CREATE INDEX CONCURRENTLY

    dependencies = [
        ('datasets', '0001_complete_consolidated_schema'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_geometry_gist 
            ON datasets_dataset USING GIST (geometry);
            """,
            reverse_sql="""
            DROP INDEX IF EXISTS idx_datasets_dataset_geometry_gist;
            """,
            state_operations=[]
        ),
        migrations.RunSQL(
            sql="""
            CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_bbox_gist 
            ON datasets_dataset USING GIST (ST_MakeEnvelope(bbox_west, bbox_south, bbox_east, bbox_north, 4326))
            WHERE bbox_west IS NOT NULL AND bbox_south IS NOT NULL AND bbox_east IS NOT NULL AND bbox_north IS NOT NULL;
            """,
            reverse_sql="""
            DROP INDEX IF EXISTS idx_datasets_dataset_bbox_gist;
            """,
            state_operations=[]
        ),
        migrations.RunSQL(
            sql="""
            CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_countries_covered_gin 
            ON datasets_dataset USING GIN (countries_covered);
            """,
            reverse_sql="""
            DROP INDEX IF EXISTS idx_datasets_dataset_countries_covered_gin;
            """,
            state_operations=[]
        ),
    ]