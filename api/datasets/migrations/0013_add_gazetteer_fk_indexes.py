# Generated to add concurrent indexes for GlobalGazetteer foreign keys

from django.db import migrations


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        ('datasets', '0012_update_model_relationships'),
    ]

    operations = [
        # Add database indexes for the new GlobalGazetteer foreign key fields
        # Using explicit index names to prevent Django from auto-generating different names in future migrations
        # CONCURRENTLY operations must be in separate migration from schema changes
        migrations.RunSQL(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS datasets_dataset_primary_location_id_idx ON dataset (primary_location_id);",
            reverse_sql="DROP INDEX IF EXISTS datasets_dataset_primary_location_id_idx;",
        ),
        migrations.RunSQL(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS datasets_dataset_nearest_city_id_idx ON dataset (nearest_city_id);",
            reverse_sql="DROP INDEX IF EXISTS datasets_dataset_nearest_city_id_idx;",
        ),
    ]