# Migration to add generated bbox_geom column for improved spatial indexing

from django.db import migrations


class Migration(migrations.Migration):
    atomic = False  # Required for CREATE INDEX CONCURRENTLY

    dependencies = [
        ('datasets', '0002_add_spatial_indexes'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            ALTER TABLE datasets_dataset
            ADD COLUMN IF NOT EXISTS bbox_geom geometry(Polygon, 4326)
            GENERATED ALWAYS AS (ST_MakeEnvelope(bbox_west, bbox_south, bbox_east, bbox_north, 4326)) STORED;
            """,
            reverse_sql="""
            ALTER TABLE datasets_dataset DROP COLUMN IF EXISTS bbox_geom;
            """,
            state_operations=[]
        ),
        migrations.RunSQL(
            sql="""
            DROP INDEX IF EXISTS idx_datasets_dataset_bbox_gist;
            """,
            reverse_sql="""
            CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_bbox_gist 
            ON datasets_dataset USING GIST (ST_MakeEnvelope(bbox_west, bbox_south, bbox_east, bbox_north, 4326))
            WHERE bbox_west IS NOT NULL AND bbox_south IS NOT NULL AND bbox_east IS NOT NULL AND bbox_north IS NOT NULL;
            """,
            state_operations=[]
        ),
        migrations.RunSQL(
            sql="""
            CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_datasets_dataset_bbox_geom_gist
              ON datasets_dataset USING GIST (bbox_geom)
              WHERE bbox_west IS NOT NULL AND bbox_south IS NOT NULL AND bbox_east IS NOT NULL AND bbox_north IS NOT NULL;
            """,
            reverse_sql="""
            DROP INDEX IF EXISTS idx_datasets_dataset_bbox_geom_gist;
            """,
            state_operations=[]
        ),
    ]