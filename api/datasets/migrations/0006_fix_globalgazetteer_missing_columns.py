from django.db import migrations


class Migration(migrations.Migration):
    """
    Ensure critical GlobalGazetteer columns exist for the import pipeline.

    This migration uses defensive SQL (IF EXISTS / IF NOT EXISTS) so it can be
    applied safely on environments with partially-initialized schemas.

    It does not drop or change existing data/types — it only adds columns that
    are missing. Indexes for these columns can be added later as needed.
    """

    dependencies = [
        ("datasets", "0005_remove_duplicate_countries_gin_index"),
    ]

    operations = [
        # Add the 15 missing columns if they are not present
        migrations.RunSQL(
            sql="""
            -- Add columns required by the Global Gazetteer import if missing
            ALTER TABLE IF EXISTS public.datasets_globalgazetteer
              ADD COLUMN IF NOT EXISTS search_tier integer,
              ADD COLUMN IF NOT EXISTS local_authority varchar(100),
              ADD COLUMN IF NOT EXISTS last_verified timestamptz,
              ADD COLUMN IF NOT EXISTS language_codes jsonb,
              ADD COLUMN IF NOT EXISTS buffer_km double precision,
              ADD COLUMN IF NOT EXISTS confidence_score double precision,
              ADD COLUMN IF NOT EXISTS alternate_names_text text,
              ADD COLUMN IF NOT EXISTS postcode_area varchar(4),
              ADD COLUMN IF NOT EXISTS country varchar(50),
              ADD COLUMN IF NOT EXISTS county varchar(100),
              ADD COLUMN IF NOT EXISTS importance double precision,
              ADD COLUMN IF NOT EXISTS region varchar(100),
              ADD COLUMN IF NOT EXISTS geohash varchar(12),
              ADD COLUMN IF NOT EXISTS feature_class varchar(1),
              ADD COLUMN IF NOT EXISTS admin_level integer;

            -- Helpful supporting indexes (no-ops if they already exist)
            DO $$
            BEGIN
              IF NOT EXISTS (
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relname = 'globalgazetteer_search_tier_idx' AND n.nspname = 'public'
              ) THEN
                CREATE INDEX globalgazetteer_search_tier_idx ON public.datasets_globalgazetteer (search_tier);
              END IF;

              IF NOT EXISTS (
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relname = 'globalgazetteer_feature_class_idx' AND n.nspname = 'public'
              ) THEN
                CREATE INDEX globalgazetteer_feature_class_idx ON public.datasets_globalgazetteer (feature_class);
              END IF;

              IF NOT EXISTS (
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relname = 'globalgazetteer_geohash_idx' AND n.nspname = 'public'
              ) THEN
                CREATE INDEX globalgazetteer_geohash_idx ON public.datasets_globalgazetteer (geohash);
              END IF;
            END$$;
            """,
            reverse_sql="""
            -- No destructive reverse; leave columns/indexes in place
            SELECT 1;
            """,
        ),
    ]

