from django.db import migrations


class Migration(migrations.Migration):
    # Required to allow CREATE INDEX CONCURRENTLY
    atomic = False

    dependencies = [
        ('datasets', '0007_drop_legacy_ukgazetteer'),
    ]

    operations = [
        # 1) Partial UNIQUE index on (external_id, data_source_id) for proper upsert
        migrations.RunSQL(
            sql=(
                """
                CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS ux_gazetteer_ext_ds_notnull
                ON datasets_globalgazetteer (external_id, data_source_id)
                WHERE external_id IS NOT NULL AND data_source_id IS NOT NULL;
                """
            ),
            reverse_sql=(
                """
                DROP INDEX IF EXISTS ux_gazetteer_ext_ds_notnull;
                """
            ),
        ),

        # 2) GiST spatial index on coordinates for fast proximity queries
        migrations.RunSQL(
            sql=(
                """
                CREATE INDEX CONCURRENTLY IF NOT EXISTS globalgazetteer_coordinates_gist_idx
                ON datasets_globalgazetteer USING GIST (coordinates);
                """
            ),
            reverse_sql=(
                """
                DROP INDEX IF EXISTS globalgazetteer_coordinates_gist_idx;
                """
            ),
        ),

        # 3) Optional: B-tree index on data_source_id for admin filtering
        migrations.RunSQL(
            sql=(
                """
                CREATE INDEX CONCURRENTLY IF NOT EXISTS gaz_datasource_btree
                ON datasets_globalgazetteer (data_source_id);
                """
            ),
            reverse_sql=(
                """
                DROP INDEX IF EXISTS gaz_datasource_btree;
                """
            ),
        ),
    ]

